"""Tests for the narration guard — no invented numbers reach the UI.

Author: Leif Naess
"""

import pytest

from apps.m003_simulator.engine import SimulationResult, Stats
from apps.m003_simulator.narration import (
    NarrationRejected,
    allowed_figures,
    validate_narration,
)

RESULT = SimulationResult(
    baseline=Stats(
        mean=14_200_000.0, p5=11_000_000.0, p50=14_100_000.0, p95=17_500_000.0
    ),
    shocked=Stats(
        mean=12_400_000.0, p5=8_900_000.0, p50=12_300_000.0, p95=15_800_000.0
    ),
    delta_mean=-1_800_000.0,
    prob_negative_shocked=0.03,
    tornado={
        "energy_spot_price": -1_700_000.0,
        "demand_volume": -80_000.0,
        "other_variable_cost": -20_000.0,
    },
    per_plant_delta_mean={"plant-skien": -1_000_000.0, "plant-fredrikstad": -800_000.0},
    n_paths=5000,
    seed=2026,
    horizon_quarters=1,
)

ALLOWED = allowed_figures(RESULT)


def test_allowed_figures_cover_the_result() -> None:
    assert 14_200_000.0 in ALLOWED
    assert -1_800_000.0 in ALLOWED
    assert 0.03 in ALLOWED or 3.0 in ALLOWED


def test_valid_narration_passes() -> None:
    validate_narration(
        "Expected margin falls from 14.2 MNOK to 12.4 MNOK (−1.8 MNOK) over "
        "1 quarter across 2 plants; the probability of a negative quarter is 3%.",
        ALLOWED,
    )


def test_invented_figure_is_rejected() -> None:
    with pytest.raises(NarrationRejected):
        validate_narration("Margins fall by 9.9 MNOK.", ALLOWED)


def test_close_but_wrong_figure_is_rejected() -> None:
    with pytest.raises(NarrationRejected):
        validate_narration("Expected margin falls to 12.9 MNOK.", ALLOWED)


def test_norwegian_formatting_accepted() -> None:
    validate_narration("Forventet margin faller til 12,4 MNOK.", ALLOWED)


def test_thousand_separated_full_figures_accepted() -> None:
    validate_narration("The shocked mean is 12 400 000 NOK.", ALLOWED)


def test_small_structural_integers_allowed() -> None:
    validate_narration("Across 2 plants over 4 quarters.", ALLOWED)


def test_number_free_narration_passes() -> None:
    validate_narration("Margins fall materially under this shock.", ALLOWED)
