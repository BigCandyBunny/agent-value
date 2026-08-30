"""Tests for the chassis cost meter.

Author: Leif Naess
"""

from decimal import Decimal

import pytest

from chassis.costs import CostMeter, TokenUsage, UnknownModelError, cost_nok

FX = Decimal(10)  # test-fixed USD→NOK rate


def test_cost_known_model_input_and_output() -> None:
    # Sonnet 5: $2/MTok in, $10/MTok out → 100K in + 20K out = $0.40 → 4 NOK.
    usage = TokenUsage(input_tokens=100_000, output_tokens=20_000)
    assert cost_nok(usage, "claude-sonnet-5", usd_to_nok=FX) == Decimal("4.0000")


def test_cache_read_tokens_billed_at_one_tenth_input() -> None:
    # 1M cache-read on Sonnet 5 = $2 × 0.1 = $0.20 → 2 NOK.
    usage = TokenUsage(
        input_tokens=0, output_tokens=0, cache_read_input_tokens=1_000_000
    )
    assert cost_nok(usage, "claude-sonnet-5", usd_to_nok=FX) == Decimal("2.0000")


def test_zero_usage_costs_zero() -> None:
    usage = TokenUsage(input_tokens=0, output_tokens=0)
    assert cost_nok(usage, "claude-haiku-4-5", usd_to_nok=FX) == Decimal("0.0000")


def test_unknown_model_raises() -> None:
    usage = TokenUsage(input_tokens=1, output_tokens=1)
    with pytest.raises(UnknownModelError):
        cost_nok(usage, "gpt-99-turbo", usd_to_nok=FX)


def test_negative_tokens_raise() -> None:
    usage = TokenUsage(input_tokens=-1, output_tokens=0)
    with pytest.raises(ValueError):
        cost_nok(usage, "claude-sonnet-5", usd_to_nok=FX)


def test_meter_accumulates_across_calls() -> None:
    meter = CostMeter(usd_to_nok=FX)
    first = meter.add(
        TokenUsage(input_tokens=100_000, output_tokens=20_000), "claude-sonnet-5"
    )
    second = meter.add(
        TokenUsage(input_tokens=100_000, output_tokens=20_000), "claude-haiku-4-5"
    )
    assert first == Decimal("4.0000")
    # Haiku 4.5: $1/MTok in, $5/MTok out → 100K in + 20K out = $0.20 → 2 NOK.
    assert second == Decimal("2.0000")
    assert meter.total_nok == Decimal("6.0000")
    assert meter.calls == 2


def test_empty_meter_reads_zero_calls_and_zero_total() -> None:
    meter = CostMeter(usd_to_nok=FX)
    assert meter.calls == 0
    assert meter.total_nok == Decimal(0)
