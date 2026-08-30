"""Tests for the app-004 supplier portfolio store.

Author: Leif Naess
"""

from datetime import date

import psycopg
import pytest

from apps.m004_transparency.store import (
    get_supplier,
    init_app_schema,
    list_documents,
    list_relations,
    list_suppliers,
    resolve_source,
    seed_portfolio,
)

SOCIAL_CERTS = {"SA8000", "amfori BSCI", "Sedex SMETA"}


@pytest.fixture
def portfolio(db_conn: psycopg.Connection) -> psycopg.Connection:
    init_app_schema(db_conn)
    seed_portfolio(db_conn)
    return db_conn


def test_schema_is_idempotent(db_conn: psycopg.Connection) -> None:
    init_app_schema(db_conn)
    init_app_schema(db_conn)


def test_portfolio_size_and_determinism(portfolio: psycopg.Connection) -> None:
    assert len(list_suppliers(portfolio)) == 80
    with portfolio.cursor() as cur:
        cur.execute("SELECT SUM(spend_nok) FROM portfolio_suppliers")
        checksum_row = cur.fetchone()
    assert checksum_row is not None
    first = checksum_row[0]
    with portfolio.cursor() as cur:
        cur.execute("DROP SCHEMA public CASCADE")
        cur.execute("CREATE SCHEMA public")
    portfolio.commit()
    init_app_schema(portfolio)
    seed_portfolio(portfolio)
    with portfolio.cursor() as cur:
        cur.execute("SELECT SUM(spend_nok) FROM portfolio_suppliers")
        again_row = cur.fetchone()
    assert again_row is not None and again_row[0] == first


def test_planted_red_flag_rows_present(portfolio: psycopg.Connection) -> None:
    textil = get_supplier(portfolio, "port-textil")
    assert textil is not None
    assert textil.country == "BD"
    assert textil.certifications == []
    assert textil.last_audit is None
    kobolt = get_supplier(portfolio, "port-kobolt")
    assert kobolt is not None and kobolt.tier == 2 and kobolt.country == "CD"
    assert any(
        r.parent_id == "port-elektro" and r.child_id == "port-kobolt"
        for r in list_relations(portfolio)
    )
    assert any(
        d.doc_id == "doc-media-agri" and d.kind == "media_report"
        for d in list_documents(portfolio)
    )
    weld = get_supplier(portfolio, "port-weld")
    assert weld is not None
    assert weld.last_audit is not None and weld.last_audit < date(2024, 7, 1)


def test_clean_control_supplier(portfolio: psycopg.Connection) -> None:
    jylland = get_supplier(portfolio, "port-jylland")
    assert jylland is not None
    assert SOCIAL_CERTS & set(jylland.certifications)
    assert jylland.last_audit is not None and jylland.last_audit >= date(2026, 1, 1)


def test_unknown_supplier_returns_none(portfolio: psycopg.Connection) -> None:
    assert get_supplier(portfolio, "port-nope") is None


def test_resolve_supplier_ref(portfolio: psycopg.Connection) -> None:
    resolved = resolve_source(portfolio, "supplier:port-textil")
    assert resolved is not None
    assert "Dhaka Garment Works" in resolved and "BD" in resolved


def test_resolve_relation_ref(portfolio: psycopg.Connection) -> None:
    resolved = resolve_source(portfolio, "relation:rel-elektro-kobolt")
    assert resolved is not None
    assert "Elektrokomponent" in resolved and "Katanga" in resolved


def test_resolve_doc_ref(portfolio: psycopg.Connection) -> None:
    resolved = resolve_source(portfolio, "doc:doc-media-agri")
    assert resolved is not None
    assert "media_report" in resolved and "Cerrado" in resolved


def test_resolve_portfolio_summary_ref(portfolio: psycopg.Connection) -> None:
    # Live regression: aggregate claims ("80 suppliers across 13 countries")
    # had no citable ref, so the model cited real-but-irrelevant supplier
    # rows. Portfolio-level facts now have their own resolvable source.
    resolved = resolve_source(portfolio, "portfolio:summary")
    assert resolved is not None
    assert "80 suppliers" in resolved and "tier-2" in resolved


def test_unresolvable_and_malformed_refs_are_none(
    portfolio: psycopg.Connection,
) -> None:
    assert resolve_source(portfolio, "supplier:port-ghost") is None
    assert resolve_source(portfolio, "doc:") is None
    assert resolve_source(portfolio, "not a ref") is None
    assert resolve_source(portfolio, "invoice:123") is None
    assert resolve_source(portfolio, "portfolio:everything") is None
