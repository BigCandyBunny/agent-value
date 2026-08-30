"""Cost meter: convert Claude API token usage to NOK for live display.

Author: Leif Naess
"""

from dataclasses import dataclass
from decimal import Decimal

# Anthropic first-party list prices, USD per million tokens (input, output),
# as of 2026-08-30. Stale prices display wrong costs — update alongside model IDs.
_PRICES_USD_PER_MTOK: dict[str, tuple[Decimal, Decimal]] = {
    "claude-fable-5": (Decimal(10), Decimal(50)),
    "claude-opus-5": (Decimal(5), Decimal(25)),
    "claude-sonnet-5": (Decimal(2), Decimal(10)),
    "claude-haiku-4-5": (Decimal(1), Decimal(5)),
}

# Cache reads are billed at 0.1× the model's input-token price.
_CACHE_READ_FACTOR = Decimal("0.1")

_MTOK = Decimal(1_000_000)
_QUANTUM = Decimal("0.0001")


class UnknownModelError(Exception):
    """Raised when no price is on file for a model ID."""


@dataclass(frozen=True)
class TokenUsage:
    """Token counts from one API response's `usage` block."""

    input_tokens: int
    output_tokens: int
    cache_read_input_tokens: int = 0


def cost_nok(usage: TokenUsage, model: str, usd_to_nok: Decimal) -> Decimal:
    """Compute the NOK cost of one API call.

    Args:
        usage: Token counts from the response.
        model: Claude model ID the call was made with.
        usd_to_nok: USD→NOK conversion rate to apply.

    Returns:
        Cost in NOK, quantized to 4 decimal places.

    Raises:
        UnknownModelError: If the model has no price on file.
        ValueError: If any token count is negative.

    Author: Leif Naess
    """
    if model not in _PRICES_USD_PER_MTOK:
        raise UnknownModelError(f"no price on file for model {model!r}")
    counts = (usage.input_tokens, usage.output_tokens, usage.cache_read_input_tokens)
    if any(count < 0 for count in counts):
        raise ValueError(f"negative token count in usage: {usage}")
    price_in, price_out = _PRICES_USD_PER_MTOK[model]
    usd = (
        Decimal(usage.input_tokens) * price_in
        + Decimal(usage.output_tokens) * price_out
        + Decimal(usage.cache_read_input_tokens) * price_in * _CACHE_READ_FACTOR
    ) / _MTOK
    return (usd * usd_to_nok).quantize(_QUANTUM)


class CostMeter:
    """Accumulates per-call costs into a session total.

    Author: Leif Naess
    """

    def __init__(self, usd_to_nok: Decimal) -> None:
        """Initialize an empty meter.

        Args:
            usd_to_nok: USD→NOK conversion rate applied to every call.

        Author: Leif Naess
        """
        self._usd_to_nok = usd_to_nok
        self._total = Decimal(0)
        self._calls = 0

    def add(self, usage: TokenUsage, model: str) -> Decimal:
        """Record one call and return its cost in NOK.

        Args:
            usage: Token counts from the response.
            model: Claude model ID the call was made with.

        Returns:
            Cost of this call in NOK.

        Raises:
            UnknownModelError: If the model has no price on file.
            ValueError: If any token count is negative.

        Author: Leif Naess
        """
        cost = cost_nok(usage, model, self._usd_to_nok)
        self._total += cost
        self._calls += 1
        return cost

    @property
    def total_nok(self) -> Decimal:
        """Session total in NOK."""
        return self._total

    @property
    def calls(self) -> int:
        """Number of calls recorded."""
        return self._calls
