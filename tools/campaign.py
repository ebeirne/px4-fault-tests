"""Monte Carlo driver: runs headless PX4 flights in parallel containers. Fault parameters are
fully determined by the seed. Flight timing is not, so runs can be re-flown but not replayed exactly.
Usage: python campaign.py <runs> <seed> <parallel> <out.jsonl>"""
import json
import os
import random
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from analyze import analyze

ROOT = Path(__file__).resolve().parents[1]
IMAGE = "px4io/px4-dev:v1.17.0"
FAULTS = ["none", "gps_loss", "mag_offset", "baro_offset", "battery_empty"]
MAX_TRIES = 3


def scenario(seed, i):
    r = random.Random(f"{seed}/{i}")
    fault = FAULTS[i % len(FAULTS)]
    value = 0.0
    if fault == "mag_offset":
        value = r.choice([-1, 1]) * r.uniform(0.3, 3.0)
    if fault == "baro_offset":
        value = r.choice([-1, 1]) * r.uniform(500, 5000)
    return {"run": i, "fault": fault, "value": round(value, 3), "alt": r.randint(8, 30), "dwell": r.randint(3, 20)}


def fly(s, out_dir, speed):
    env = {"FAULT": s["fault"], "VALUE": s["value"], "T_FAULT": s["dwell"], "T_END": 70, "SPEED": speed,
           "ALT": s["alt"], "RUN_ID": s["run"], "OUT": "/out"}
    cmd = ["docker", "run", "--rm", "-v", "px4-src:/src:ro", "-v", f"{ROOT / 'docker'}:/tool:ro", "-v", f"{out_dir}:/out"]
    for k, v in env.items():
        cmd += ["-e", f"{k}={v}"]
    cmd += [IMAGE, "bash", "/tool/run_one.sh"]
    e = dict(os.environ, MSYS_NO_PATHCONV="1")
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=900, env=e)
    return p.stdout.strip().splitlines()[-1] if p.stdout.strip() else "NO_OUTPUT"


def one(s, out_dir, speed):
    last = ""
    for attempt in range(1, MAX_TRIES + 1):
        try:
            last = fly(s, out_dir, speed)
        except subprocess.TimeoutExpired:
            last = "TIMEOUT"
        ulg = out_dir / f"run_{s['run']}.ulg"
        if last.startswith("OK") and ulg.exists():
            try:
                r = analyze(str(ulg), s["fault"], s["value"])
            except Exception as ex:
                return {**s, "valid": False, "why": f"analysis error: {ex!r}", "attempts": attempt}
            r.update(s, attempts=attempt)
            # Keep logs only where someone needs to look.
            if r.get("valid") and not needs_review(r):
                ulg.unlink()
                (out_dir / f"run_{s['run']}.txt").unlink(missing_ok=True)
            return r
    return {**s, "valid": False, "why": f"infrastructure: {last}", "attempts": MAX_TRIES}


def needs_review(r):
    return (r.get("max_drift_m", 0) > 15 or (r.get("touchdown_mps") or 0) > 3 or r.get("silent_s", 0) > 2
            or (r["fault"] == "none" and r.get("failsafe")) or r.get("alt_dev_m", 0) > 5)


def main():
    runs, seed, par, out = int(sys.argv[1]), sys.argv[2], int(sys.argv[3]), Path(sys.argv[4])
    speed = sys.argv[5] if len(sys.argv) > 5 else "3"
    out_dir = ROOT / "logs" / out.stem
    out_dir.mkdir(parents=True, exist_ok=True)
    lock = threading.Lock()
    done = 0

    def job(i):
        nonlocal done
        r = one(scenario(seed, i), out_dir, speed)
        with lock:
            done += 1
            with open(out, "a") as h:
                h.write(json.dumps(r, default=float) + "\n")
            print(f"{done}/{runs} run {i} {r['fault']} valid={r.get('valid')} {r.get('why', '')}", flush=True)

    with ThreadPoolExecutor(par) as pool:
        list(pool.map(job, range(runs)))


if __name__ == "__main__":
    main()
