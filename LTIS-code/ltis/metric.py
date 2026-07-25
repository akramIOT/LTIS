"""
metric.py -- TIS(t) and LTIS(N), Eq. 1 and Eq. 2 of the paper.

TIS(t) = [D_t * H_t * V_t^2 * P_t * S_t]^(1/6)          (Eq. 1, weights (1,1,2,1,1), W=6)
LTIS(N) = sum_{t=1..N} lambda^(N-t) TIS(t) / sum_{t=1..N} lambda^(N-t)   (Eq. 2)

Verification carries double weight because it is the one move whose collapse
(the "Nodding Loop") is otherwise invisible to every other signal in the
trajectory -- a loop can discover real work, isolate its worktree cleanly,
persist durably, and reschedule itself faithfully while silently rubber-
stamping broken output. See Propositions 1-2 in the paper for why a geometric
mean rather than an arithmetic mean is used here.
"""

from __future__ import annotations
from .moves import MoveScores

DEFAULT_WEIGHTS = {"D_t": 1, "H_t": 1, "V_t": 2, "P_t": 1, "S_t": 1}


def tis(scores: MoveScores, weights: dict | None = None) -> float:
    """Turn Integrity Score: weighted geometric mean of the five move scores."""
    w = weights or DEFAULT_WEIGHTS
    W = sum(w.values())
    d = scores.as_dict()
    product = 1.0
    for key, wi in w.items():
        x = max(d[key], 1e-12)  # avoid log(0) / 0**0 edge cases; a true zero
                                 # score still collapses TIS via the exponent
        product *= x ** wi
    return product ** (1.0 / W)


def ltis_decayed(tis_history: list[float], lam: float = 0.9) -> float:
    """Trajectory Integrity Score: exponentially decayed rollup over a window.

    ``tis_history`` is ordered oldest-to-newest; the most recent turn gets
    weight lambda^0, the one before it lambda^1, etc. A short history (a loop
    that just started) still produces a well-defined value.
    """
    if not tis_history:
        return 1.0
    n = len(tis_history)
    num = 0.0
    den = 0.0
    for i, x in enumerate(tis_history):
        age = n - 1 - i  # 0 for the most recent turn
        w = lam ** age
        num += w * x
        den += w
    return num / den
