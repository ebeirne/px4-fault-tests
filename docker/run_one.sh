#!/bin/bash
# One headless SIH flight with one injected fault. Runs inside the px4io/px4-dev container.
# Env: FAULT VALUE T_FAULT T_END SPEED ALT RUN_ID OUT
BUILD=/src/PX4-Autopilot/build/px4_sitl_default
BIN=$BUILD/bin
SPEED=${SPEED:-4}
sim_now() { "$BIN/px4-listener" vehicle_status -n 1 2> /dev/null | awk '/^ *timestamp:/{print $2; exit}'; }
# Waits on simulation time. Wall-clock sleeps drift when the host is under load.
sim_sleep() {
  local start now
  start=$(sim_now)
  for _ in $(seq 1 3000); do
    sleep 0.1
    now=$(sim_now)
    if [ -n "$now" ] && [ -n "$start" ] && [ "$now" -ge $((start + ${1%.*} * 1000000)) ]; then return 0; fi
  done
  return 1
}
wait_altitude() {
  local z
  for _ in $(seq 1 1500); do
    sleep 0.1
    z=$("$BIN/px4-listener" vehicle_local_position -n 1 2> /dev/null | awk '/^ *z:/{print -$2; exit}')
    if [ -n "$z" ] && awk -v z="$z" -v a="$1" 'BEGIN{exit !(z >= a)}'; then return 0; fi
  done
  return 1
}

WORK=/tmp/run
rm -rf "$WORK"
mkdir -p "$WORK"
cd "$WORK" || exit 3
export PX4_SYS_AUTOSTART=10040 PX4_SIM_SPEED_FACTOR=$SPEED HEADLESS=1
"$BIN/px4" -d "$BUILD/etc" > px4.log 2>&1 &
PID=$!

ready=0
for _ in $(seq 1 60); do
  sleep 0.5
  if grep -q "Ready for takeoff" px4.log; then ready=1; break; fi
done
if [ "$ready" != 1 ]; then echo "BOOT_FAILED"; tail -5 px4.log; kill $PID; exit 4; fi

"$BIN/px4-param" set MIS_TAKEOFF_ALT "${ALT:-10}" > /dev/null
for _ in $(seq 1 10); do
  "$BIN/px4-commander" takeoff > /dev/null 2>&1
  sleep 1
  if "$BIN/px4-listener" vehicle_status -n 1 2> /dev/null | grep -q "arming_state: 2"; then break; fi
done
if ! wait_altitude $(( ${ALT:-10} - 1 )); then echo "NO_TAKEOFF"; kill $PID; exit 7; fi
sim_sleep "$T_FAULT"

case "$FAULT" in
  none) "$BIN/px4-param" set SDLOG_DIRS_MAX 5 > /dev/null ;;  # marks the matching moment in the log
  gps_loss) "$BIN/px4-param" set SIM_GPS_USED 0 > /dev/null ;;
  mag_offset) "$BIN/px4-param" set SIM_MAG_OFFSET_X "$VALUE" > /dev/null ;;
  baro_offset) "$BIN/px4-param" set SIM_BARO_OFF_P "$VALUE" > /dev/null ;;
  battery_empty) "$BIN/px4-failure" battery off > /dev/null 2>&1 ;;
  *) echo "UNKNOWN_FAULT $FAULT"; kill $PID; exit 5 ;;
esac

sim_sleep "$T_END"
"$BIN/px4-logger" stop > /dev/null 2>&1
sleep 0.5
kill $PID 2> /dev/null
wait $PID 2> /dev/null

ULG=$(find "$WORK/log" -name '*.ulg' -printf '%s %p\n' | sort -n | tail -1 | cut -d' ' -f2-)
if [ -z "$ULG" ]; then echo "NO_LOG"; exit 6; fi
cp "$ULG" "$OUT/run_$RUN_ID.ulg"
grep -E "WARN|ERROR|CRITICAL|failsafe|Failsafe|RTL|Land" px4.log | tail -40 > "$OUT/run_$RUN_ID.txt"
echo "OK $RUN_ID"
