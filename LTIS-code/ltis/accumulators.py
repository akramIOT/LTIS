"""
accumulators.py -- Debt accumulators, Table II of the paper.

Four counters persist independently of TIS/LTIS, external to the loop's own
memory (storage.py), reset only by explicit human review. Each is a function
of a *single* move score against a fixed floor, not a blend of all five --
this is what Section IV-C argues makes them structurally necessary even once
the per-turn score is well designed: an average can be pulled back up by four
healthy moves while the fifth silently fails every turn.

    VDI  Verification Debt Index  -- ratio of persisted turns with V_t below
                                     floor, over total persisted turns, in a
                                     trailing window. Trigger > 0.05.
    CRI  Comprehension Rot Index  -- turns since last human sample-read, vs.
                                     target cadence. Trigger > 1.5x cadence.
    CSI  Cognitive Surrender Index -- fraction of last N outputs that skipped
                                     human review. Trigger > 0.9 sustained.
    TBI  Token Blowout Index      -- spend as fraction of declared run/retry
                                     caps. Trigger >= 1.0.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from collections import deque


@dataclass
class AccumulatorConfig:
    vdi_window: int = 40
    vdi_floor: float = 0.6
    vdi_trigger: float = 0.05
    cri_target_cadence: int = 10       # turns between expected human sample-reads
    cri_trigger_multiple: float = 1.5
    csi_window: int = 20
    csi_trigger: float = 0.9
    token_cap: int = 200_000           # declared run/retry cap, in token-equivalents


@dataclass
class AccumulatorState:
    """Live, updatable accumulator state. Call .update() once per turn.

    Instantiate this from storage.py's last persisted row when resuming a
    loop, so debt survives a process restart -- exactly the "external to the
    loop's own memory" property the paper requires.
    """

    config: AccumulatorConfig = field(default_factory=AccumulatorConfig)
    _v_history: deque = field(default_factory=lambda: deque(maxlen=10_000))
    turns_since_human_review: int = 0
    _review_history: deque = field(default_factory=lambda: deque(maxlen=10_000))
    token_spend: int = 0

    VDI: float = 0.0
    CRI: float = 0.0
    CSI: float = 0.0
    TBI: float = 0.0

    @classmethod
    def restore(cls, config: AccumulatorConfig, snapshot: dict) -> "AccumulatorState":
        """Rebuild state from a storage.py snapshot dict (external persistence)."""
        st = cls(config=config)
        st.turns_since_human_review = snapshot.get("turns_since_human_review", 0)
        st.token_spend = snapshot.get("token_spend", 0)
        st._v_history = deque(snapshot.get("v_history", []), maxlen=10_000)
        st._review_history = deque(snapshot.get("review_history", []), maxlen=10_000)
        st.VDI = snapshot.get("VDI", 0.0)
        st.CRI = snapshot.get("CRI", 0.0)
        st.CSI = snapshot.get("CSI", 0.0)
        st.TBI = snapshot.get("TBI", 0.0)
        return st

    def snapshot(self) -> dict:
        """Serialize to a JSON-safe dict for storage.py to persist."""
        return {
            "turns_since_human_review": self.turns_since_human_review,
            "token_spend": self.token_spend,
            "v_history": list(self._v_history),
            "review_history": list(self._review_history),
            "VDI": self.VDI, "CRI": self.CRI, "CSI": self.CSI, "TBI": self.TBI,
        }

    def update(self, V_t: float, human_reviewed: bool, turn_token_cost: int,
               reset: bool = False) -> None:
        """Advance all four accumulators by one turn of real observations.

        ``reset=True`` clears every accumulator -- the only legitimate reset
        path is an explicit human-review action (Table II), never an
        automatic decay.
        """
        if reset:
            self._v_history.clear()
            self._review_history.clear()
            self.turns_since_human_review = 0
            self.token_spend = 0
            self.VDI = self.CRI = self.CSI = self.TBI = 0.0
            return

        cfg = self.config

        # VDI: trailing-window fraction of turns with V_t below floor.
        self._v_history.append(V_t)
        window = list(self._v_history)[-cfg.vdi_window:]
        below = sum(1 for v in window if v < cfg.vdi_floor)
        self.VDI = below / len(window)

        # CRI: turns since last human sample-read, normalized by target cadence.
        if human_reviewed:
            self.turns_since_human_review = 0
        else:
            self.turns_since_human_review += 1
        self.CRI = self.turns_since_human_review / max(cfg.cri_target_cadence, 1)

        # CSI: fraction of last N outputs that skipped human review.
        self._review_history.append(0 if human_reviewed else 1)
        rwindow = list(self._review_history)[-cfg.csi_window:]
        self.CSI = sum(rwindow) / len(rwindow)

        # TBI: cumulative spend as a fraction of the declared cap.
        self.token_spend += max(turn_token_cost, 0)
        self.TBI = self.token_spend / max(cfg.token_cap, 1)

    def flags(self) -> dict:
        """Which accumulators are currently past their Table III trigger."""
        cfg = self.config
        return {
            "VDI": self.VDI > cfg.vdi_trigger,
            "CRI": self.CRI > cfg.cri_trigger_multiple,
            "CSI": self.CSI > cfg.csi_trigger,
            "TBI": self.TBI >= 1.0,
        }
