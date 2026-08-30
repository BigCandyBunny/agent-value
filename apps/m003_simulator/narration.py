"""Narration guard: LLM prose may only carry figures the engine computed.

Author: Leif Naess
"""

import re

from apps.m003_simulator.engine import SimulationResult

# Small counts (quarters, plant counts) that prose may use freely without
# matching an engine figure.
_FREE_INT_MAX = 12

# A prose figure may appear scaled: MNOK (1e6), kNOK (1e3), or as a percent
# of a 0-1 probability (1/100).
_SCALES = (1.0, 1e3, 1e6, 0.01)

# Grouped forms first ("3,589,143", "3.589.143", "12 400 000" — groups of
# exactly three digits, optional decimal tail), then plain with an optional
# decimal part. Group separators of non-3 digits never merge ("quarter 1, 2").
_NUMBER_RE = re.compile(
    "[-−]?\\d{1,3}(?:[ ,.  ]\\d{3})+(?:[.,]\\d+)?|[-−]?\\d+(?:[.,]\\d+)?"
)

_SPACE_RE = re.compile("[   ]")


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
        # Structural labels of the output itself: the percentile names and
        # the width of the p5-p95 interval ("a 90% range").
        5.0,
        50.0,
        95.0,
        90.0,
    ]
    return [float(f) for f in figures]


def validate_narration(text: str, allowed: list[float]) -> None:
    """Reject narration containing figures outside the allowed set.

    Each numeric token must, under at least one locale reading, match an
    allowed figure at one of the accepted scales (plain, kNOK, MNOK,
    percent) within print precision, or be a small structural integer
    (<= 12).

    Args:
        text: The narration to check.
        allowed: Figures from `allowed_figures`.

    Raises:
        NarrationRejected: On the first unmatched token.

    Author: Leif Naess
    """
    for token_candidates in _parse_numbers(text):
        token_ok = any(
            (number.is_integer() and abs(number) <= _FREE_INT_MAX)
            or any(
                _matches(number, decimals, scale, fig)
                for scale in _SCALES
                for fig in allowed
            )
            for number, decimals in token_candidates
        )
        if not token_ok:
            values = [n for n, _ in token_candidates]
            raise NarrationRejected(
                f"figure {values} does not match any engine-produced value"
            )


def _matches(number: float, decimals: int, scale: float, fig: float) -> bool:
    """Magnitude match at one scale, within print precision.

    Sign is deliberately ignored — prose carries direction in words ("falls
    by 1.8 MNOK") while the engine figure is signed. Tolerance is the larger
    of 0.5% and half a unit in the number's last printed decimal, so a
    correctly rounded "2.9 MNOK" for -2 876 630 passes while "3.1" fails.

    Author: Leif Naess
    """
    scaled = abs(number) * scale
    target = abs(fig)
    half_ulp = 0.5 * 10.0 ** (-decimals) * scale
    tolerance = max(0.005 * target, half_ulp, 1e-9)
    return abs(scaled - target) <= tolerance


def _parse_numbers(text: str) -> list[list[tuple[float, int]]]:
    """Per numeric token, the candidate (value, printed-decimals) readings.

    Handles decimal commas and dots, space/comma/dot thousand grouping, and
    the genuinely ambiguous single three-digit group ("1,234"), which yields
    both readings — a token passes validation if any reading matches.

    Author: Leif Naess
    """
    tokens: list[list[tuple[float, int]]] = []
    for token in _NUMBER_RE.findall(text):
        cleaned = _SPACE_RE.sub("", token.replace("−", "-"))
        tokens.append(_candidates(cleaned))
    return tokens


def _candidates(token: str) -> list[tuple[float, int]]:
    """Candidate readings of one cleaned numeric token.

    Author: Leif Naess
    """
    has_comma = "," in token
    has_dot = "." in token
    if has_comma and has_dot:
        # The later separator kind is the decimal one.
        if token.rfind(",") > token.rfind("."):
            normalized = token.replace(".", "").replace(",", ".")
        else:
            normalized = token.replace(",", "")
        frac = normalized.rsplit(".", 1)[1] if "." in normalized else ""
        return [(float(normalized), len(frac))]
    separator = "," if has_comma else "." if has_dot else None
    if separator is None:
        return [(float(token), 0)]
    parts = token.split(separator)
    if len(parts) > 2:
        return [(float("".join(parts)), 0)]
    fraction = parts[1]
    readings = [(float(f"{parts[0]}.{fraction}"), len(fraction))]
    if len(fraction) == 3:
        # "1,234": decimal in one locale, a thousand group in another.
        readings.append((float(parts[0] + fraction), 0))
    return readings
