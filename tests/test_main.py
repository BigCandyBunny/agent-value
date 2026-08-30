"""Tests for the demo entry point's seeding.

Author: Leif Naess
"""

import psycopg

from apps.m001_maintenance.main import ensure_seeded
from apps.m001_maintenance.store import init_app_schema, seed_manual_corpus


def _counts(conn: psycopg.Connection) -> tuple[int, int, int]:
    with conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM assets")
        assets = cur.fetchone()
        cur.execute("SELECT COUNT(*) FROM manuals")
        manuals = cur.fetchone()
        cur.execute("SELECT COUNT(*) FROM parts_stock")
        parts = cur.fetchone()
    assert assets is not None and manuals is not None and parts is not None
    return int(assets[0]), int(manuals[0]), int(parts[0])


def test_ensure_seeded_populates_demo_fleet(db_conn: psycopg.Connection) -> None:
    ensure_seeded(db_conn)
    assets, manuals, parts = _counts(db_conn)
    assert assets == 3
    assert manuals >= 5
    assert parts >= 3


def test_ensure_seeded_is_idempotent(db_conn: psycopg.Connection) -> None:
    ensure_seeded(db_conn)
    first = _counts(db_conn)
    ensure_seeded(db_conn)
    assert _counts(db_conn) == first


def test_ensure_seeded_repairs_partial_state(db_conn: psycopg.Connection) -> None:
    # Regression: a test run can leave manuals populated with assets empty;
    # gating all seeding on the assets count alone then re-seeds manuals into
    # a unique-key violation on the next demo start.
    init_app_schema(db_conn)
    seed_manual_corpus(db_conn)
    ensure_seeded(db_conn)
    assets, manuals, parts = _counts(db_conn)
    assert assets == 3
    assert manuals >= 5
    assert parts >= 3
