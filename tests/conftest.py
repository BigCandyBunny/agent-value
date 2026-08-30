"""Shared fixtures: a real Postgres connection with a fresh schema per test.

An unreachable database FAILS the suite rather than skipping — a green run
must mean the DB layer was actually exercised.

Author: Leif Naess
"""

import os
from collections.abc import Iterator

import psycopg
import pytest

from chassis.db import init_schema

# Deliberately a SEPARATE database from the demos' agent_value — the suite
# drops the schema per test, and sharing once cost three demo incidents in
# one day (assets left without telemetry by test fixtures).
DSN = os.environ.get(
    "AGENT_VALUE_TEST_DSN", "postgresql://agent:agent@localhost:5436/agent_value_test"
)


@pytest.fixture
def db_conn() -> Iterator[psycopg.Connection]:
    """Yield a connection to a freshly reset schema.

    The demo database is disposable by design — the seeder rebuilds it
    deterministically, so tests may drop the schema wholesale.

    Author: Leif Naess
    """
    try:
        conn = psycopg.connect(DSN)
    except psycopg.OperationalError as exc:
        pytest.fail(
            f"Postgres test DB unreachable at {DSN}: {exc} — "
            "start it with `docker compose up -d`"
        )
    try:
        with conn.cursor() as cur:
            cur.execute("DROP SCHEMA public CASCADE")
            cur.execute("CREATE SCHEMA public")
        conn.commit()
        init_schema(conn)
        yield conn
    finally:
        conn.rollback()
        conn.close()
