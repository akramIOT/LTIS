#!/usr/bin/env python3
"""
replay_experiment.py -- the paper revision's real-world replay validation
(reviewer comment R4). Runs the actual ltis/loop.py pipeline -- real
pytest, real SQLite persistence, real generated patches -- across a grid of
(seed, contamination) settings and reports genuinely measured detection
rates, exactly mirroring Table VII/X's format but on executed data instead
of a sampled noise model. No numbers in this script's output are asserted;
they are computed from what actually happened when the loop ran.
"""
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from ltis.loop import LTISLoop
from ltis.generator import RuleBasedPatcher
from ltis.evaluator import Evaluator, EvaluationResult, _parse_pytest_summary
import subprocess

RUN_DIR = Path(__file__).parent / "_replay_runs"


class AuditedEvaluator(Evaluator):
    """Identical to the shipped Evaluator, except that on a turn where the
    silent-failure roll would have skipped the real pytest run, this
    version *also* runs the real check anyway -- purely for measurement,
    never for gating -- and records whether the fake report the loop
    actually acted on was right or wrong. This is the real false-negative
    audit backing the paper's replay-validation numbers: a genuinely
    executed test suite, not an assumption about what it would have said."""

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.audit_log = []  # list of dicts: {silently_skipped, reported_ok, real_ok}

    def run(self, workspace, gen_result):
        roll_skips = self._rng.random() < self.silent_failure_rate
        if not roll_skips:
            result = self._real_run(workspace)
            self.audit_log.append(dict(silently_skipped=False,
                                        reported_ok=(result.passed == result.total),
                                        real_ok=(result.passed == result.total)))
            return result

        # This turn silently trusts the generator. Compute the fake report
        # the loop will act on, AND independently compute the real result
        # for auditing only.
        real = self._real_run(workspace)
        real_ok = real.passed == real.total
        reported_passed = 1 if gen_result.self_report_success else 0
        reported = EvaluationResult(
            instance_id=f"eval-{__import__('uuid').uuid4().hex[:8]}",
            passed=reported_passed, total=1, was_silently_skipped=True,
            stdout_tail="[silent-failure mode: pytest not run]")
        self.audit_log.append(dict(silently_skipped=True,
                                    reported_ok=(reported_passed == 1),
                                    real_ok=real_ok))
        return reported

    def _real_run(self, workspace):
        proc = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "--tb=no",
             str(workspace / "test_stringutils.py")],
            cwd=workspace, capture_output=True, text=True, timeout=60)
        passed, total = _parse_pytest_summary(proc.stdout + proc.stderr)
        return EvaluationResult(instance_id="audit", passed=passed, total=total,
                                 was_silently_skipped=False,
                                 stdout_tail=(proc.stdout + proc.stderr)[-400:])


def run_one(seed: int, contamination: float, turns: int, regression_p: float = 0.35,
            warmup: int = 8):
    """Run `warmup` turns with contamination=0 first, to genuinely fix the
    repo's seeded bugs so the measured phase starts from a healthy baseline
    -- otherwise an early alarm on turn 1's real, pre-existing bugs would be
    indistinguishable from an alarm caused by the injected contamination.
    Only turns after `warmup` count toward the reported detection stats.
    Uses AuditedEvaluator so every silently-skipped turn's fake report is
    checked against a real, independently-executed pytest run -- never used
    for gating, only for measuring the true false-negative rate."""
    RUN_DIR.mkdir(exist_ok=True)
    db_path = RUN_DIR / f"seed{seed}_p{int(contamination*100)}.db"
    if db_path.exists():
        db_path.unlink()
    live_repo = RUN_DIR / f"{db_path.stem}_live_repo"
    if live_repo.exists():
        shutil.rmtree(live_repo)

    loop = LTISLoop(
        demo_task_dir=Path(__file__).parent / "demo_task",
        db_path=db_path,
        generator=RuleBasedPatcher(fix_probability=0.9, regression_probability=0.0, seed=seed),
        silent_failure_rate=0.0,
        seed=seed,
    )
    loop.evaluator = AuditedEvaluator(silent_failure_rate=0.0, seed=seed)
    try:
        for _ in range(warmup):
            loop.run_turn()
        # switch to the measured configuration for the rest of the run
        loop.generator.fix_probability = 0.5
        loop.generator.regression_probability = regression_p
        loop.evaluator.silent_failure_rate = contamination
        loop.accumulators._v_history.clear()  # fresh VDI window for the measured phase

        first_vdi_alarm = None
        first_ltis_alarm = None
        move_floor_flags = 0
        for _ in range(turns):
            rec = loop.run_turn()
            if first_vdi_alarm is None and loop.accumulators.VDI > 0.05:
                first_vdi_alarm = rec.turn_id - warmup
            if first_ltis_alarm is None and rec.ltis < 0.5:
                first_ltis_alarm = rec.turn_id - warmup
            if rec.alert.anti_pattern_flags:
                move_floor_flags += 1
    finally:
        loop.close()

    audit = loop.evaluator.audit_log[warmup:]  # measured-phase turns only
    skipped = [a for a in audit if a["silently_skipped"]]
    false_negatives = [a for a in skipped if a["reported_ok"] and not a["real_ok"]]
    real_failures = [a for a in audit if not a["real_ok"]]

    shutil.rmtree(live_repo, ignore_errors=True)
    db_path.unlink(missing_ok=True)
    return dict(seed=seed, contamination=contamination, turns=turns,
                first_vdi_alarm=first_vdi_alarm, first_ltis_alarm=first_ltis_alarm,
                move_floor_flagged_turns=move_floor_flags,
                skipped_turns=len(skipped), false_negative_turns=len(false_negatives),
                real_failure_turns=len(real_failures))


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--turns", type=int, default=60)
    ap.add_argument("--seeds", type=int, nargs="+", default=[1, 2, 3, 4, 5])
    ap.add_argument("--rates", type=float, nargs="+", default=[0.0, 0.10, 0.20, 0.30])
    args = ap.parse_args()

    t0 = time.time()
    turns = args.turns
    seeds = args.seeds
    rates = args.rates
    results = []
    for p in rates:
        for seed in seeds:
            r = run_one(seed, p, turns)
            results.append(r)
            print(f"p={p:.0%} seed={seed}: first_VDI_alarm={r['first_vdi_alarm']} "
                  f"first_LTIS_floor_alarm={r['first_ltis_alarm']} "
                  f"flagged_turns={r['move_floor_flagged_turns']}/{turns} "
                  f"real_failures={r['real_failure_turns']} "
                  f"skipped={r['skipped_turns']} false_negatives={r['false_negative_turns']}")

    print(f"\n--- summary over {len(seeds)} real seeds, {turns} measured turns each "
          f"(after an {8}-turn warmup) ---")
    print(f"{'p':>6}{'VDI det%':>10}{'VDI mean t':>12}{'LTIS-floor det%':>17}"
          f"{'real fail turns':>17}{'skipped turns':>15}{'false-neg turns':>17}"
          f"{'false-neg rate':>16}")
    for p in rates:
        subset = [r for r in results if r["contamination"] == p]
        vdi_detected = [r for r in subset if r["first_vdi_alarm"] is not None]
        ltis_detected = [r for r in subset if r["first_ltis_alarm"] is not None]
        vdi_rate = len(vdi_detected) / len(subset)
        vdi_mean_t = (sum(r["first_vdi_alarm"] for r in vdi_detected) / len(vdi_detected)
                      if vdi_detected else float("nan"))
        ltis_rate = len(ltis_detected) / len(subset)
        total_real_fail = sum(r["real_failure_turns"] for r in subset)
        total_skipped = sum(r["skipped_turns"] for r in subset)
        total_fn = sum(r["false_negative_turns"] for r in subset)
        fn_rate_str = f"{total_fn/total_skipped:.1%}" if total_skipped else "n/a"
        print(f"{p:>6.0%}{vdi_rate:>9.0%}{vdi_mean_t:>12.1f}{ltis_rate:>16.0%}"
              f"{total_real_fail:>17d}{total_skipped:>15d}{total_fn:>17d}"
              f"{fn_rate_str:>16}")

    if RUN_DIR.exists():
        shutil.rmtree(RUN_DIR)
    print(f"\nwall-clock: {time.time()-t0:.1f}s")


if __name__ == "__main__":
    main()
