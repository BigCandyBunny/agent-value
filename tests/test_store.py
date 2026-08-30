"""Tests for the app-001 manual corpus and parts store.

Author: Leif Naess
"""

import psycopg
import pytest

from apps.m001_maintenance.store import (
    get_stock,
    init_app_schema,
    search_manuals,
    seed_manual_corpus,
    seed_parts,
)


@pytest.fixture
def app_db(db_conn: psycopg.Connection) -> psycopg.Connection:
    init_app_schema(db_conn)
    seed_manual_corpus(db_conn)
    seed_parts(db_conn)
    return db_conn


def test_app_schema_is_idempotent(db_conn: psycopg.Connection) -> None:
    init_app_schema(db_conn)
    init_app_schema(db_conn)


def test_manual_corpus_seeded(app_db: psycopg.Connection) -> None:
    with app_db.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM manuals")
        row = cur.fetchone()
    assert row is not None and row[0] >= 5


def test_search_finds_bearing_section(app_db: psycopg.Connection) -> None:
    chunks = search_manuals(app_db, "bearing vibration inspection")
    assert chunks, "expected at least one match"
    assert any("bearing" in c.content.lower() for c in chunks)
    assert all(c.doc_id and c.section for c in chunks)


def test_search_respects_limit(app_db: psycopg.Connection) -> None:
    assert len(search_manuals(app_db, "pump", limit=2)) <= 2


def test_search_no_match_returns_empty(app_db: psycopg.Connection) -> None:
    assert search_manuals(app_db, "blockchain tokenomics") == []


def test_blank_query_raises(app_db: psycopg.Connection) -> None:
    with pytest.raises(ValueError):
        search_manuals(app_db, "   ")


def test_stock_lookup(app_db: psycopg.Connection) -> None:
    qty = get_stock(app_db, "SKF-6205")
    assert isinstance(qty, int) and qty > 0


def test_stock_unknown_part_returns_none(app_db: psycopg.Connection) -> None:
    assert get_stock(app_db, "NO-SUCH-PART") is None
