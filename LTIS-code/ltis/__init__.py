"""
LTIS: Loop Trajectory Integrity Score -- reference implementation.

This package is the *real, running* counterpart to the synthetic simulation
in the paper "LTIS: A Real-Time Trajectory Integrity Metric for Agentic Loop
Engineering" (Sheriff & Aldrich). Every quantity here is computed from a
genuine signal -- a real pytest run, a real SQLite read-back, a real
generated patch -- rather than sampled from a noise distribution. See
README.md for the mapping from each module to the paper's equations and
tables.
"""

from .metric import tis, ltis_decayed
from .moves import MoveScores
from .accumulators import AccumulatorState
from .alerting import check_alerts, DEFAULT_THRESHOLDS
from .loop import LTISLoop

__all__ = [
    "tis",
    "ltis_decayed",
    "MoveScores",
    "AccumulatorState",
    "check_alerts",
    "DEFAULT_THRESHOLDS",
    "LTISLoop",
]
