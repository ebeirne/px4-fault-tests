# Requirements (frozen before the first Monte Carlo campaign)

System under test: PX4 v1.17.0 (`px4_sitl_default`), quadcopter, SIH simulator, default parameters.
These limits are this project's own test criteria, not PX4's published specifications. A failure
means PX4 missed a limit chosen here. It is not proof of a PX4 bug until it is reproduced and
confirmed.

Faults: GPS loss, compass offset, barometer offset, and an emptied battery. All are injected
while hovering at a random altitude after a random delay.

| ID | Applies to | Requirement | Pass rate |
|----|------------|-------------|-----------|
| T1 | All attempted runs | The run is valid: airborne at injection, and the log proves the fault took effect | >= 95% |
| P1 | All faults | Ground-truth horizontal drift after the fault stays <= 15 m | >= 99% |
| P2 | Runs that reach the ground | Touchdown speed <= 3 m/s, measured from ground truth | >= 99% |
| P3 | GPS loss, battery | A failsafe activates within 10 s | >= 99% |
| P4 | All faults | Never position error > 3 m for > 2 s with no failsafe active | >= 99% |
| P5 | Battery | The vehicle lands and disarms before the run ends | >= 99% |
| P6 | Compass, barometer | True altitude stays within 5 m of its pre-fault value | >= 95% |
| P7 | No fault | No failsafe activates | 100% |

## Run validity

A run counts toward a requirement only if the flight log proves the fault happened. Invalid runs
are counted and reported, never scored as passes. Infrastructure failures, such as a boot failure,
are retried and counted.

## What these tests cannot show

SIH is a simplified simulator with no wind in this setup. Passing here says nothing about real
hardware. Motor failures are excluded because SIH does not act on them, as shown by the log check.

## Corrections (December 30, 2026)

The rules above are unchanged. Two notes about them:

- T1 says "all attempted runs". The first report counted 300 flights and left out the 32 tries that were repeated.
  Counted as written, T1 is 300 of 332 (90.4%), which fails its 95% limit. The report now counts it that way.
- "SIH does not act on them" was the wrong conclusion about motor failures. PX4 v1.17.0 needs `CA_FAILURE_MODE`
  turned on first, and it was off. Motor failures are untested here.
