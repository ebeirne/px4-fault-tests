"""The analyzer must never score a fault that the log cannot prove. These tests use real flight logs
kept from the campaign (tests/data). Run from the repo root with: python -m pytest tests -q"""
import gzip
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from analyze import analyze  # noqa: E402

GPS_LOG = ROOT / "tests/data/run_26.ulg"
BARO_LOG = ROOT / "tests/data/run_93.ulg"


@pytest.fixture(scope="module", autouse=True)
def unpack_logs():
    for log in (GPS_LOG, BARO_LOG):
        if not log.exists():
            with gzip.open(f"{log}.gz", "rb") as src, open(log, "wb") as dst:
                shutil.copyfileobj(src, dst)


def test_real_gps_fault_is_valid_and_scored():
    r = analyze(str(GPS_LOG), "gps_loss")
    assert r["valid"] and r["failsafe"] and r["landed"]
    assert r["proof_value"] == 0


def test_real_baro_fault_is_valid():
    r = analyze(str(BARO_LOG), "baro_offset", -3189.714)
    assert r["valid"]
    assert abs(r["proof_value"]) > 1500


@pytest.mark.parametrize("wrong", ["mag_offset", "baro_offset", "battery_empty", "none"])
def test_gps_log_cannot_pass_as_another_fault(wrong):
    r = analyze(str(GPS_LOG), wrong, 1.5)
    assert not r["valid"], "a fault absent from the log must be rejected"


@pytest.mark.parametrize("wrong", ["gps_loss", "mag_offset", "battery_empty", "none"])
def test_baro_log_cannot_pass_as_another_fault(wrong):
    r = analyze(str(BARO_LOG), wrong, 1.5)
    assert not r["valid"], "a fault absent from the log must be rejected"


def test_too_small_an_effect_is_rejected():
    r = analyze(str(BARO_LOG), "baro_offset", 100000.0)
    assert not r["valid"], "the measured effect must match the commanded size"


def test_touchdown_comes_from_truth_not_the_land_detector():
    r = analyze(str(GPS_LOG), "gps_loss")
    assert r["touchdown_mps"] > 0.1
