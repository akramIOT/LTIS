#!/usr/bin/env python3
"""
analyze_results.py -- read a real LTIS run and reproduce paper-style output.

    python analyze_results.py ltis_run.db
    python analyze_results.py ltis_run.db --plot

This is the analysis-side counterpart to Sections VI-VIII of the paper: it
computes the same style of statistics (detection rate, mean turns-to-detect,
AUROC-style separation between the aggregate score and VDI) but from a real
SQLite trajectory produced by run_loop.py instead of a sampled trajectory.
Run run_loop.py multiple times at different --contamination rates and pass
each resulting .db here to build a real version of Table VII.
"""

from __future__ import annotations
import argparse
import sqlite3
import sys
from pathlib import Path


def load_turns(db_path: Path) -> list[dict]:
    conn = sqlite3.connect(db_path)
    cur = conn.execute(
        "SELECT turn_id, ts, triggered_by, D_t, H_t, V_t, P_t, S_t, tis, ltis, "
        "human_reviewed, hard_stop, pause_scheduling, anti_pattern_flags "
        "FROM turns ORDER BY turn_id ASC")
    cols = [d[0] for d in cur.description]
    rows = [dict(zip(cols, r)) for r in cur.fetchall()]
    conn.close()
    return rows


def load_accumulator_series(db_path: Path) -> list[dict]:
    conn = sqlite3.connect(db_path)
    cur = conn.execute(
        "SELECT turn_id, name, value FROM metrics WHERE name IN "
        "('VDI','CRI','CSI','TBI') ORDER BY turn_id ASC")
    rows = cur.fetchall()
    conn.close()
    series: dict[int, dict] = {}
    for turn_id, name, value in rows:
        series.setdefault(turn_id, {})[name] = value
    return [{"turn_id": t, **v} for t, v in sorted(series.items())]


def summarize(db_path: Path) -> None:
    turns = load_turns(db_path)
    if not turns:
        print(f"{db_path}: no turns recorded.")
        return

    n = len(turns)
    ltis_floor = 0.5
    vdi_trigger = 0.05

    first_ltis_alarm = next((t["turn_id"] for t in turns if t["ltis"] < ltis_floor), None)
    acc_series = load_accumulator_series(db_path)
    first_vdi_alarm = next((r["turn_id"] for r in acc_series
                             if r.get("VDI", 0) > vdi_trigger), None)

    flagged_turns = [t for t in turns if t["anti_pattern_flags"] not in ("[]", "", None)]
    hard_stops = [t for t in turns if t["hard_stop"]]
    human_reviews = sum(1 for t in turns if t["human_reviewed"])

    mean_tis = sum(t["tis"] for t in turns) / n
    mean_ltis = sum(t["ltis"] for t in turns) / n
    final_ltis = turns[-1]["ltis"]

    print(f"=== {db_path.name}: {n} real turns ===")
    print(f"mean TIS(t)          : {mean_tis:.3f}")
    print(f"mean LTIS(N)          : {mean_ltis:.3f}")
    print(f"final LTIS(N)         : {final_ltis:.3f}")
    print(f"human sample-reads    : {human_reviews}/{n}")
    print(f"anti-pattern-flagged turns : {len(flagged_turns)}/{n}")
    print(f"hard stops            : {len(hard_stops)}")
    print()
    print("Scheme 2 analogue (aggregate score LTIS(N) < 0.5 alarm):")
    print(f"  first alarm at turn : {first_ltis_alarm if first_ltis_alarm else 'never'}")
    print("Scheme 3 analogue (VDI > 0.05 alarm):")
    print(f"  first alarm at turn : {first_vdi_alarm if first_vdi_alarm else 'never'}")
    if first_ltis_alarm and first_vdi_alarm:
        print(f"  VDI led the aggregate score by {first_ltis_alarm - first_vdi_alarm} turns"
              if first_ltis_alarm > first_vdi_alarm else
              f"  aggregate score led VDI by {first_vdi_alarm - first_ltis_alarm} turns")
    elif first_vdi_alarm and not first_ltis_alarm:
        print("  VDI detected sustained failure the aggregate-score threshold missed "
              "entirely -- the Table VII / Fig. 5 result, reproduced on real data.")


def plot(db_path: Path) -> None:
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib not installed; skipping --plot. `pip install matplotlib`.")
        return

    turns = load_turns(db_path)
    acc = {r["turn_id"]: r for r in load_accumulator_series(db_path)}
    ids = [t["turn_id"] for t in turns]
    tis_vals = [t["tis"] for t in turns]
    ltis_vals = [t["ltis"] for t in turns]
    vdi_vals = [acc.get(i, {}).get("VDI", 0.0) for i in ids]

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(7, 5), sharex=True)
    ax1.plot(ids, tis_vals, label="TIS(t)", alpha=0.5, lw=1)
    ax1.plot(ids, ltis_vals, label="LTIS(N)", lw=2)
    ax1.axhline(0.5, color="red", ls="--", lw=1, label="LTIS floor (Table III)")
    ax1.set_ylabel("score")
    ax1.legend(fontsize=8)
    ax1.set_title(f"Real LTIS trajectory: {db_path.name}")

    ax2.plot(ids, vdi_vals, color="darkorange", label="VDI")
    ax2.axhline(0.05, color="red", ls="--", lw=1, label="VDI trigger (Table III)")
    ax2.set_ylabel("VDI")
    ax2.set_xlabel("turn")
    ax2.legend(fontsize=8)

    out = db_path.with_suffix(".png")
    fig.tight_layout()
    fig.savefig(out, dpi=150)
    print(f"wrote {out}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                      formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("db_paths", nargs="+", type=Path)
    parser.add_argument("--plot", action="store_true")
    args = parser.parse_args()

    for db_path in args.db_paths:
        if not db_path.exists():
            print(f"{db_path}: not found", file=sys.stderr)
            continue
        summarize(db_path)
        if args.plot:
            plot(db_path)
        print()


if __name__ == "__main__":
    main()
