"""Scores a PX4 campaign against REQUIREMENTS.md, with 95% Wilson intervals.
Usage: python report.py <campaign.jsonl> <out.md>"""
import json
import math
import sys
from collections import Counter
from pathlib import Path

rows = [json.loads(x) for x in open(sys.argv[1])]
valid = [r for r in rows if r.get("valid")]


def wilson(k, n):
    z = 1.96
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0, c - h), min(1, c + h)


L = ["# PX4 v1.17.0 fault-injection results", "", "Simulated flights only (SIH). Limits are this project's own test criteria.", "",
     f"Attempted: {len(rows)}. Valid: {len(valid)}. Retried at least once: {sum(r.get('attempts', 1) > 1 for r in rows)}.", "",
     "| ID | Requirement | Runs | Passed | Rate | 95% CI | Target | Result |", "|---|---|---|---|---|---|---|---|"]


def line(i, text, vals, target):
    n = len(vals)
    if n == 0:
        L.append(f"| {i} | {text} | 0 | 0 | n/a | n/a | {100*target:g}% | NOT TESTED |")
        return
    k = sum(vals)
    lo, hi = wilson(k, n)
    L.append(f"| {i} | {text} | {n} | {k} | {100*k/n:.1f}% | {100*lo:.1f} to {100*hi:.1f}% | {100*target:g}% | {'PASS' if k/n >= target else '**FAIL**'} |")


def of(*faults):
    return [r for r in valid if r["fault"] in faults]


faulted = [r for r in valid if r["fault"] != "none"]
# T1 covers every attempt, so a flight that needed a retry counts as one failed attempt per retry.
line("T1", "Attempt is valid", [ok for r in rows for ok in [False] * (r.get("attempts", 1) - 1) + [bool(r.get("valid"))]], .95)
line("P1", "Drift <= 15 m", [r["max_drift_m"] <= 15 for r in faulted], .99)
ground = [r for r in faulted if r.get("touchdown_mps") is not None]
line("P2", "Touchdown <= 3 m/s", [r["touchdown_mps"] <= 3 for r in ground], .99)
line("P3", "Failsafe within 10 s", [r.get("t_detect_s") is not None and r["t_detect_s"] <= 10 for r in of("gps_loss", "battery_empty")], .99)
line("P4", "No silent position error", [r["silent_s"] <= 2 for r in faulted], .99)
line("P5", "Battery: lands and disarms", [r["landed"] and not r["armed_final"] for r in of("battery_empty")], .99)
line("P6", "Compass/baro: altitude within 5 m", [r["alt_dev_m"] <= 5 for r in of("mag_offset", "baro_offset")], .95)
line("P7", "No fault: no failsafe", [not r["failsafe"] for r in of("none")], 1.0)
L += ["", "## By fault", "", "| Fault | Valid | Failsafe rate | Max drift (m) | Max position error (m) | Max altitude change (m) | Max touchdown (m/s) |",
      "|---|---|---|---|---|---|---|"]
for f in ("none", "gps_loss", "mag_offset", "baro_offset", "battery_empty"):
    v = of(f)
    if v:
        td = [r["touchdown_mps"] for r in v if r.get("touchdown_mps") is not None]
        L.append(f"| {f} | {len(v)} | {100*sum(bool(r['failsafe']) for r in v)/len(v):.0f}% | {max(r['max_drift_m'] for r in v):.2f} | {max(r['max_est_err_m'] for r in v):.2f} | {max(r['alt_dev_m'] for r in v):.2f} | {max(td) if td else float('nan'):.2f} |")
bad = Counter(r.get("why", "?")[:70] for r in rows if not r.get("valid"))
if bad:
    L += ["", "## Invalid runs", ""] + [f"- {k}: {v}" for k, v in bad.most_common()]
Path(sys.argv[2]).write_text("\n".join(L) + "\n")
print("\n".join(L))
