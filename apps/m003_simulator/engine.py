"""Deterministic Monte Carlo engine — the LLM never touches this arithmetic.

Multipliers are lognormal with the mean pinned to (1 + magnitude) for the
shocked variable and 1.0 otherwise, so a zero-magnitude scenario reproduces
the baseline exactly under the same seed.

Author: Leif Naess
"""

from dataclasses import dataclass

import numpy as np

SHOCK_VARIABLES = ("energy_spot_price", "demand_volume", "other_variable_cost")


@dataclass(frozen=True)
class PlantModel:
    """One plant's quarterly economics (synthetic)."""

    plant_id: str
    name: str
    quarterly_volume_units: float
    revenue_per_unit_nok: float
    energy_mwh_per_unit: float
    hedged_share: float
    hedged_price_nok_mwh: float
    spot_price_nok_mwh: float
    other_var_cost_per_unit_nok: float
    fixed_cost_quarter_nok: float
    spot_sigma: float = 0.15
    demand_sigma: float = 0.05
    other_cost_sigma: float = 0.02


@dataclass(frozen=True)
class ScenarioSpec:
    """Engine-facing scenario: which variable, how hard, where, how long."""

    shock_variable: str
    magnitude: float
    horizon_quarters: int
    plant_ids: list[str] | None  # None = all plants


@dataclass(frozen=True)
class Stats:
    """Distribution summary of total margin over the horizon, NOK."""

    mean: float
    p5: float
    p50: float
    p95: float


@dataclass(frozen=True)
class SimulationResult:
    """Everything the UI and the narrator may quote."""

    baseline: Stats
    shocked: Stats
    delta_mean: float
    prob_negative_shocked: float
    tornado: dict[str, float]
    per_plant_delta_mean: dict[str, float]
    n_paths: int
    seed: int
    horizon_quarters: int


def simulate(
    plants: list[PlantModel],
    scenario: ScenarioSpec,
    n_paths: int = 5000,
    seed: int = 2026,
) -> SimulationResult:
    """Run baseline and shocked Monte Carlo under one seed.

    Args:
        plants: Company model.
        scenario: The shock to apply.
        n_paths: Monte Carlo paths (>= 5000 for the demo).
        seed: RNG seed; identical inputs yield bit-identical results.

    Returns:
        Distribution statistics, tornado, and per-plant deltas.

    Raises:
        ValueError: On an unknown shock variable, empty plant list,
            non-positive paths/horizon, or unknown plant id in scope.

    Author: Leif Naess
    """
    if not plants:
        raise ValueError("plant list is empty")
    if n_paths <= 0:
        raise ValueError(f"n_paths must be positive, got {n_paths}")
    if scenario.horizon_quarters <= 0:
        raise ValueError(f"horizon must be positive, got {scenario.horizon_quarters}")
    if scenario.shock_variable not in SHOCK_VARIABLES:
        raise ValueError(f"unknown shock variable {scenario.shock_variable!r}")
    all_ids = {p.plant_id for p in plants}
    scoped = all_ids if scenario.plant_ids is None else set(scenario.plant_ids)
    if not scoped <= all_ids:
        raise ValueError(f"unknown plant ids in scope: {sorted(scoped - all_ids)}")

    rng = np.random.default_rng(seed)
    # One draw of standard normals shared by every engine pass, so baseline
    # and shocked runs differ only in the mean shift — a zero-magnitude
    # scenario is bit-identical to baseline.
    z = rng.standard_normal(
        (n_paths, scenario.horizon_quarters, len(plants), len(SHOCK_VARIABLES))
    )

    def margins(
        shocked_vars: dict[str, float], with_noise: set[str]
    ) -> tuple[np.ndarray, dict[str, np.ndarray]]:
        total = np.zeros(n_paths)
        per_plant: dict[str, np.ndarray] = {}
        for pi, plant in enumerate(plants):
            sigmas = {
                "energy_spot_price": plant.spot_sigma,
                "demand_volume": plant.demand_sigma,
                "other_variable_cost": plant.other_cost_sigma,
            }
            plant_total = np.zeros(n_paths)
            for q in range(scenario.horizon_quarters):
                mult: dict[str, np.ndarray] = {}
                for vi, var in enumerate(SHOCK_VARIABLES):
                    mag = (
                        shocked_vars.get(var, 0.0) if plant.plant_id in scoped else 0.0
                    )
                    sigma = sigmas[var] if var in with_noise else 0.0
                    mu = np.log(1.0 + mag) - 0.5 * sigma**2
                    mult[var] = np.exp(mu + sigma * z[:, q, pi, vi])
                volume = plant.quarterly_volume_units * mult["demand_volume"]
                revenue = volume * plant.revenue_per_unit_nok
                other = (
                    volume
                    * plant.other_var_cost_per_unit_nok
                    * mult["other_variable_cost"]
                )
                energy_price = (
                    plant.hedged_share * plant.hedged_price_nok_mwh
                    + (1.0 - plant.hedged_share)
                    * plant.spot_price_nok_mwh
                    * mult["energy_spot_price"]
                )
                energy = volume * plant.energy_mwh_per_unit * energy_price
                plant_total = plant_total + (
                    revenue - other - energy - plant.fixed_cost_quarter_nok
                )
            per_plant[plant.plant_id] = plant_total
            total = total + plant_total
        return total, per_plant

    all_noise: set[str] = set(SHOCK_VARIABLES)
    shock = {scenario.shock_variable: scenario.magnitude}
    base_paths, base_per_plant = margins({}, all_noise)
    shocked_paths, shocked_per_plant = margins(shock, all_noise)

    # Tornado: isolated mean effect of each variable (its shock, if any, plus
    # its own noise), all other variables held deterministic.
    det_mean = float(np.mean(margins({}, set())[0]))
    tornado = {
        var: float(
            np.mean(
                margins(
                    {var: shock.get(var, 0.0)},
                    {var},
                )[0]
            )
        )
        - det_mean
        for var in SHOCK_VARIABLES
    }

    def stats(paths: np.ndarray) -> Stats:
        p5, p50, p95 = np.percentile(paths, [5, 50, 95])
        return Stats(
            mean=float(np.mean(paths)), p5=float(p5), p50=float(p50), p95=float(p95)
        )

    return SimulationResult(
        baseline=stats(base_paths),
        shocked=stats(shocked_paths),
        delta_mean=float(np.mean(shocked_paths) - np.mean(base_paths)),
        prob_negative_shocked=float(np.mean(shocked_paths < 0)),
        tornado=tornado,
        per_plant_delta_mean={
            pid: float(np.mean(shocked_per_plant[pid]) - np.mean(base_per_plant[pid]))
            for pid in base_per_plant
        },
        n_paths=n_paths,
        seed=seed,
        horizon_quarters=scenario.horizon_quarters,
    )
