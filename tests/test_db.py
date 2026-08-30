"""Tests for schema creation.

Author: Leif Naess
"""

import psycopg

from chassis.db import init_schema

EXPECTED_TABLES = {
    "assets",
    "telemetry",
    "drafts",
    "decisions",
    "audit_log",
    "agent_steps",
}


def _tables(conn: psycopg.Connection) -> set[str]:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema = 'public'"
        )
        return {row[0] for row in cur.fetchall()}


def test_init_schema_creates_all_tables(db_conn: psycopg.Connection) -> None:
    assert EXPECTED_TABLES <= _tables(db_conn)


def test_init_schema_is_idempotent(db_conn: psycopg.Connection) -> None:
    init_schema(db_conn)
    assert EXPECTED_TABLES <= _tables(db_conn)
