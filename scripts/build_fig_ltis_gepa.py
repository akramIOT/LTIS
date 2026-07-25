#!/usr/bin/env python3
"""Regenerate fig_ltis_gepa.{svg,png} for the LTIS↔GEPA holistic diagram."""

from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
SVG_PATH = ROOT / "fig_ltis_gepa.svg"
PNG_PATH = ROOT / "fig_ltis_gepa.png"
OVERLEAF = ROOT / "LTIS_overleaf_package"

# Source of truth lives beside this script's output paths; edit SVG_PATH contents
# by re-running after changing the SVG string below.


def main() -> None:
    svg = SVG_PATH.read_text() if SVG_PATH.exists() else None
    if svg is None:
        raise SystemExit(f"Missing {SVG_PATH}; regenerate from repo history.")
    subprocess.check_call(
        ["rsvg-convert", "-w", "2800", "-h", "1840", "-o", str(PNG_PATH), str(SVG_PATH)]
    )
    if OVERLEAF.is_dir():
        (OVERLEAF / "fig_ltis_gepa.svg").write_text(svg)
        (OVERLEAF / "fig_ltis_gepa.png").write_bytes(PNG_PATH.read_bytes())
    print(f"Wrote {PNG_PATH}")


if __name__ == "__main__":
    main()
