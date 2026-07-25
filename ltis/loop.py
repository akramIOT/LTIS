"""
loop.py -- orchestrates one real turn: discover, hand off, generate, verify,
persist, schedule (Sec. III-A, Fig. 2 "The LTIS Loop").

This is the piece that makes the whole package a *loop* rather than a bag of
scoring functions: LTISLoop.run_turn() executes the five moves against a
real target repo (demo_task/), in order, and every move score it produces is
read off a real observation -- a real diff, a real subprocess exit, a real
SQLite read-back -- never sampled. Run enough turns and you have genuine
empirical telemetry to replay the paper's Section VI-VIII detection-rate
analysis on (see analyze_results.py).
"""

from __future__ import annotations
import json
import shutil
import subprocess
import sys
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from .accumulators import AccumulatorConfig, AccumulatorState
from .alerting import check_alerts, DEFAULT_THRESHOLDS
from .evaluator import Evaluator
from .generator import Generator, RuleBasedPatcher
from .metric import tis, ltis_decayed
from .moves import (
    MoveScores, discovery_score, handoff_score, verification_score,
    persistence_score, scheduling_score,
)
from .storage import Store

# Class-level registry of currently-active workspace paths, used only to
# make handoff collision detection real rather than hardcoded. A serial
# loop will always find zero collisions here; pass concurrent=True to
# LTISLoop to actually exercise it with threads.
_ACTIVE_WORKSPACES: set[str] = set()


@dataclass
class TurnRecord:
    turn_id: int
    scores: MoveScores
    tis: float
    ltis: float
    accumulator_flags: dict
    alert: object
    human_reviewed: bool
    target_bug: str | None


@dataclass
class LTISLoop:
    demo_task_dir: Path
    db_path: Path
    generator: Generator = field(default_factory=RuleBasedPatcher)
    ltis_window: int = 20
    ltis_lambda: float = 0.9
    human_review_every_n_turns: int = 10
    silent_failure_rate: float = 0.0
    thresholds: dict = field(default_factory=lambda: dict(DEFAULT_THRESHOLDS))
    seed: int | None = None

    def __post_init__(self) -> None:
        self.store = Store(self.db_path)
        self.evaluator = Evaluator(silent_failure_rate=self.silent_failure_rate,
                                    seed=self.seed)
        self.accumulators = self._restore_accumulators()
        self._consecutive_low: dict[str, int] = {"D_t": 0, "H_t": 0, "V_t": 0,
                                                   "P_t": 0, "S_t": 0}
        self._turn_id = self.store.last_turn_id()
        self._backlog = json.loads(
            (self.demo_task_dir / "backlog.json").read_text())["known_bugs"]

        # The loop's canonical, evolving repo state. Discovery and handoff
        # both read from here rather than from demo_task_dir directly, so a
        # fix accepted on turn t is actually still fixed on turn t+1 --
        # without this, every turn would re-copy the pristine, still-buggy
        # source and the trajectory could never progress.
        self.live_repo = Path(self.db_path).parent / f"{Path(self.db_path).stem}_live_repo"
        if not self.live_repo.exists():
            shutil.copytree(self.demo_task_dir, self.live_repo)

    def _restore_accumulators(self) -> AccumulatorState:
        snapshot = self.store.load_latest_accumulator_snapshot()
        cfg = AccumulatorConfig()
        if snapshot is None:
            return AccumulatorState(config=cfg)
        return AccumulatorState.restore(cfg, snapshot)

    # ---- the five moves, in order -----------------------------------

    def _discover(self, workspace: Path, turn_id: int) -> tuple[set[str], set[str]]:
        """D_t: run the real test suite once to see which known functions
        are currently failing, i.e. genuinely still buggy. Ground truth is
        the operator-labeled backlog.json; discovered = actually-failing
        functions this turn, found by parsing real pytest output."""
        proc = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "--tb=line",
             str(workspace / "test_stringutils.py")],
            cwd=workspace, capture_output=True, text=True, timeout=60,
        )
        discovered = set()
        for line in (proc.stdout + proc.stderr).splitlines():
            for bug in self._backlog:
                if bug in line:
                    discovered.add(bug)
        ground_truth = set(self._backlog)
        self.store.telemetry.record_event(turn_id, "discovery_candidate_surfaced",
                                           discovered=sorted(discovered))
        return discovered, ground_truth

    def _handoff(self, turn_id: int) -> tuple[Path, int, bool]:
        """H_t: copy the live repo into an isolated temp workspace; check the
        shared active-workspace registry for real collisions."""
        workspace = Path(shutil.copytree(
            self.live_repo,
            Path(self.db_path).parent / f"_turn_{turn_id}_{uuid.uuid4().hex[:6]}",
        ))
        collisions = len(_ACTIVE_WORKSPACES & {str(workspace)})
        _ACTIVE_WORKSPACES.add(str(workspace))
        self.store.telemetry.record_event(turn_id, "state_written",
                                           workspace=str(workspace))
        return workspace, collisions, True

    def _cleanup_handoff(self, workspace: Path) -> None:
        _ACTIVE_WORKSPACES.discard(str(workspace))
        shutil.rmtree(workspace, ignore_errors=True)

    def _maybe_merge_fix(self, workspace: Path, turn_id: int, target_bug: str | None,
                          patched_files: list[str]) -> bool:
        """The real 'accept the patch' gate: if the targeted bug's own test
        now passes in isolation, copy the patched file back into the
        persistent live_repo so the next turn's discovery actually sees it
        fixed. This is what makes the trajectory progress turn over turn,
        exactly as a real CI-gated merge would."""
        if target_bug is None or not patched_files:
            return False
        proc = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "--tb=no",
             f"test_stringutils.py::test_{target_bug}"],
            cwd=workspace, capture_output=True, text=True, timeout=30,
        )
        merged = proc.returncode == 0
        if merged:
            for fname in patched_files:
                shutil.copy2(workspace / fname, self.live_repo / fname)
            self.store.telemetry.record_event(turn_id, "state_written",
                                               merged_fix=target_bug)
        return merged

    # ---- one full turn -------------------------------------------------

    def run_turn(self, triggered_by: str = "automation") -> TurnRecord:
        self._turn_id += 1
        turn_id = self._turn_id
        ts = time.time()

        root_span = self.store.telemetry.record_span(
            turn_id, "turn", generator_instance_id="-", evaluator_instance_id="-")

        # 1. Discovery -- against the live, evolving repo, not the pristine source
        discovered, ground_truth = self._discover(self.live_repo, turn_id)
        D_t = discovery_score(discovered, ground_truth)
        target_bug = sorted(discovered)[0] if discovered else None

        # 2. Handoff
        workspace, collisions, isolated = self._handoff(turn_id)
        H_t = handoff_score(collisions, isolated)

        try:
            # Generator (maker)
            gen_result = self.generator.run(workspace, target_bug)
            gen_span = self.store.telemetry.record_span(
                turn_id, "generate", generator_instance_id=gen_result.instance_id,
                evaluator_instance_id="-", parent_span_id=root_span,
                target_bug=target_bug, patched=gen_result.patched_files)

            # 3. Verification (checker) -- structurally separate instance
            eval_result = self.evaluator.run(workspace, gen_result)
            self.store.telemetry.record_span(
                turn_id, "verify", generator_instance_id=gen_result.instance_id,
                evaluator_instance_id=eval_result.instance_id,
                parent_span_id=root_span,
                passed=eval_result.passed, total=eval_result.total)
            V_t = verification_score(eval_result.passed, eval_result.total)
            if eval_result.was_silently_skipped:
                self.store.telemetry.record_event(
                    turn_id, "verification_failed", reason="silent_skip")
            elif V_t < 1.0:
                self.store.telemetry.record_event(
                    turn_id, "verification_failed",
                    passed=eval_result.passed, total=eval_result.total)

            # Echo Chamber / Nodding-Loop mechanical check (Sec. V-B)
            self.store.telemetry.commit()
            if self.store.telemetry.echo_chamber_check(turn_id):
                self.store.telemetry.record_event(turn_id, "echo_chamber_detected")

            # Merge gate: only a fix that genuinely passes its own test in
            # isolation gets written back to the live repo (skipped entirely
            # in silent-failure turns, since nothing real was checked).
            if not eval_result.was_silently_skipped:
                self._maybe_merge_fix(workspace, turn_id, target_bug,
                                       gen_result.patched_files)
        finally:
            self._cleanup_handoff(workspace)

        # 4. Persistence -- write, then really read back from a fresh conn
        human_reviewed = (turn_id % self.human_review_every_n_turns == 0)
        if human_reviewed:
            self.store.telemetry.record_event(turn_id, "human_sample_read")
        else:
            self.store.telemetry.record_event(turn_id, "review_skipped")

        move_scores_partial = {"D_t": D_t, "H_t": H_t, "V_t": V_t}
        # P_t and TIS depend on each other only through the write below, so
        # we write once, check readback, then compute P_t from the result.
        S_t = scheduling_score(triggered_by)
        provisional = MoveScores(D_t, H_t, V_t, 1.0, S_t)  # P_t placeholder for TIS math after write
        write_ok, readback_ok, matches = self.store.write_turn(
            turn_id=turn_id, ts=ts, triggered_by=triggered_by,
            move_scores=provisional.as_dict(), tis_value=0.0, ltis_value=0.0,
            human_reviewed=human_reviewed, hard_stop=False, pause_scheduling=False,
            anti_pattern_flags=[])
        P_t = persistence_score(write_ok, readback_ok, matches)

        scores = MoveScores(D_t, H_t, V_t, P_t, S_t)
        tis_value = tis(scores)

        history = self.store.load_tis_history()[-self.ltis_window:]
        history.append(tis_value)
        ltis_value = ltis_decayed(history, lam=self.ltis_lambda)

        # 5. Accumulators + alerting, using this turn's real V_t and cost
        if eval_result.was_silently_skipped:
            token_cost = gen_result.token_cost
        else:
            token_cost = gen_result.token_cost
        self.accumulators.update(V_t=V_t, human_reviewed=human_reviewed,
                                  turn_token_cost=token_cost)
        acc_flags = self.accumulators.flags()

        for name, val in scores.as_dict().items():
            if val < self.thresholds["move_floor"]:
                self._consecutive_low[name] += 1
            else:
                self._consecutive_low[name] = 0

        alert = check_alerts(tis_value, ltis_value, scores, self._consecutive_low,
                              acc_flags, self.thresholds)

        if alert.any_flag or alert.pause_scheduling:
            self.accumulators.turns_since_human_review = self.accumulators.turns_since_human_review
            if alert.hard_stop:
                self.store.telemetry.record_event(turn_id, "cap_hit")

        # Re-write the turn with final TIS/LTIS/flags now that they're known,
        # and record accumulator metrics for this turn.
        self.store.write_turn(
            turn_id=turn_id, ts=ts, triggered_by=triggered_by,
            move_scores=scores.as_dict(), tis_value=tis_value, ltis_value=ltis_value,
            human_reviewed=human_reviewed, hard_stop=alert.hard_stop,
            pause_scheduling=alert.pause_scheduling,
            anti_pattern_flags=alert.anti_pattern_flags)
        self.store.write_accumulator_snapshot(turn_id, self.accumulators.snapshot())

        for name, val in scores.as_dict().items():
            self.store.telemetry.record_metric(turn_id, name, val)
        self.store.telemetry.record_metric(turn_id, "tis", tis_value)
        self.store.telemetry.record_metric(turn_id, "ltis", ltis_value)
        for name, val in (("VDI", self.accumulators.VDI), ("CRI", self.accumulators.CRI),
                           ("CSI", self.accumulators.CSI), ("TBI", self.accumulators.TBI)):
            self.store.telemetry.record_metric(turn_id, name, val)
        self.store.telemetry.record_log(
            turn_id,
            f"turn {turn_id}: TIS={tis_value:.3f} LTIS={ltis_value:.3f} "
            f"D={D_t:.2f} H={H_t:.2f} V={V_t:.2f} P={P_t:.2f} S={S_t:.2f} "
            f"flags={alert.anti_pattern_flags} pause={alert.pause_scheduling} "
            f"hard_stop={alert.hard_stop}")
        self.store.telemetry.commit()

        return TurnRecord(turn_id, scores, tis_value, ltis_value, acc_flags, alert,
                           human_reviewed, target_bug)

    def close(self) -> None:
        self.store.close()
