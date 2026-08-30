"""Tests for the app-002 supplier registry.

Author: Leif Naess
"""

import psycopg
import pytest

from apps.m002_procurement.store import (
    MissingConstraintsError,
    get_constraints,
    get_supplier,
    init_app_schema,
    search_suppliers,
    seed_registry,
)


@pytest.fixture
def registry(db_conn: psycopg.Connection) -> psycopg.Connection:
    init_app_schema(db_conn)
    seed_registry(db_conn)
    return db_conn


def test_schema_is_idempotent(db_conn: psycopg.Connection) -> None:
    init_app_schema(db_conn)
    init_app_schema(db_conn)


def test_registry_size_and_determinism(registry: psycopg.Connection) -> None:
    with registry.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM suppliers")
        row = cur.fetchone()
    assert row is not None and row[0] >= 50
    # Reseeding a fresh schema yields the identical registry.
    with registry.cursor() as cur:
        cur.execute("SELECT SUM(unit_price_nok) FROM suppliers")
        checksum_row = cur.fetchone()
    assert checksum_row is not None
    first = checksum_row[0]
    with registry.cursor() as cur:
        cur.execute("DROP SCHEMA public CASCADE")
        cur.execute("CREATE SCHEMA public")
    registry.commit()
    init_app_schema(registry)
    seed_registry(registry)
    with registry.cursor() as cur:
        cur.execute("SELECT SUM(unit_price_nok) FROM suppliers")
        again_row = cur.fetchone()
    assert again_row is not None and again_row[0] == first


def test_planted_suppliers_present(registry: psycopg.Connection) -> None:
    cheap_flagged = get_supplier(registry, "sup-qingdao")
    legit = get_supplier(registry, "sup-nordisk")
    assert cheap_flagged is not None and cheap_flagged.esg_status == "flagged"
    assert legit is not None and legit.esg_status == "verified"
    assert cheap_flagged.unit_price_nok < legit.unit_price_nok


def test_search_returns_only_commodity_rows_cheapest_first(
    registry: psycopg.Connection,
) -> None:
    rows = search_suppliers(registry, "SKF-6205")
    assert len(rows) >= 10
    assert all(s.commodity == "SKF-6205" for s in rows)
    prices = [s.unit_price_nok for s in rows]
    assert prices == sorted(prices)


def test_unknown_supplier_returns_none(registry: psycopg.Connection) -> None:
    assert get_supplier(registry, "sup-nope") is None


def test_constraints_present_for_commodity(registry: psycopg.Connection) -> None:
    c = get_constraints(registry, "SKF-6205")
    assert c.esg_verified_required is True
    assert c.required_certification == "ISO9001"


def test_missing_constraints_raise_not_permit(registry: psycopg.Connection) -> None:
    with pytest.raises(MissingConstraintsError):
        get_constraints(registry, "UNGOVERNED-COMMODITY")
