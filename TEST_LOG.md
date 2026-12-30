# Test log

System under test: PX4 v1.17.0, commit d6f12ad1c4f70ad3230afd7d86e971421e02fef4, SIH quadcopter in a
Linux container on Docker Desktop for Windows. Simulated flights only.

## Finding: the documented command does nothing in this simulator

`failure gps off` returned a timeout and changed nothing. In the PX4 v1.17.0 source, sensor failure
commands are handled by the `simulator_mavlink` backend. SIH does not use it. A scripted test that
ignores that result could report that PX4 survived a GPS failure that never happened.

GPS, compass, and barometer faults are therefore injected through simulated sensor parameters:
`SIM_GPS_USED`, `SIM_MAG_OFFSET_X`, and `SIM_BARO_OFF_P`. Battery failure works through the `failure`
command. Motor failure does not reach the simulated motors here (output stayed at 0.5), so it was
removed rather than reported as tested.

## Design rule: a fault counts only if the log proves it

Every run must show the fault's effect in the flight log, and the vehicle must be airborne at
injection. Otherwise it is invalid, never a pass. This caught two real problems before the campaign:
all five scored flights in the first check were rejected, because wall-clock timing slipped under
load and faults landed during takeoff. Timing now waits on simulation time and confirmed altitude.

Touchdown speed first read 0.0 m/s because the land detector fires after contact. It now comes from
ground-truth altitude.

## Final campaign

300 flights, seed 20261109, 5 scenarios, 60 flights each. Altitude 8 to 30 m, hover delay 3 to 20 s.
All 300 scenarios ended valid. 32 needed one retry for infrastructure reasons, so 332 attempts ran.
See `results/final.md`. The 20-flight pilot used a separate seed and is not included.

| Requirement | Result |
|---|---|
| P1, drift <= 15 m | **FAIL**, 228 of 240, 95.0% against 99% |
| P4, no silent position error | **FAIL**, 231 of 240, 96.2% against 99% |
| P2, P3, P5, P6, P7 | PASS |
| T1 | FAIL, counted as written (see the December 30 note) |

Failing flights: all 12 P1 failures and 8 of the 9 P4 failures are GPS loss. The ninth P4 failure is
one barometer offset run (run 93).

## What the GPS-loss behavior was

- Failsafe activated in all 60 flights, 5.06 to 5.27 s after loss, and all landed under 1.5 m/s.
- Drift during the blind landing: median 9.9 m, maximum 32.6 m. 12 of 60 exceeded 15 m.
- Drift loosely rises with altitude (correlation 0.4).
- Estimated position became meaningless after loss (error up to 465 m), which is expected with no
  position source. P4 counts only time before a failsafe is active.

This is not a claimed PX4 bug. PX4 deliberately lands without position data when GPS is lost, and the
15 m and 3 m limits are this project's own choices. Nothing here has been reported upstream.

## Known limitations

- SIH is simplified. No wind was simulated. Only 17 of 300 logs were kept, and two of them are in
  `tests/data/`.
- Hover only, so no mission or fast-flight cases.
- Default parameters only.
- Flights can be re-flown from the seed, but timing varies, so they cannot be replayed exactly.
- 60 flights per scenario gives wide intervals. Zero failures in 60 still allows about 6% true
  failure rate at 95% confidence.
- The analyzer's `silent_s` uses the logged failsafe flag, so it does not cover degraded states
  that PX4 reports without a failsafe.

## Later changes (December 30, 2026)

- `run_one.sh` set two wind parameters, `SIH_WIND_N` and `SIH_WIND_E`, and hid the errors. A search of
  the v1.17.0 source found neither name, so the lines never did anything. They were removed. The 300
  flights had no wind, as stated above, so no result changed.
- The `failure gps off` finding was checked again, by running it (`docker/probe_failure_command.sh`).
  With `SYS_FAILURE_EN` at 1, `gps off`, `gps stuck`, `mag off` and `baro off` each printed "Timeout
  waiting for ack" and returned exit code 1, and the GPS kept fix type 3 with 10 satellites.
  `battery off` returned 0 and worked. Setting `SIM_GPS_USED` to 0 dropped the fix to 0.
- The finding is out of date for newer PX4. Version 1.18.0 has a failure-injection module, and the main
  branch docs list these failures as working in SIH. That was read, not tested. The v1.17.0 docs already
  warned that the simulator has to support failure commands.
- Motor failure was removed for the wrong reason. PX4 v1.17.0 ignores it unless `CA_FAILURE_MODE` is on,
  and it was never turned on here. Motors are untested, not unsupported.
- T1 was scored on 300 flights, but its rule says all attempted runs. With the 32 repeated tries it is 300
  of 332 (90.4%), a fail. The report was changed to count every try.
- Five new flights, one per scenario, were flown with a new seed to confirm the pipeline still runs. All
  five were valid. They are not part of the results.
