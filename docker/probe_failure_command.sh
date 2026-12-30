#!/bin/bash
# Shows what PX4 v1.17.0's failure command does in the SIH simulator, next to the parameter this project uses.
# docker run --rm -v px4-src:/src:ro -v "$PWD/docker:/tool:ro" px4io/px4-dev:v1.17.0 bash /tool/probe_failure_command.sh
BUILD=/src/PX4-Autopilot/build/px4_sitl_default; BIN=$BUILD/bin
mkdir -p /tmp/run; cd /tmp/run
export PX4_SYS_AUTOSTART=10040 PX4_SIM_SPEED_FACTOR=1 HEADLESS=1
"$BIN/px4" -d "$BUILD/etc" > px4.log 2>&1 &
for _ in $(seq 1 60); do sleep 0.5; grep -q "Ready for takeoff" px4.log && break; done
"$BIN/px4-param" show SYS_FAILURE_EN | grep SYS_FAILURE
fix() { "$BIN/px4-listener" sensor_gps -n 1 2>/dev/null | grep -E "fix_type|satellites_used" | tr '\n' ' '; echo; }
echo "before:"; fix
for f in "gps off" "gps stuck" "mag off" "baro off"; do echo "--- failure $f"; "$BIN/px4-failure" $f; echo "exit code $?"; sleep 3; done
echo "after gps off, stuck:"; fix
echo "--- failure battery off"; "$BIN/px4-failure" battery off; echo "exit code $?"
echo "--- SIM_GPS_USED 0"; "$BIN/px4-param" set SIM_GPS_USED 0 >/dev/null; sleep 3; fix
grep -E "INJECT|failure" px4.log | tail
kill %1
