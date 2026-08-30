"""Tests for breach detection.

Author: Leif Naess
"""

import numpy as np
import pytest

from apps.m001_maintenance.telemetry import TelemetrySeries
from apps.m001_maintenance.trigger import Breach, NoTelemetryError, detect_breach


def _series(vib: list[float]) -> TelemetrySeries:
    n = len(vib)
    return TelemetrySeries(
        asset_id="P-101",
        hours=np.arange(n, dtype=np.float64),
        vib_rms=np.array(vib, dtype=np.float64),
        temp_c=np.full(n, 55.0),
    )


def test_sustained_breach_detected_at_first_crossing() -> None:
    series = _series([1.0, 1.0, 2.6, 2.7, 2.8, 2.9, 1.0])
    breach = detect_breach(series, threshold_vib_rms=2.5, min_samples=3)
    assert isinstance(breach, Breach)
    assert breach.start_hour == 2.0
    assert breach.peak_vib_rms == 2.9
    assert breach.asset_id == "P-101"


def test_short_spike_is_not_a_breach() -> None:
    series = _series([1.0, 2.9, 1.0, 2.9, 1.0])
    assert detect_breach(series, threshold_vib_rms=2.5, min_samples=3) is None


def test_healthy_series_has_no_breach() -> None:
    series = _series([1.0, 1.1, 0.9, 1.0])
    assert detect_breach(series, threshold_vib_rms=2.5) is None


def test_breach_at_end_of_series_detected() -> None:
    series = _series([1.0, 1.0, 2.6, 2.7, 2.8])
    breach = detect_breach(series, threshold_vib_rms=2.5, min_samples=3)
    assert breach is not None
    assert breach.start_hour == 2.0


def test_empty_series_raises_not_none() -> None:
    empty = _series([])
    with pytest.raises(NoTelemetryError):
        detect_breach(empty, threshold_vib_rms=2.5)


def test_nonpositive_threshold_raises() -> None:
    series = _series([1.0, 1.0])
    with pytest.raises(ValueError):
        detect_breach(series, threshold_vib_rms=0.0)


def test_nonpositive_min_samples_raises() -> None:
    series = _series([1.0, 1.0])
    with pytest.raises(ValueError):
        detect_breach(series, threshold_vib_rms=2.5, min_samples=0)
