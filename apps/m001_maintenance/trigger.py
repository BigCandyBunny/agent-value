"""Breach detection on telemetry: sustained threshold crossings trigger the agent.

Author: Leif Naess
"""

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from apps.m001_maintenance.telemetry import TelemetrySeries


class NoTelemetryError(Exception):
    """Raised when breach detection is asked to run on an empty series.

    An empty series must never read as "no breach" — absence of evidence is
    not evidence of absence.
    """


@dataclass(frozen=True)
class Breach:
    """A sustained threshold crossing."""

    asset_id: str
    start_hour: float
    peak_vib_rms: float


def detect_breach(
    series: TelemetrySeries, threshold_vib_rms: float, min_samples: int = 3
) -> Breach | None:
    """Find the first sustained vibration breach in a series.

    Args:
        series: Telemetry to scan.
        threshold_vib_rms: Vibration RMS threshold in mm/s.
        min_samples: Consecutive samples above threshold required to count.

    Returns:
        The first breach, or None when the series genuinely never sustains a
        crossing.

    Raises:
        NoTelemetryError: If the series is empty.
        ValueError: If threshold or min_samples is not positive.

    Author: Leif Naess
    """
    if threshold_vib_rms <= 0:
        raise ValueError(f"threshold_vib_rms must be positive, got {threshold_vib_rms}")
    if min_samples <= 0:
        raise ValueError(f"min_samples must be positive, got {min_samples}")
    if len(series.vib_rms) == 0:
        raise NoTelemetryError(f"no telemetry for asset {series.asset_id!r}")

    above = series.vib_rms > threshold_vib_rms
    run_length = 0
    for i, is_above in enumerate(above):
        run_length = run_length + 1 if is_above else 0
        if run_length == min_samples:
            start = i - min_samples + 1
            peak = float(np.max(series.vib_rms[start : _run_end(above, start)]))
            return Breach(
                asset_id=series.asset_id,
                start_hour=float(series.hours[start]),
                peak_vib_rms=peak,
            )
    return None


def _run_end(above: NDArray[np.bool_], start: int) -> int:
    """Index one past the end of the True-run beginning at `start`.

    Args:
        above: Boolean mask of samples over threshold.
        start: Index where the run begins.

    Returns:
        Exclusive end index of the run.

    Author: Leif Naess
    """
    i = start
    while i < len(above) and above[i]:
        i += 1
    return i
