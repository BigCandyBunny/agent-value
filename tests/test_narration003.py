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


def test_comma_grouped_figures_accepted() -> None:
    # Live regression: "3,589,143 NOK" was split into 3,589 + 143 and the
    # orphan 143 rejected — the narrator had quoted the exact engine figure.
    allowed = [*ALLOWED, 3_589_143.0]
    validate_narration("Baseline mean margin is 3,589,143 NOK.", allowed)


def test_european_dot_grouped_figures_accepted() -> None:
    allowed = [*ALLOWED, 3_589_143.0]
    validate_narration("Grunnlinjen er 3.589.143 kroner.", allowed)


def test_ambiguous_single_group_matches_either_reading() -> None:
    # "1,234" may be 1234 or 1.234 — accept if either reading matches.
    validate_narration("A shift of 1,234 kNOK.", [*ALLOWED, 1_234_000.0])
    validate_narration("A factor shift of 1,234.", [*ALLOWED, 1.234])


def test_small_structural_integers_allowed() -> None:
    validate_narration("Across 2 plants over 4 quarters.", ALLOWED)


def test_percentile_labels_allowed() -> None:
    # Live regression: "the 5th-95th percentile range (a 90% interval)" names
    # the output's own structure, not an invented figure.
    validate_narration(
        "The 5th to 95th percentile range spans a 90% interval.", ALLOWED
    )


def test_number_free_narration_passes() -> None:
    validate_narration("Margins fall materially under this shock.", ALLOWED)


def test_direction_in_words_magnitude_in_figure() -> None:
    # Live regression: delta_mean is -1.8 MNOK; prose says "falls by 1.8 MNOK"
    # with a positive token. Sign lives in the words, magnitude in the figure.
    validate_narration("The margin falls by 1.8 MNOK.", ALLOWED)


def test_one_decimal_rounding_of_awkward_figure_passes() -> None:
    # Live regression: -2 876 630 rounds to "2.9 MNOK" — 0.8% off, but within
    # half a unit in the last printed decimal place.
    allowed = [*ALLOWED, -2_876_630.0]
    validate_narration("Margins fall by 2.9 MNOK under this shock.", allowed)


def test_wrong_figure_still_rejected_despite_rounding_tolerance() -> None:
    allowed = [*ALLOWED, -2_876_630.0]
    with pytest.raises(NarrationRejected):
        validate_narration("Margins fall by 3.1 MNOK.", allowed)
