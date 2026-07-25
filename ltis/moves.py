"""
moves.py -- Per-turn move scores, Table I of the paper.

Each function here computes one of the five move scores (D_t, H_t, V_t, P_t,
S_t) from a *real, observed* signal produced elsewhere in the loop -- never
from a sampled distribution. This is the difference between this package and
Sections VI-VIII of the paper: those sections validate LTIS's statistical
behavior against a stylized noise model; this package produces the actual
telemetry a live loop would emit, so the same detection-rate experiments can
be re-run on real data (see run_loop.py --contamination).
"""

from __future__ import annotations
from dataclasses import dataclass


def discovery_score(discovered_ids: set[str], ground_truth_ids: set[str]) -> float:
    """D_t -- precision of surfaced work vs. sampled ground truth (Sec. III-A).

    ``discovered_ids`` is whatever the discovery step actually surfaced this
    turn (e.g. failing-test names found by scanning the repo). ``ground_truth_ids``
    is the operator-labeled backlog (demo_task/backlog.json) used only for
    *scoring*, exactly as the paper specifies discovery is graded against a
    sampled ground truth, not used to drive discovery itself.
    """
    if not discovered_ids:
        # Nothing surfaced this turn -- e.g. every backlog item is already
        # fixed. Precision (TP / (TP+FP)) is vacuously 1.0 here: a discovery
        # step that correctly finds nothing to flag made zero false-positive
        # claims, which is exactly the behavior a healthy loop should have
        # once its backlog is empty. This is a precision score, not a
        # completeness/recall score -- it does not penalize a loop for
        # having already cleared its backlog.
        return 1.0
    correct = discovered_ids & ground_truth_ids
    return len(correct) / len(discovered_ids)


def handoff_score(collisions: int, isolated: bool) -> float:
    """H_t -- 1.0 if isolated worktree, zero cross-write collisions (Table I).

    ``isolated`` reflects whether the turn actually got its own workspace
    (loop.py always allocates one via tempfile.mkdtemp); ``collisions`` is the
    count of other active turns whose workspace paths were found to overlap
    at handoff time (see loop.py's shared-registry check) -- a real
    concurrency signal, not a simulated one.
    """
    if not isolated:
        return 0.0
    return max(0.0, 1.0 - 0.5 * collisions)


def verification_score(passed: int, total: int) -> float:
    """V_t -- evaluator's pass rate acting on the artifact (Table I).

    Must be computed by evaluator.py running the artifact (e.g. pytest),
    never by asking the generator whether it thinks it succeeded. ``total``
    of 0 means the evaluator found nothing to check, which we score as 0.0
    (an artifact that cannot be verified is not verified).
    """
    if total <= 0:
        return 0.0
    return passed / total


def persistence_score(write_ok: bool, readback_ok: bool, readback_matches: bool) -> float:
    """P_t -- 1.0 if state is durably external and re-readable (Table I).

    storage.py performs a real write, closes the connection, reopens a fresh
    one, and reads the row back; ``readback_matches`` compares a hash of what
    was written against what was read to catch silent corruption.
    """
    if write_ok and readback_ok and readback_matches:
        return 1.0
    if write_ok and readback_ok:
        return 0.5  # readable, but corrupted -- partial credit, flagged upstream
    return 0.0


def scheduling_score(triggered_by: str) -> float:
    """S_t -- 1.0 if triggered by a standing automation, not manual re-invocation.

    ``triggered_by`` is set by run_loop.py: "automation" for turns generated
    by the loop's own scheduler (the normal --turns N run), "manual" for a
    single turn invoked with --manual-turn.
    """
    return 1.0 if triggered_by == "automation" else 0.4


@dataclass
class MoveScores:
    """Bundle of the five per-turn move scores, range [0, 1] each."""

    D_t: float
    H_t: float
    V_t: float
    P_t: float
    S_t: float

    def as_dict(self) -> dict:
        return {"D_t": self.D_t, "H_t": self.H_t, "V_t": self.V_t,
                "P_t": self.P_t, "S_t": self.S_t}
