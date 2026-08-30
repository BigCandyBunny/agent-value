"""Narration guard: LLM prose may only carry figures the engine computed.

Author: Leif Naess
"""

import math
import re

from apps.m003_simulator.engine import SimulationResult

# Small counts (quarters, plant counts) that prose may use freely without
# matching an engine figure.
_FREE_INT_MAX = 12

# A prose figure may appear scaled: MNOK (1e6), kNOK (1e3), or as a percent
# of a 0-1 probability (1/100).
_SCALES = (1.0, 1e3, 1e6, 0.01)

_NUMBER_RE = re.compile(r"[-−]?\d[\d   ]*(?:[.,]\d+)?")


class NarrationRejected(Exception):
    """Raised when narration carries a number the engine did not produce."""


def allowed_figures(result: SimulationResult) -> list[float]:
    """Every number the narrator is allowed to quote.

    Author: Leif Naess
    """
    figures = [
        result.baseline.mean,
        result.baseline.p5,
        result.baseline.p50,
        result.baseline.p95,
        result.shocked.mean,
        result.shocked.p5,
        result.shocked.p50,
        result.shocked.p95,
        result.delta_mean,
        result.prob_negative_shocked,
        result.prob_negative_shocked * 100.0,
        float(result.n_paths),
        float(result.horizon_quarters),
        *result.tornado.values(),
        *result.per_plant_delta_mean.values(),
    ]
    return [float(f) for f in figures]


def validate_narration(text: str, allowed: list[float]) -> None:
    """Reject narration containing figures outside the allowed set.

    Each parsed number must match an allowed figure within 0.5% at one of
    the accepted scales (plain, kNOK, MNOK, percent), or be a small
    structural integer (<= 12).

    Args:
        text: The narration to check.
        allowed: Figures from `allowed_figures`.

    Raises:
        NarrationRejected: On the first unmatched figure.

    Author: Leif Naess
    """
    for number in _parse_numbers(text):
        if number.is_integer() and abs(number) <= _FREE_INT_MAX:
            continue
        if not any(
            math.isclose(number * scale, fig, rel_tol=0.005, abs_tol=1e-9)
            for scale in _SCALES
            for fig in allowed
        ):
            raise NarrationRejected(
                f"figure {number} does not match any engine-produced value"
            )


def _parse_numbers(text: str) -> list[float]:
    """Extract numeric tokens, handling '12 400', '12,4', '12.4', '−3'.

    Author: Leif Naess
    """
    numbers: list[float] = []
    for token in _NUMBER_RE.findall(text):
        cleaned = (
            token.replace("−", "-").replace(" ", "").replace(" ", "").replace(" ", "")
        )
        cleaned = cleaned.replace(",", ".")
        numbers.append(float(cleaned))
    return numbers
