"""Tests for synthetic telemetry generation.

Author: Leif Naess
"""

import numpy as np
import pytest

from apps.m001_maintenance.telemetry import (
    AssetSpec,
    Fault,
    generate_series,
)

HEALTHY = AssetSpec(asset_id="P-100", baseline_vib_rms=1.0, baseline_temp_c=55.0)
BEARING = AssetSpec(
    asset_id="P-101",
    baseline_vib_rms=1.0,
    baseline_temp_c=55.0,
    fault=Fault.BEARING_WEAR,
    fault_severity=3.0,
)
SEAL = AssetSpec(
    asset_id="P-102",
    baseline_vib_rms=1.0,
    baseline_temp_c=55.0,
    fault=Fault.SEAL_WEAR,
    fault_severity=15.0,
)


def test_same_seed_reproduces_identical_series() -> None:
    a = generate_series(BEARING, duration_hours=72, dt_minutes=10, seed=42)
    b = generate_series(BEARING, duration_hours=72, dt_minutes=10, seed=42)
    assert np.array_equal(a.vib_rms, b.vib_rms)
    assert np.array_equal(a.temp_c, b.temp_c)


def test_different_seed_differs() -> None:
    a = generate_series(BEARING, duration_hours=72, dt_minutes=10, seed=42)
    b = generate_series(BEARING, duration_hours=72, dt_minutes=10, seed=43)
    assert not np.array_equal(a.vib_rms, b.vib_rms)


def test_sample_count_matches_duration_and_interval() -> None:
    series = generate_series(HEALTHY, duration_hours=72, dt_minutes=10, seed=1)
    assert len(series.hours) == 72 * 6
    assert len(series.vib_rms) == len(series.hours) == len(series.temp_c)


def test_healthy_asset_holds_baseline() -> None:
    series = generate_series(HEALTHY, duration_hours=72, dt_minutes=10, seed=7)
    first_day = series.vib_rms[: len(series.vib_rms) // 3]
    last_day = series.vib_rms[-len(series.vib_rms) // 3 :]
    assert abs(float(np.mean(last_day)) - float(np.mean(first_day))) < 0.1
    assert float(np.max(np.abs(series.vib_rms - HEALTHY.baseline_vib_rms))) < 0.5


def test_bearing_wear_grows_vibration_toward_severity() -> None:
    series = generate_series(BEARING, duration_hours=72, dt_minutes=10, seed=7)
    start = float(np.mean(series.vib_rms[:30]))
    end = float(np.mean(series.vib_rms[-30:]))
    # severity 3.0 → end RMS ≈ sqrt(1 + 3²) ≈ 3.16× baseline
    assert end > 2.5 * start
    assert end == pytest.approx(np.sqrt(1 + 3.0**2), rel=0.15)


def test_seal_wear_drifts_temperature() -> None:
    series = generate_series(SEAL, duration_hours=72, dt_minutes=10, seed=7)
    start = float(np.mean(series.temp_c[:30]))
    end = float(np.mean(series.temp_c[-30:]))
    assert end - start > 0.8 * SEAL.fault_severity


def test_nonpositive_duration_raises() -> None:
    with pytest.raises(ValueError):
        generate_series(HEALTHY, duration_hours=0, dt_minutes=10, seed=1)


def test_nonpositive_interval_raises() -> None:
    with pytest.raises(ValueError):
        generate_series(HEALTHY, duration_hours=72, dt_minutes=0, seed=1)
