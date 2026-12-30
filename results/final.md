# PX4 v1.17.0 fault-injection results

Simulated flights only (SIH). Limits are this project's own test criteria.

Attempted: 300. Valid: 300. Retried at least once: 32.

| ID | Requirement | Runs | Passed | Rate | 95% CI | Target | Result |
|---|---|---|---|---|---|---|---|
| T1 | Attempt is valid | 332 | 300 | 90.4% | 86.7 to 93.1% | 95% | **FAIL** |
| P1 | Drift <= 15 m | 240 | 228 | 95.0% | 91.5 to 97.1% | 99% | **FAIL** |
| P2 | Touchdown <= 3 m/s | 120 | 120 | 100.0% | 96.9 to 100.0% | 99% | PASS |
| P3 | Failsafe within 10 s | 120 | 120 | 100.0% | 96.9 to 100.0% | 99% | PASS |
| P4 | No silent position error | 240 | 231 | 96.2% | 93.0 to 98.0% | 99% | **FAIL** |
| P5 | Battery: lands and disarms | 60 | 60 | 100.0% | 94.0 to 100.0% | 99% | PASS |
| P6 | Compass/baro: altitude within 5 m | 120 | 120 | 100.0% | 96.9 to 100.0% | 95% | PASS |
| P7 | No fault: no failsafe | 60 | 60 | 100.0% | 94.0 to 100.0% | 100% | PASS |

## By fault

| Fault | Valid | Failsafe rate | Max drift (m) | Max position error (m) | Max altitude change (m) | Max touchdown (m/s) |
|---|---|---|---|---|---|---|
| none | 60 | 0% | 2.86 | 1.67 | 2.29 | nan |
| gps_loss | 60 | 100% | 32.57 | 465.44 | 2.03 | 1.44 |
| mag_offset | 60 | 0% | 2.71 | 1.61 | 2.19 | nan |
| baro_offset | 60 | 0% | 2.40 | 4.20 | 3.98 | nan |
| battery_empty | 60 | 100% | 2.31 | 1.59 | 0.85 | 0.65 |
