# PX4 fault tests

[![tests](https://github.com/ebeirne/px4-fault-tests/actions/workflows/tests.yml/badge.svg)](https://github.com/ebeirne/px4-fault-tests/actions/workflows/tests.yml)

Flies a simulated drone running PX4 v1.17.0, breaks one thing in mid-air, and checks what the drone really did.
It ran 300 flights: 60 each with GPS lost, a wrong compass, a wrong barometer, an empty battery, and no fault.

![How far each flight drifted after its fault](docs/drift.png)

## A fault only counts if the flight log proves it happened

The first version used PX4's own command, `failure gps off`. In v1.17.0's built-in simulator (SIH) that command times
out, returns an error, and changes nothing: the GPS keeps its full fix. PX4's v1.17.0 docs do warn that
the simulator has to support these commands, and name only Gazebo Classic. A script that ignores the error would report
"survived losing GPS" for a flight that never lost it.

So this project breaks sensors through simulator parameters instead (`SIM_GPS_USED`, `SIM_MAG_OFFSET_X`,
`SIM_BARO_OFF_P`), then checks each flight log for the effect. No proof in the log means the flight is thrown out, never
passed. `docker/probe_failure_command.sh` shows the difference.

**PX4 has since improved this.** Version 1.18.0 (November 2026) has a new failure-injection module, and the development
[docs](https://github.com/PX4/PX4-Autopilot/blob/main/docs/en/debug/failure_injection.md) list GPS, compass and
barometer failures as working in SIH. That was read, not tested. Moving these tests to the new version is the next
step.

## Results

Five of eight requirements passed. Two failures are about the drone. One (T1) is about this test setup: 32 flights
needed a second try. The limits are this project's own, not PX4's. They were written before the 300 flights, but this
repo was published afterwards, so the commit history can't prove that.

| | Requirement | Passed | Target | Result |
|---|---|---|---|---|
| T1 | A try gives a valid flight (in the air, and the log shows the fault) | 300 of 332 | 95% | **fail** |
| P1 | Drifts 15 m or less after the fault | 228 of 240 | 99% | **fail** |
| P2 | Touches down at 3 m/s or slower | 120 of 120 | 99% | pass |
| P3 | Failsafe starts within 10 s (GPS, battery) | 120 of 120 | 99% | pass |
| P4 | Never 3 m wrong for 2 s without a failsafe | 231 of 240 | 99% | **fail** |
| P5 | Empty battery: lands and disarms | 60 of 60 | 99% | pass |
| P6 | Wrong compass or barometer: holds altitude within 5 m | 120 of 120 | 95% | pass |
| P7 | No fault: no failsafe | 60 of 60 | 100% | pass |

All 12 drift failures are GPS loss. PX4 noticed every time, 5.1 to 5.3 seconds after GPS was lost, and landed gently
without knowing its position. It drifted 9.9 m in the middle case and 32.6 m in the worst one.

**This is not a PX4 bug report.** Landing blind when GPS is gone is what PX4 is designed to do.

## What this doesn't show

- It's a simple simulator with no wind. Nothing here was tested on a real drone.
- Every fault happens while hovering, not in fast flight or on a mission.
- With 60 flights per fault, zero failures could still hide a true failure rate of about 6%.
- Motor failures were left out. PX4 ignores that command unless `CA_FAILURE_MODE` is turned on, and these tests never
  turned it on. So they say nothing about motors.

[TEST_LOG.md](TEST_LOG.md) has the full record, including mistakes in the tests themselves.
[REQUIREMENTS.md](REQUIREMENTS.md) has the exact rules.

## Run it

The tests check the log analyzer against two real flight logs and rebuild the results table from the raw data:

```bash
pip install -r requirements.txt
python -m pytest tests -q
```

To fly new flights you need Docker and a PX4 v1.17.0 build in a volume named `px4-src`, at `/src/PX4-Autopilot`:

```bash
docker run --rm -v px4-src:/src px4io/px4-dev:v1.17.0 bash -c \
  "cd /src && git clone --recursive -b v1.17.0 https://github.com/PX4/PX4-Autopilot && cd PX4-Autopilot && make px4_sitl_default"
python tools/campaign.py 5 my-seed 3 my_flights.jsonl      # 5 flights, 3 at a time
python tools/report.py my_flights.jsonl my_flights.md
```

The build command follows the original setup but hasn't been re-run from scratch. The flight
commands were last run on December 30, 2026.

| File | What it does |
|---|---|
| `docker/run_one.sh` | flies one flight and injects one fault |
| `docker/probe_failure_command.sh` | shows that v1.17.0 ignores `failure gps off` in SIH |
| `tools/campaign.py` | picks random faults, altitudes and timing from a seed, and flies them in parallel |
| `tools/analyze.py` | turns one flight log into measurements, using the simulator's true position |
| `tools/report.py` | scores all flights against the requirements |
| `results/final.jsonl` | the raw result of every flight |

## How this was made

Claude Code, an AI coding agent, wrote the code, the tests and the requirements. I (Ethan Beirne) chose the project,
asked for it to be tested with many randomized runs, and approved each next step. MIT license.
