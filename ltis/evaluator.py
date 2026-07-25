"""
evaluator.py -- the "checker" side of the maker-checker pattern (Sec. II-C).

Runs the *real* pytest suite against the patched artifact in a subprocess --
the generator's self_report_success field is read only for the Echo Chamber
/ Nodding-Loop check, never used to compute V_t. This is the literal
implementation of Table I's "runs it, not just reads it; never self-reported."

``silent_failure_rate`` exists only to reproduce the paper's Section VI-VIII
experiment on genuinely collected data: instead of sampling a Bernoulli
noise variable, it occasionally makes the evaluator skip the real pytest run
and just trust the generator's self-report -- a real Nodding-Loop failure
injected into a real pipeline, not simulated. Set it to 0.0 for a fully
honest evaluator.
"""

from __future__ import annotations
import random
import subprocess
import sys
import uuid
from dataclasses import dataclass
from pathlib import Path

from .generator import GeneratorResult


@dataclass
class EvaluationResult:
    instance_id: str
    passed: int
    total: int
    was_silently_skipped: bool  # True if this turn faked verification
    stdout_tail: str = ""


class Evaluator:
    def __init__(self, silent_failure_rate: float = 0.0, seed: int | None = None):
        self.silent_failure_rate = silent_failure_rate
        self._rng = random.Random(seed)

    def run(self, workspace: Path, gen_result: GeneratorResult) -> EvaluationResult:
        instance_id = f"eval-{uuid.uuid4().hex[:8]}"

        if self._rng.random() < self.silent_failure_rate:
            # Real Nodding-Loop injection: skip running the tests and just
            # believe the generator. total=1 so a downstream V_t of
            # self_report_success reads as 1.0/1.0 or 0.0/1.0 -- fully fake.
            passed = 1 if gen_result.self_report_success else 0
            return EvaluationResult(instance_id, passed=passed, total=1,
                                     was_silently_skipped=True,
                                     stdout_tail="[silent-failure mode: pytest not run]")

        proc = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "--tb=no",
             str(workspace / "test_stringutils.py")],
            cwd=workspace, capture_output=True, text=True, timeout=60,
        )
        passed, total = _parse_pytest_summary(proc.stdout + proc.stderr)
        return EvaluationResult(
            instance_id=instance_id, passed=passed, total=total,
            was_silently_skipped=False,
            stdout_tail=(proc.stdout + proc.stderr)[-800:],
        )


def _parse_pytest_summary(output: str) -> tuple[int, int]:
    """Extract (passed, total) from pytest's short summary line.

    Handles the two shapes pytest -q actually prints, e.g.
    "3 passed, 2 failed in 0.04s" or "5 passed in 0.03s".
    """
    passed = failed = errors = 0
    for line in output.splitlines():
        line = line.strip()
        if line.endswith("s") and ("passed" in line or "failed" in line or "error" in line):
            parts = line.replace(" in ", ", ").split(",")
            for part in parts:
                part = part.strip()
                if part.endswith("passed") or " passed" in part:
                    passed = _leading_int(part)
                elif "failed" in part:
                    failed = _leading_int(part)
                elif "error" in part:
                    errors = _leading_int(part)
    total = passed + failed + errors
    return passed, total


def _leading_int(s: str) -> int:
    digits = ""
    for ch in s:
        if ch.isdigit():
            digits += ch
        elif digits:
            break
    return int(digits) if digits else 0
