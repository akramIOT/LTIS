"""
telemetry.py -- MELT (Metrics, Events, Logs, Traces) emission, Table IV / Sec. V-B.

Field names follow the OpenTelemetry GenAI semantic-convention namespace
(gen_ai.*) extended with loop-specific attributes (loop.*), exactly as the
paper recommends in Sec. V-B, so this schema is a drop-in fit for a real OTel
collector -- swap SQLiteTelemetry for an OTLP exporter and nothing upstream
changes. Each of the four pillars is written to its own table because Table
IV's argument is that no pillar is individually sufficient:

    Metrics  continuous numeric series (TIS(t), LTIS(N), accumulator values,
             gate pass rate, evaluator latency, token spend vs. cap)
    Events   discrete timestamped occurrences (verification_failed,
             human_sample_read, review_skipped, cap_hit, state_written, ...)
    Logs     append-only, human-readable per-turn records (Sec. V-B Traces
             row: the only pillar a human reviewer can root-cause from)
    Traces   per-turn root span with one child span per move, carrying
             generator_instance_id / evaluator_instance_id so an Echo
             Chamber (Nodding-Loop) failure -- verification traced to the
             same model instance as the generator -- is mechanically
             detectable, not just definable.
"""

from __future__ import annotations
import json
import sqlite3
import time
import uuid
from dataclasses import dataclass


SCHEMA = """
CREATE TABLE IF NOT EXISTS metrics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    turn_id INTEGER, ts REAL, name TEXT, value REAL
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    turn_id INTEGER, ts REAL, name TEXT, attrs TEXT
);
CREATE TABLE IF NOT EXISTS logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    turn_id INTEGER, ts REAL, level TEXT, message TEXT
);
CREATE TABLE IF NOT EXISTS traces (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    turn_id INTEGER, ts REAL, span_name TEXT, parent_span_id TEXT,
    span_id TEXT, generator_instance_id TEXT, evaluator_instance_id TEXT,
    attrs TEXT
);
"""


@dataclass
class Telemetry:
    """Bound to one SQLite connection (see storage.py); one instance per loop run."""

    conn: sqlite3.Connection

    def __post_init__(self) -> None:
        self.conn.executescript(SCHEMA)
        self.conn.commit()

    def record_metric(self, turn_id: int, name: str, value: float) -> None:
        self.conn.execute(
            "INSERT INTO metrics (turn_id, ts, name, value) VALUES (?, ?, ?, ?)",
            (turn_id, time.time(), name, float(value)))

    def record_event(self, turn_id: int, name: str, **attrs) -> None:
        self.conn.execute(
            "INSERT INTO events (turn_id, ts, name, attrs) VALUES (?, ?, ?, ?)",
            (turn_id, time.time(), name, json.dumps(attrs)))

    def record_log(self, turn_id: int, message: str, level: str = "INFO") -> None:
        self.conn.execute(
            "INSERT INTO logs (turn_id, ts, level, message) VALUES (?, ?, ?, ?)",
            (turn_id, time.time(), level, message))

    def record_span(self, turn_id: int, span_name: str, generator_instance_id: str,
                     evaluator_instance_id: str, parent_span_id: str | None = None,
                     **attrs) -> str:
        span_id = uuid.uuid4().hex[:12]
        self.conn.execute(
            "INSERT INTO traces (turn_id, ts, span_name, parent_span_id, span_id, "
            "generator_instance_id, evaluator_instance_id, attrs) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (turn_id, time.time(), span_name, parent_span_id, span_id,
             generator_instance_id, evaluator_instance_id, json.dumps(attrs)))
        return span_id

    def commit(self) -> None:
        self.conn.commit()

    def echo_chamber_check(self, turn_id: int) -> bool:
        """Nodding-Loop / Echo Chamber detector (Sec. V-B): True if this
        turn's verification span shares a model instance with its generator
        span -- the one check Metrics/Logs alone cannot express (Table IV)."""
        rows = self.conn.execute(
            "SELECT generator_instance_id, evaluator_instance_id FROM traces "
            "WHERE turn_id = ? AND span_name = 'verify'", (turn_id,)).fetchall()
        return any(g == e for g, e in rows)
