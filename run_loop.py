#!/usr/bin/env python3
"""
run_loop.py -- CLI driver for a real, running LTIS loop.

    python run_loop.py --turns 30
    python run_loop.py --turns 200 --contamination 0.15 --out contaminated_run.db
    python run_loop.py --turns 1 --manual-turn

Every turn executed here is real: a real pytest run decides V_t, a real
SQLite write-then-readback decides P_t, a real generated patch is applied to
a real temp copy of demo_task/. This is meant to be run repeatedly with
different --contamination values to reproduce the paper's Section VI-VIII
detection-rate experiment on genuinely collected telemetry instead of a
sampled noise model -- see analyze_results.py for the readout.
"""

from __future__ import annotations
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from ltis.loop import LTISLoop  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                      formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--turns", type=int, default=30,
                         help="number of turns to run (default: 30)")
    parser.add_argument("--out", type=str, default="ltis_run.db",
                         help="SQLite file to persist to (default: ltis_run.db)")
    parser.add_argument("--contamination", type=float, default=0.0,
                         help="probability [0,1] that a turn's verification is "
                              "silently skipped (real Nodding-Loop injection, "
                              "not simulated) -- replicates Sec. VI-VIII")
    parser.add_argument("--fix-probability", type=float, default=0.55,
                         help="probability the rule-based generator correctly "
                              "fixes the targeted bug on a given turn")
    parser.add_argument("--regression-probability", type=float, default=0.0,
                         help="probability, per turn, that a previously-fixed "
                              "function is re-broken -- keeps the loop from "
                              "trivially converging, so a long run (e.g. "
                              "--turns 120) has sustained real work, matching "
                              "the paper's Sec. VI-VIII horizon")
    parser.add_argument("--human-review-every", type=int, default=10,
                         help="turns between simulated human sample-reads")
    parser.add_argument("--manual-turn", action="store_true",
                         help="run exactly one turn tagged triggered_by=manual "
                              "(S_t degrades) instead of the automated scheduler")
    parser.add_argument("--seed", type=int, default=None,
                         help="seed for the generator/evaluator RNGs, for "
                              "reproducible demo runs")
    parser.add_argument("--fresh", action="store_true",
                         help="delete --out before running instead of resuming it")
    args = parser.parse_args()

    demo_task_dir = Path(__file__).parent / "demo_task"
    db_path = Path(__file__).parent / args.out
    live_repo = db_path.parent / f"{db_path.stem}_live_repo"
    if args.fresh:
        if db_path.exists():
            db_path.unlink()
        if live_repo.exists():
            import shutil as _shutil
            _shutil.rmtree(live_repo)

    from ltis.generator import RuleBasedPatcher
    loop = LTISLoop(
        demo_task_dir=demo_task_dir,
        db_path=db_path,
        generator=RuleBasedPatcher(fix_probability=args.fix_probability,
                                    regression_probability=args.regression_probability,
                                    seed=args.seed),
        human_review_every_n_turns=args.human_review_every,
        silent_failure_rate=args.contamination,
        seed=args.seed,
    )

    n_turns = 1 if args.manual_turn else args.turns
    triggered_by = "manual" if args.manual_turn else "automation"

    print(f"{'turn':>5}  {'D_t':>5} {'H_t':>5} {'V_t':>5} {'P_t':>5} {'S_t':>5}"
          f"  {'TIS':>6} {'LTIS':>6}  {'VDI':>5} {'CRI':>5} {'CSI':>5} {'TBI':>5}"
          f"  flags")
    try:
        for _ in range(n_turns):
            rec = loop.run_turn(triggered_by=triggered_by)
            s = rec.scores
            flags = ",".join(rec.alert.anti_pattern_flags) or "-"
            if rec.alert.hard_stop:
                flags += " [HARD STOP]"
            elif rec.alert.pause_scheduling:
                flags += " [PAUSED]"
            print(f"{rec.turn_id:>5}  {s.D_t:>5.2f} {s.H_t:>5.2f} {s.V_t:>5.2f} "
                  f"{s.P_t:>5.2f} {s.S_t:>5.2f}  {rec.tis:>6.3f} {rec.ltis:>6.3f}  "
                  f"{loop.accumulators.VDI:>5.2f} {loop.accumulators.CRI:>5.2f} "
                  f"{loop.accumulators.CSI:>5.2f} {loop.accumulators.TBI:>5.2f}  {flags}")
            if rec.alert.hard_stop:
                print(f"-- hard stop at turn {rec.turn_id}, halting run --")
                break
    finally:
        loop.close()

    print(f"\nWrote {db_path}. Run `python analyze_results.py {db_path}` for a "
          f"paper-style summary of this real trajectory.")


if __name__ == "__main__":
    main()
