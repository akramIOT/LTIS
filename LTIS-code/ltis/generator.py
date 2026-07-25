"""
generator.py -- the "maker" side of the maker-checker pattern (Sec. II-C).

A Generator produces an artifact (here: a patched copy of demo_task/) but
must never be trusted about whether that artifact is correct -- that
judgment belongs entirely to evaluator.py, run as a structurally separate
instance (a different generator_instance_id / evaluator_instance_id pair in
telemetry.py's trace spans).

Two implementations are provided:

  RuleBasedPatcher   Deterministic, no external API calls, reproducible --
                      what this repo runs by default so `python run_loop.py`
                      works with zero setup. It knows about the specific
                      bugs seeded in demo_task/stringutils.py and fixes them
                      with an intentionally imperfect success rate, so the
                      loop actually needs multiple turns and occasionally
                      needs the accumulators to catch a stall.

  AnthropicGenerator  A real LLM-backed generator. Wire your own API key
                      (ANTHROPIC_API_KEY) to replace the rule-based patcher
                      with an actual coding-agent turn -- the rest of the
                      loop (evaluator, accumulators, alerting, telemetry)
                      does not change at all, which is the point: LTIS scores
                      the loop, not the generator.
"""

from __future__ import annotations
import os
import random
import shutil
import uuid
from dataclasses import dataclass
from pathlib import Path


@dataclass
class GeneratorResult:
    instance_id: str
    patched_files: list[str]
    token_cost: int
    self_report_success: bool  # what the generator *claims* -- never trusted
    notes: str = ""


class Generator:
    """Base class. Subclass and override .run()."""

    def run(self, workspace: Path, target_bug: str | None) -> GeneratorResult:
        raise NotImplementedError


# The three real bugs seeded into demo_task/stringutils.py, and the literal
# fix for each. Keeping the fix map explicit (rather than calling a real LLM)
# is what makes this generator reproducible without any external dependency.
_KNOWN_FIXES = {
    "reverse_words": (
        "    return ' '.join(words)  # bug: should be ' '.join(reversed(words))\n",
        "    return ' '.join(reversed(words))\n",
    ),
    "count_vowels": (
        "    return sum(1 for c in text if c in vowels)  # bug: doesn't lowercase text first\n",
        "    return sum(1 for c in text.lower() if c in vowels)\n",
    ),
    "title_case": (
        "    return text.capitalize()  # bug: should capitalize each word\n",
        "    return ' '.join(w.capitalize() for w in text.split(' '))\n",
    ),
}


class RuleBasedPatcher(Generator):
    """Deterministic patcher with an intentionally imperfect success rate.

    ``fix_probability`` controls how often, per turn, a targeted bug is
    actually fixed correctly on the first attempt versus left broken or
    given a wrong "fix". ``regression_probability`` optionally re-breaks a
    currently-fixed function on some turns (simulating ongoing, imperfect
    edits elsewhere in the codebase) so the loop never simply converges and
    stops -- this is what lets run_loop.py reproduce the paper's Section
    VI-VIII *sustained* silent-failure experiment over a long horizon (e.g.
    120 turns) instead of trivially clearing a 3-item backlog in 4 turns.
    """

    def __init__(self, fix_probability: float = 0.55, regression_probability: float = 0.0,
                 seed: int | None = None):
        self.fix_probability = fix_probability
        self.regression_probability = regression_probability
        self._rng = random.Random(seed)

    def run(self, workspace: Path, target_bug: str | None) -> GeneratorResult:
        instance_id = f"gen-{uuid.uuid4().hex[:8]}"
        target_file = workspace / "stringutils.py"
        text = target_file.read_text()
        touched: list[str] = []

        applied = False
        if target_bug is not None and target_bug in _KNOWN_FIXES:
            broken_line, fixed_line = _KNOWN_FIXES[target_bug]
            if broken_line in text and self._rng.random() < self.fix_probability:
                text = text.replace(broken_line, fixed_line)
                applied = True
                touched.append("stringutils.py")

        # Optionally regress a different, currently-fixed function -- a real
        # (if crude) model of ongoing edits elsewhere introducing a fresh bug.
        if self._rng.random() < self.regression_probability:
            candidates = [name for name, (broken, fixed) in _KNOWN_FIXES.items()
                          if fixed in text and name != target_bug]
            if candidates:
                pick = self._rng.choice(candidates)
                broken_line, fixed_line = _KNOWN_FIXES[pick]
                text = text.replace(fixed_line, broken_line)
                if "stringutils.py" not in touched:
                    touched.append("stringutils.py")

        if touched:
            target_file.write_text(text)

        if target_bug is None or target_bug not in _KNOWN_FIXES:
            return GeneratorResult(instance_id, touched, token_cost=40,
                                    self_report_success=True,
                                    notes="no target bug surfaced; no-op turn"
                                          + (" (regression applied)" if touched else ""))

        _, fixed_line = _KNOWN_FIXES[target_bug]
        cost = 200 + len(fixed_line) * 3  # crude but real: proportional to what was written
        return GeneratorResult(
            instance_id=instance_id,
            patched_files=["stringutils.py"] if applied else [],
            token_cost=cost,
            self_report_success=True,  # generators always claim success; V_t must catch it
            notes=f"attempted fix for {target_bug}; applied={applied}",
        )


class AnthropicGenerator(Generator):
    """Real LLM-backed generator. Requires ANTHROPIC_API_KEY and the
    `anthropic` package (pip install anthropic). Not used by default so the
    repo runs with zero external dependencies; wire this in for a genuine
    production loop.
    """

    def __init__(self, model: str = "claude-sonnet-4-5"):
        self.model = model
        if not os.environ.get("ANTHROPIC_API_KEY"):
            raise RuntimeError(
                "ANTHROPIC_API_KEY not set. AnthropicGenerator requires a "
                "real API key -- use RuleBasedPatcher for the zero-setup demo.")
        import anthropic  # imported lazily so it's an optional dependency
        self._client = anthropic.Anthropic()

    def run(self, workspace: Path, target_bug: str | None) -> GeneratorResult:
        instance_id = f"gen-{uuid.uuid4().hex[:8]}"
        target_file = workspace / "stringutils.py"
        source = target_file.read_text()
        prompt = (
            f"The function `{target_bug}` in this file has a bug. "
            f"Return the complete corrected file contents, nothing else.\n\n{source}"
        )
        resp = self._client.messages.create(
            model=self.model, max_tokens=2000,
            messages=[{"role": "user", "content": prompt}],
        )
        patched = resp.content[0].text
        target_file.write_text(patched)
        usage = getattr(resp, "usage", None)
        cost = (usage.input_tokens + usage.output_tokens) if usage else len(patched) // 4
        return GeneratorResult(
            instance_id=instance_id, patched_files=["stringutils.py"],
            token_cost=cost, self_report_success=True,
            notes=f"live model patch for {target_bug}",
        )
