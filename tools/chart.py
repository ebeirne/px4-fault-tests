"""Draws docs/drift.png from the raw results: how far each flight drifted after its fault.
Usage: python tools/chart.py"""
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
INK, SOFT, GRID, BLUE, OVER = "#191919", "#666666", "#e4e4e4", "#257de0", "#f47230"
ROWS = [("gps_loss", "GPS lost"), ("mag_offset", "Compass wrong"), ("baro_offset", "Barometer wrong"),
        ("battery_empty", "Battery empty"), ("none", "No fault")]
plt.rcParams.update({"font.family": ["Segoe UI", "DejaVu Sans"], "font.size": 11})
rows = [json.loads(x) for x in open(ROOT / "results/final.jsonl")]

fig, ax = plt.subplots(figsize=(9.2, 4.3), dpi=160)
for y, (fault, _) in enumerate(ROWS):
    d = sorted(r["max_drift_m"] for r in rows if r["fault"] == fault)
    ys = [y + 0.30 * (((i * 7) % 11) / 10 - 0.5) * 2 for i in range(len(d))]  # fixed spread, so dots don't hide each other
    for over, color in ((False, BLUE), (True, OVER)):
        pts = [(a, b) for a, b in zip(d, ys) if (a > 15) == over]
        if pts:
            ax.scatter(*zip(*pts), s=46, color=color, edgecolor="white", linewidth=1.2, zorder=3)
ax.axvline(15, color=SOFT, lw=1.5, ls=(0, (6, 4)), zorder=2)
ax.text(15.4, 4.55, "15 m limit (this project's, not PX4's)", color=SOFT, va="center", fontsize=10)
ax.text(24, 0.52, "12 of 60 flights drifted past the limit", color=INK, va="center", ha="center", fontsize=10)
ax.set_yticks(range(len(ROWS)), [n for _, n in ROWS], color=INK)
ax.set_ylim(4.85, -0.6)
ax.set_xlim(0, 35)
ax.set_xlabel("Furthest sideways drift after the fault (meters)", color=SOFT)
ax.xaxis.grid(True, color=GRID, lw=1)
ax.set_axisbelow(True)
ax.tick_params(length=0, colors=SOFT)
for s in ax.spines.values():
    s.set_visible(False)
ax.set_title("Only losing GPS made the simulated drone drift far", loc="left", color=INK, fontsize=14, fontweight="semibold", pad=26)
ax.text(0, 1.045, "300 simulated PX4 v1.17.0 flights, 60 per row. Each dot is one flight.", transform=ax.transAxes, color=SOFT, fontsize=10.5)
fig.tight_layout()
(ROOT / "docs").mkdir(exist_ok=True)
fig.savefig(ROOT / "docs/drift.png", facecolor="white")
