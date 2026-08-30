"""Property tests for the Monte Carlo engine.

Author: Leif Naess
"""

from dataclasses import replace

import pytest

from apps.m003_simulator.engine import (
    PlantModel,
    ScenarioSpec,
    simulate,
)

SKIEN = PlantModel(
    plant_id="plant-skien",
    name="Skien Verk",
    quarterly_volume_units=100_000,
    revenue_per_unit_nok=180.0,
    energy_mwh_per_unit=0.12,
    hedged_share=0.6,
    hedged_price_nok_mwh=450.0,
    spot_price_nok_mwh=600.0,
    other_var_cost_per_unit_nok=95.0,
    fixed_cost_quarter_nok=3_000_000.0,
)
FREDRIKSTAD = replace(
    SKIEN,
    plant_id="plant-fredrikstad",
    name="Fredrikstad Verk",
    quarterly_volume_units=60_000,
    hedged_share=0.2,
)
PLANTS = [SKIEN, FREDRIKSTAD]

SPOT_SHOCK = ScenarioSpec(
    shock_variable="energy_spot_price",
    magnitude=0.4,
    horizon_quarters=1,
    plant_ids=None,
)


def test_same_seed_is_bit_identical() -> None:
    a = simulate(PLANTS, SPOT_SHOCK, n_paths=5000, seed=7)
    b = simulate(PLANTS, SPOT_SHOCK, n_paths=5000, seed=7)
    assert a == b


def test_different_seed_differs() -> None:
    a = simulate(PLANTS, SPOT_SHOCK, n_paths=5000, seed=7)
    b = simulate(PLANTS, SPOT_SHOCK, n_paths=5000, seed=8)
    assert a.shocked.mean != b.shocked.mean


def test_zero_magnitude_shock_equals_baseline() -> None:
    zero = ScenarioSpec("energy_spot_price", 0.0, 1, None)
    result = simulate(PLANTS, zero, n_paths=5000, seed=7)
    assert result.shocked == result.baseline
    assert result.delta_mean == 0.0


def test_energy_price_shock_reduces_margin() -> None:
    result = simulate(PLANTS, SPOT_SHOCK, n_paths=5000, seed=7)
    assert result.delta_mean < 0
    assert result.shocked.mean < result.baseline.mean


def test_demand_increase_raises_margin() -> None:
    up = ScenarioSpec("demand_volume", 0.2, 1, None)
    result = simulate(PLANTS, up, n_paths=5000, seed=7)
    assert result.delta_mean > 0


def test_hedging_dampens_energy_shock() -> None:
    # Same plant, hedged 90% vs 10%: the hedged plant loses less.
    hedged = [replace(SKIEN, hedged_share=0.9)]
    exposed = [replace(SKIEN, hedged_share=0.1)]
    d_hedged = simulate(hedged, SPOT_SHOCK, n_paths=5000, seed=7).delta_mean
    d_exposed = simulate(exposed, SPOT_SHOCK, n_paths=5000, seed=7).delta_mean
    assert abs(d_hedged) < abs(d_exposed)


def test_scope_limits_shock_to_named_plant() -> None:
    scoped = ScenarioSpec("energy_spot_price", 0.4, 1, ["plant-skien"])
    result = simulate(PLANTS, scoped, n_paths=5000, seed=7)
    assert result.per_plant_delta_mean["plant-skien"] < 0
    assert result.per_plant_delta_mean["plant-fredrikstad"] == pytest.approx(0.0)


def test_longer_horizon_scales_margin() -> None:
    q1 = simulate(PLANTS, SPOT_SHOCK, n_paths=5000, seed=7)
    q2 = simulate(PLANTS, replace(SPOT_SHOCK, horizon_quarters=2), n_paths=5000, seed=7)
    assert q2.baseline.mean == pytest.approx(2 * q1.baseline.mean, rel=0.02)


def test_percentiles_are_ordered() -> None:
    result = simulate(PLANTS, SPOT_SHOCK, n_paths=5000, seed=7)
    for stats in (result.baseline, result.shocked):
        assert stats.p5 < stats.p50 < stats.p95


def test_tornado_names_all_variables_and_energy_dominates() -> None:
    result = simulate(PLANTS, SPOT_SHOCK, n_paths=5000, seed=7)
    assert set(result.tornado) == {
        "energy_spot_price",
        "demand_volume",
        "other_variable_cost",
    }
    # The shocked variable must dominate its own tornado.
    energy = abs(result.tornado["energy_spot_price"])
    assert energy > abs(result.tornado["other_variable_cost"])


def test_unknown_shock_variable_raises() -> None:
    with pytest.raises(ValueError):
        simulate(PLANTS, ScenarioSpec("vibes", 0.4, 1, None), seed=7)


def test_unknown_plant_scope_raises() -> None:
    with pytest.raises(ValueError):
        simulate(PLANTS, ScenarioSpec("demand_volume", 0.1, 1, ["plant-nope"]), seed=7)


def test_empty_plants_raise() -> None:
    with pytest.raises(ValueError):
        simulate([], SPOT_SHOCK, seed=7)


def test_nonpositive_paths_raise() -> None:
    with pytest.raises(ValueError):
        simulate(PLANTS, SPOT_SHOCK, n_paths=0, seed=7)
