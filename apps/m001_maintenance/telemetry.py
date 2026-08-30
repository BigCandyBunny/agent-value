"""Synthetic telemetry with physically plausible degradation.

Bearing wear grows an exponential defect component that adds to baseline
vibration in quadrature (RMS of independent components); seal wear drifts
bearing-housing temperature linearly. Healthy assets hold baseline plus noise.

Author: Leif Naess
"""

from dataclasses import dataclass
from enum import Enum

import numpy as np
from numpy.typing import NDArray

# Defect amplitude at t=0 as a fraction of its end-of-series value; sets the
# exponential growth rate so early samples look healthy and the ramp is visible.
_DEFECT_START_FRACTION = 0.02


class Fault(Enum):
    """Fault mode injected into a synthetic asset."""

    NONE = "none"
    BEARING_WEAR = "bearing_wear"
    SEAL_WEAR = "seal_wear"


@dataclass(frozen=True)
class AssetSpec:
    """Static description of one synthetic asset.

    Attributes:
        asset_id: Stable identifier.
        baseline_vib_rms: Healthy vibration RMS in mm/s.
        baseline_temp_c: Healthy bearing-housing temperature in °C.
        fault: Injected fault mode.
        fault_severity: Defect amplitude at end of series, as a multiple of
            baseline vibration RMS (bearing wear) — or temperature rise in °C
            over the full series (seal wear).
        noise_std_vib: Gaussian noise std on vibration, mm/s.
        noise_std_temp: Gaussian noise std on temperature, °C.
    """

    asset_id: str
    baseline_vib_rms: float
    baseline_temp_c: float
    fault: Fault = Fault.NONE
    fault_severity: float = 0.0
    noise_std_vib: float = 0.05
    noise_std_temp: float = 0.2


@dataclass(frozen=True)
class TelemetrySeries:
    """One asset's generated telemetry."""

    asset_id: str
    hours: NDArray[np.float64]
    vib_rms: NDArray[np.float64]
    temp_c: NDArray[np.float64]


def generate_series(
    spec: AssetSpec, duration_hours: float, dt_minutes: float, seed: int
) -> TelemetrySeries:
    """Generate a seeded, reproducible telemetry series for one asset.

    Args:
        spec: Asset description including fault mode.
        duration_hours: Length of the series in hours.
        dt_minutes: Sample interval in minutes.
        seed: RNG seed; identical inputs yield identical series.

    Returns:
        The generated series.

    Raises:
        ValueError: If duration or interval is not positive.

    Author: Leif Naess
    """
    if duration_hours <= 0:
        raise ValueError(f"duration_hours must be positive, got {duration_hours}")
    if dt_minutes <= 0:
        raise ValueError(f"dt_minutes must be positive, got {dt_minutes}")

    n_samples = int(duration_hours * 60 / dt_minutes)
    hours = np.arange(n_samples, dtype=np.float64) * (dt_minutes / 60.0)
    rng = np.random.default_rng(seed)

    vib = np.full(n_samples, spec.baseline_vib_rms, dtype=np.float64)
    temp = np.full(n_samples, spec.baseline_temp_c, dtype=np.float64)

    if spec.fault is Fault.BEARING_WEAR:
        progress = hours / duration_hours
        end_amplitude = spec.fault_severity * spec.baseline_vib_rms
        growth_rate = -np.log(_DEFECT_START_FRACTION)
        defect = end_amplitude * _DEFECT_START_FRACTION * np.exp(growth_rate * progress)
        vib = np.sqrt(vib**2 + defect**2)
    elif spec.fault is Fault.SEAL_WEAR:
        temp = temp + spec.fault_severity * (hours / duration_hours)

    vib = vib + rng.normal(0.0, spec.noise_std_vib, n_samples)
    temp = temp + rng.normal(0.0, spec.noise_std_temp, n_samples)

    return TelemetrySeries(spec.asset_id, hours, vib, temp)
