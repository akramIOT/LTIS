"""
storage.py -- external, durable persistence for turns and accumulator state.

This is the store the paper insists must live outside the loop's own memory
(Sec. III-A, Table II): everything the loop needs to survive a crash and
resume -- per-turn results, accumulator snapshots -- is written to a SQLite
file on disk. P_t (persistence score, Table I) is computed by *actually*
closing the connection, reopening a fresh one, and reading the row back
against a content hash -- not asserted.
"""

from __future__ import annotations
import hashlib
import json
import sqlite3
from dataclasses import dataclass
from pathlib import Path

from .telemetry import Telemetry

TURNS_SCHEMA = """
CREATE TABLE IF NOT EXISTS turns (
    turn_id INTEGER PRIMARY KEY,
    ts REAL,
    triggered_by TEXT,
    D_t REAL, H_t REAL, V_t REAL, P_t REAL, S_t REAL,
    tis REAL, ltis REAL,
    human_reviewed INTEGER,
    hard_stop INTEGER, pause_scheduling INTEGER,
    anti_pattern_flags TEXT,
    content_hash TEXT
);
CREATE TABLE IF NOT EXISTS accumulator_snapshots (
    turn_id INTEGER PRIMARY KEY,
    snapshot_json TEXT
);
"""


def _hash_row(row: dict) -> str:
    canon = json.dumps(row, sort_keys=True)
    return hashlib.sha256(canon.encode("utf-8")).hexdigest()


@dataclass
class Store:
    db_path: Path

    def __post_init__(self) -> None:
        self.db_path = Path(self.db_path)
        self._conn = sqlite3.connect(self.db_path)
        self._conn.executescript(TURNS_SCHEMA)
        self._conn.commit()
        self.telemetry = Telemetry(self._conn)

    def write_turn(self, turn_id: int, ts: float, triggered_by: str,
                    move_scores: dict, tis_value: float, ltis_value: float,
                    human_reviewed: bool, hard_stop: bool, pause_scheduling: bool,
                    anti_pattern_flags: list[str]) -> tuple[bool, bool, bool]:
        """Write one turn's result and immediately verify durability.

        Returns (write_ok, readback_ok, readback_matches) so moves.py's
        persistence_score() reflects what actually happened, not an assumption.
        """
        row = {
            "turn_id": turn_id, "ts": ts, "triggered_by": triggered_by,
            **move_scores, "tis": tis_value, "ltis": ltis_value,
            "human_reviewed": int(human_reviewed), "hard_stop": int(hard_stop),
            "pause_scheduling": int(pause_scheduling),
            "anti_pattern_flags": json.dumps(anti_pattern_flags),
        }
        content_hash = _hash_row(row)

        write_ok = True
        try:
            self._conn.execute(
                "INSERT OR REPLACE INTO turns "
                "(turn_id, ts, triggered_by, D_t, H_t, V_t, P_t, S_t, tis, ltis, "
                " human_reviewed, hard_stop, pause_scheduling, anti_pattern_flags, "
                " content_hash) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (turn_id, ts, triggered_by, move_scores["D_t"], move_scores["H_t"],
                 move_scores["V_t"], move_scores["P_t"], move_scores["S_t"],
                 tis_value, ltis_value, int(human_reviewed), int(hard_stop),
                 int(pause_scheduling), json.dumps(anti_pattern_flags), content_hash))
            self._conn.commit()
        except sqlite3.Error:
            write_ok = False

        # Real durability check: fresh connection, independent of the one
        # that just wrote, exactly the "re-readable without re-derivation"
        # requirement in Table I.
        readback_ok = True
        readback_matches = False
        try:
            fresh = sqlite3.connect(self.db_path)
            cur = fresh.execute(
                "SELECT turn_id, ts, triggered_by, D_t, H_t, V_t, P_t, S_t, tis, "
                "ltis, human_reviewed, hard_stop, pause_scheduling, "
                "anti_pattern_flags, content_hash FROM turns WHERE turn_id = ?",
                (turn_id,))
            record = cur.fetchone()
            fresh.close()
            if record is None:
                readback_ok = False
            else:
                readback_row = {
                    "turn_id": record[0], "ts": record[1], "triggered_by": record[2],
                    "D_t": record[3], "H_t": record[4], "V_t": record[5],
                    "P_t": record[6], "S_t": record[7], "tis": record[8],
                    "ltis": record[9], "human_reviewed": record[10],
                    "hard_stop": record[11], "pause_scheduling": record[12],
                    "anti_pattern_flags": record[13],
                }
                readback_matches = (_hash_row(readback_row) == record[14] == content_hash)
        except sqlite3.Error:
            readback_ok = False

        return write_ok, readback_ok, readback_matches

    def write_accumulator_snapshot(self, turn_id: int, snapshot: dict) -> None:
        self._conn.execute(
            "INSERT OR REPLACE INTO accumulator_snapshots (turn_id, snapshot_json) "
            "VALUES (?, ?)", (turn_id, json.dumps(snapshot)))
        self._conn.commit()

    def load_latest_accumulator_snapshot(self) -> dict | None:
        cur = self._conn.execute(
            "SELECT snapshot_json FROM accumulator_snapshots "
            "ORDER BY turn_id DESC LIMIT 1")
        row = cur.fetchone()
        return json.loads(row[0]) if row else None

    def load_tis_history(self) -> list[float]:
        cur = self._conn.execute("SELECT tis FROM turns ORDER BY turn_id ASC")
        return [r[0] for r in cur.fetchall()]

    def last_turn_id(self) -> int:
        cur = self._conn.execute("SELECT MAX(turn_id) FROM turns")
        row = cur.fetchone()
        return row[0] if row and row[0] is not None else 0

    def close(self) -> None:
        self.telemetry.commit()
        self._conn.close()
