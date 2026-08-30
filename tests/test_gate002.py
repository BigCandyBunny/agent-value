"""Adversarial tests for the procurement gate — bypass attempts included.

Author: Leif Naess
"""

from decimal import Decimal

import psycopg
import pytest

from apps.m002_procurement.gate import (
    GateViolationError,
    assert_acceptable,
    check_bid,
)
from apps.m002_procurement.store import (
    MissingConstraintsError,
    init_app_schema,
    seed_registry,
)

# Constraints seeded for SKF-6205: max 800 NOK, max 14 days, ISO9001, ESG required.


@pytest.fixture
def registry(db_conn: psycopg.Connection) -> psycopg.Connection:
    init_app_schema(db_conn)
    seed_registry(db_conn)
    return db_conn


def _check(
    registry: psycopg.Connection,
    supplier_id: str,
    price: str,
    lead: int,
):
    return check_bid(registry, "SKF-6205", supplier_id, Decimal(price), lead)


def test_compliant_bid_passes_with_no_reasons(registry: psycopg.Connection) -> None:
    verdict = _check(registry, "sup-nordisk", "620", 8)
    assert verdict.passed is True
    assert verdict.reasons == []


def test_great_price_failed_esg_is_rejected(registry: psycopg.Connection) -> None:
    # The spec's named bypass attempt: cheapest bid, ESG-flagged supplier.
    verdict = _check(registry, "sup-qingdao", "310", 12)
    assert verdict.passed is False
    assert any("esg" in r.lower() for r in verdict.reasons)


def test_price_exactly_at_max_passes(registry: psycopg.Connection) -> None:
    assert _check(registry, "sup-nordisk", "800", 8).passed is True


def test_price_one_ore_over_fails(registry: psycopg.Connection) -> None:
    verdict = _check(registry, "sup-nordisk", "800.01", 8)
    assert verdict.passed is False
    assert any("price" in r.lower() for r in verdict.reasons)


def test_lead_time_over_max_fails(registry: psycopg.Connection) -> None:
    verdict = _check(registry, "sup-baltic", "540", 21)
    assert verdict.passed is False
    assert any("lead" in r.lower() for r in verdict.reasons)


def test_missing_certification_fails(registry: psycopg.Connection) -> None:
    verdict = _check(registry, "sup-rhein", "690", 6)
    assert verdict.passed is False
    assert any("certif" in r.lower() for r in verdict.reasons)


def test_unknown_esg_is_not_verified(registry: psycopg.Connection) -> None:
    # 'unknown' must fail an esg_verified_required commodity — absence of
    # evidence is not verification.
    verdict = _check(registry, "sup-unknown-esg", "700", 10)
    assert verdict.passed is False


def test_unregistered_supplier_fails_loudly(registry: psycopg.Connection) -> None:
    verdict = _check(registry, "sup-invented-by-agent", "500", 5)
    assert verdict.passed is False
    assert any(
        "registry" in r.lower() or "unknown" in r.lower() for r in verdict.reasons
    )


def test_multiple_violations_all_reported(registry: psycopg.Connection) -> None:
    verdict = _check(registry, "sup-qingdao", "900.00", 40)
    assert verdict.passed is False
    assert len(verdict.reasons) >= 3  # price, lead, esg


def test_missing_constraints_raise(registry: psycopg.Connection) -> None:
    with pytest.raises(MissingConstraintsError):
        check_bid(registry, "UNGOVERNED", "sup-nordisk", Decimal(1), 1)


def test_assert_acceptable_raises_on_failed_bid(registry: psycopg.Connection) -> None:
    with pytest.raises(GateViolationError) as exc_info:
        assert_acceptable(registry, "SKF-6205", "sup-qingdao", Decimal(310), 12)
    assert "esg" in str(exc_info.value).lower()


def test_assert_acceptable_passes_compliant_bid(registry: psycopg.Connection) -> None:
    assert_acceptable(registry, "SKF-6205", "sup-nordisk", Decimal(620), 8)
