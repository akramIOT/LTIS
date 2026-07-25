"""
alerting.py -- Algorithm 1 line 9 and Table III alerting thresholds.

    Condition                                  Action
    ------------------------------------------  ------------------------------------
    Move score < 0.6, 2 consecutive turns        Raise anti-pattern flag; notify review inbox.
    LTIS(N) < 0.5 or any flag raised             Pause scheduling until a human clears the flag.
    TBI >= 1.0 on any cap                        Hard stop, independent of every other score.
    VDI > 0.05 or CRI past cadence                Force next output into human sample-read queue.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from .moves import MoveScores

DEFAULT_THRESHOLDS = {
    "move_floor": 0.6,
    "move_floor_consecutive": 2,
    "ltis_floor": 0.5,
}


@dataclass
class AlertResult:
    anti_pattern_flags: list[str] = field(default_factory=list)
    pause_scheduling: bool = False
    hard_stop: bool = False
    force_human_sample_read: bool = False
    reasons: list[str] = field(default_factory=list)

    @property
    def any_flag(self) -> bool:
        return bool(self.anti_pattern_flags) or self.hard_stop


def check_alerts(tis_now: float, ltis_now: float, scores: MoveScores,
                  consecutive_low: dict, accumulator_flags: dict,
                  thresholds: dict | None = None) -> AlertResult:
    """Algorithm 1, line 9: evaluate every Table III condition for this turn.

    ``consecutive_low`` maps each move name to how many consecutive turns
    (including this one) it has been below the floor -- the caller
    (loop.py) is responsible for maintaining that count turn over turn,
    since it is a property of the trajectory, not of a single turn's scores.
    """
    th = thresholds or DEFAULT_THRESHOLDS
    result = AlertResult()

    for name, val in scores.as_dict().items():
        streak = consecutive_low.get(name, 0)
        if val < th["move_floor"] and streak >= th["move_floor_consecutive"]:
            result.anti_pattern_flags.append(name)
            result.reasons.append(
                f"{name}={val:.3f} below floor {th['move_floor']} for "
                f"{streak} consecutive turns")

    if accumulator_flags.get("TBI"):
        result.hard_stop = True
        result.reasons.append("TBI >= 1.0: token/retry cap exceeded")

    if ltis_now < th["ltis_floor"] or result.any_flag:
        result.pause_scheduling = True
        result.reasons.append(
            f"LTIS(N)={ltis_now:.3f} < {th['ltis_floor']} or an anti-pattern "
            f"flag is raised")

    if accumulator_flags.get("VDI") or accumulator_flags.get("CRI"):
        result.force_human_sample_read = True
        result.reasons.append("VDI or CRI past its Table III trigger")

    return result
