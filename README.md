# LTIS

**LTIS: A Real-Time Trajectory Integrity Metric for Agentic Loop Engineering**
(Akram Sheriff & Jonathan Aldrich, Carnegie Mellon University)

This repository contains the paper sources, figures, Overleaf package, and the
reference implementation used for the real-world replay validation.

## Repository layout

| Path | Contents |
|------|----------|
| [`LTIS-code/`](LTIS-code/) | Runnable LTIS pipeline (pytest-backed verification, SQLite MELT telemetry, replay experiment) |
| [`main.tex`](main.tex) | IEEE conference paper source |
| [`LTIS_overleaf_package/`](LTIS_overleaf_package/) | Self-contained Overleaf upload (tex + figures) |
| [`fig_*.png`](fig_ltis_gepa.png) / [`scripts/`](scripts/) | Paper figures and figure-build helpers |
| `LTIS_loop_engineering_trajectory_eval_paper.pdf` | Compiled paper PDF |

## Quick start (reference implementation)

```bash
cd LTIS-code
pip install -r requirements.txt
python run_loop.py --turns 30 --fresh --seed 42
python analyze_results.py ltis_run.db --plot
```

See [`LTIS-code/README.md`](LTIS-code/README.md) for reproducing the paper's
Section IX replay experiment.

## Citation

If you use this code or paper, please cite the LTIS paper and this repository:

```
https://github.com/akramIOT/LTIS
```

## License

See individual file headers and any LICENSE file added to this repository.
