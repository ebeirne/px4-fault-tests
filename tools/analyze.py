"""Turns one PX4 flight log into metrics. Ground truth is used for scoring, so the verdict rests
on what the vehicle did, not on what it believed. A run is valid only if the log proves that the
fault actually took effect."""
import numpy as np
from pyulog import ULog

LANDED_TOL_S = 1.0


def topic(u, name):
    for d in u.data_list:
        if d.name == name and d.multi_id == 0:
            return d.data
    return None


def fault_time(u, fault):
    """Log time (s) of the injection, or None if the log holds no record of it."""
    if fault in ("none", "gps_loss", "mag_offset", "baro_offset"):
        key = {"none": "SDLOG_DIRS_MAX", "gps_loss": "SIM_GPS_USED", "mag_offset": "SIM_MAG_OFFSET_X",
               "baro_offset": "SIM_BARO_OFF_P"}[fault]
        hits = [t for t, name, _ in u.changed_parameters if name == key and t > u.start_timestamp]
        return hits[-1] / 1e6 if hits else None
    if fault == "battery_empty":
        c = topic(u, "vehicle_command")
        if c is None:
            return None
        idx = np.where(c["command"] == 420)[0]  # MAV_CMD_INJECT_FAILURE
        return c["timestamp"][idx[0]] / 1e6 if len(idx) else None
    return None


def proof(u, fault, tf, value):
    """Measured effect of the injection, and whether it proves the fault was real."""
    if fault == "gps_loss":
        g = topic(u, "sensor_gps")
        t = g["timestamp"] / 1e6
        after = g["fix_type"][t > tf + 2.0]
        before = g["fix_type"][t < tf]
        return float(after.max()) if len(after) else -1, len(after) > 0 and before.max() >= 3 and after.max() == 0
    if fault == "mag_offset":
        m = topic(u, "sensor_mag")
        t = m["timestamp"] / 1e6
        a, b = m["x"][(t > tf - 2) & (t < tf)], m["x"][(t > tf + 1) & (t < tf + 3)]
        if not len(a) or not len(b):
            return 0.0, False
        d = float(b.mean() - a.mean())
        return d, abs(d) > 0.5 * abs(value)
    if fault == "baro_offset":
        m = topic(u, "sensor_baro")
        t = m["timestamp"] / 1e6
        a, b = m["pressure"][(t > tf - 2) & (t < tf)], m["pressure"][(t > tf + 1) & (t < tf + 3)]
        if not len(a) or not len(b):
            return 0.0, False
        d = float(b.mean() - a.mean())
        return d, abs(d) > 0.5 * abs(value)
    if fault == "battery_empty":
        b = topic(u, "battery_status")
        t = b["timestamp"] / 1e6
        after = b["remaining"][(t > tf + .5)]
        return float(after.min()) if len(after) else 1.0, len(after) > 0 and after.min() < 0.05
    return 0.0, True


def analyze(path, fault, value=0.0):
    u = ULog(path)
    gt = topic(u, "vehicle_local_position_groundtruth")
    est = topic(u, "vehicle_local_position")
    st = topic(u, "vehicle_status")
    land = topic(u, "vehicle_land_detected")
    r = {"fault": fault, "value": value, "dur_s": (u.last_timestamp - u.start_timestamp) / 1e6}
    tg = gt["timestamp"] / 1e6
    alt = -gt["z"]
    tf = fault_time(u, fault)
    r["t_fault"] = None if tf is None else float(tf)
    if tf is None:
        r.update(valid=False, why="no injection record")
        return r
    measured, ok = proof(u, fault, tf, value)
    pre = (tg > tf - 3) & (tg < tf)
    r["airborne_at_fault"] = bool(pre.any() and alt[pre].mean() > 5)
    r["proof_value"] = measured
    r["valid"] = bool(ok and r["airborne_at_fault"])
    r["why"] = "" if r["valid"] else ("not airborne" if not r["airborne_at_fault"] else "effect not seen in log")
    if not pre.any():
        return r
    home = np.array([gt["x"][pre].mean(), gt["y"][pre].mean()])
    after = tg >= tf
    drift = np.hypot(gt["x"] - home[0], gt["y"] - home[1])
    r["max_drift_m"] = float(drift[after].max())
    r["alt_at_fault"] = float(alt[pre].mean())
    r["alt_final"] = float(alt[-1])
    r["alt_max_after"] = float(alt[after].max())
    # Estimator error against truth while flying.
    te = est["timestamp"] / 1e6
    ex = np.interp(te, tg, gt["x"]) - est["x"]
    ey = np.interp(te, tg, gt["y"]) - est["y"]
    ez = np.interp(te, tg, gt["z"]) - est["z"]
    err = np.sqrt(ex**2 + ey**2 + ez**2)
    r["max_est_err_m"] = float(err[te >= tf].max())
    # Failsafe and mode behavior.
    ts = st["timestamp"] / 1e6
    idx = np.where((ts >= tf) & (st["failsafe"] > 0))[0]
    r["failsafe"] = len(idx) > 0
    r["t_detect_s"] = float(ts[idx[0]] - tf) if len(idx) else None
    r["nav_after"] = sorted({int(n) for n in st["nav_state"][ts >= tf]})
    r["armed_final"] = int(st["arming_state"][-1]) == 2
    # Touchdown speed from truth. The land detector fires seconds after contact, so it cannot be used.
    tl = land["timestamp"] / 1e6
    r["landed"] = bool(((tl >= tf) & (land["landed"] > 0)).any())
    vz = gt["vz"]
    ground = np.where(after & (alt < 0.15))[0]
    r["touchdown_mps"] = None
    if len(ground):
        t0 = tg[ground[0]]
        win = (tg > t0 - 0.5) & (tg <= t0)
        r["touchdown_mps"] = float(vz[win].max())
    # Altitude change before any landing begins, so a commanded descent is not counted.
    fly = after & (tg < (t0 if len(ground) else tg[-1]))
    ts_fs = ts[(ts >= tf) & (st["failsafe"] > 0)]
    if len(ts_fs):
        fly = fly & (tg < ts_fs[0])
    r["alt_dev_m"] = float(np.abs(alt[fly] - r["alt_at_fault"]).max()) if fly.any() else 0.0
    r["peak_descent_mps"] = float(vz[after].max())
    # Silent error: the estimate is wrong while nothing has been flagged.
    fs = np.interp(te, ts, st["failsafe"].astype(float)) > 0.5
    dt = np.median(np.diff(te))
    run = best = 0.0
    for e, f, t in zip(err, fs, te):
        if t >= tf and e > 3.0 and not f:
            run += dt
            best = max(best, run)
        else:
            run = 0.0
    r["silent_s"] = float(best)
    return r
