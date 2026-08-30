"""Tests for the app-004 risk-signal engine: recall on the planted flags.

Author: Leif Naess
"""

import psycopg
import pytest

from apps.m004_transparency.risk import detect_signals, rank_suppliers
from apps.m004_transparency.store import (
    init_app_schema,
    resolve_source,
    seed_portfolio,
)

PLANTED_FLAGGED = {
    "port-textil",
    "port-agri",
    "port-kobolt",
    "port-elektro",
    "port-weld",
}


@pytest.fixture
def portfolio(db_conn: psycopg.Connection) -> psycopg.Connection:
    init_app_schema(db_conn)
    seed_portfolio(db_conn)
    return db_conn


def _codes_by_supplier(conn: psycopg.Connection) -> dict[str, set[str]]:
    out: dict[str, set[str]] = {}
    for sig in detect_signals(conn):
        out.setdefault(sig.supplier_id, set()).add(sig.code)
    return out


def test_recall_every_planted_flag_surfaces(portfolio: psycopg.Connection) -> None:
    codes = _codes_by_supplier(portfolio)
    assert {
        "high-risk-geography",
        "uncertified-high-risk-sector",
        "stale-or-missing-audit",
    } <= codes["port-textil"]
    assert {"high-risk-geography", "adverse-media"} <= codes["port-agri"]
    assert {"high-risk-geography", "uncertified-high-risk-sector"} <= codes[
        "port-kobolt"
    ]
    assert "tier2-exposure" in codes["port-elektro"]
    assert "stale-or-missing-audit" in codes["port-weld"]


def test_precision_only_planted_suppliers_flagged(
    portfolio: psycopg.Connection,
) -> None:
    codes = _codes_by_supplier(portfolio)
    assert set(codes) == PLANTED_FLAGGED
    assert "port-jylland" not in codes


def test_every_signal_carries_resolvable_evidence(
    portfolio: psycopg.Connection,
) -> None:
    signals = detect_signals(portfolio)
    assert signals
    for sig in signals:
        assert sig.reason
        assert sig.source_refs
        for ref in sig.source_refs:
            assert resolve_source(portfolio, ref) is not None, ref


def test_tier2_exposure_cites_relation_and_child(
    portfolio: psycopg.Connection,
) -> None:
    tier2 = [s for s in detect_signals(portfolio) if s.code == "tier2-exposure"]
    assert len(tier2) == 1
    sig = tier2[0]
    assert sig.supplier_id == "port-elektro"
    assert "relation:rel-elektro-kobolt" in sig.source_refs
    assert "supplier:port-kobolt" in sig.source_refs


def test_ranking_sorted_and_deterministic(portfolio: psycopg.Connection) -> None:
    first = rank_suppliers(portfolio)
    assert first == rank_suppliers(portfolio)
    scores = [r.score for r in first]
    assert scores == sorted(scores, reverse=True)
    assert all(r.score > 0 for r in first)
    assert {r.supplier_id for r in first} == PLANTED_FLAGGED
    assert first[0].supplier_id in {"port-textil", "port-agri"}
