"""Demo entry point for app-002: seed on first start, serve the API.

Author: Leif Naess
"""

import os
from decimal import Decimal

import psycopg
from fastapi import FastAPI
from psycopg import sql

from apps.m001_maintenance.main import DEFAULT_DSN, _client_factory
from apps.m002_procurement.agent import DEFAULT_MODEL
from apps.m002_procurement.api import ApiSettings, create_app
from apps.m002_procurement.store import init_app_schema, seed_registry, seed_shortages
from chassis.db import init_schema


def ensure_seeded(conn: psycopg.Connection) -> None:
    """Create all schemas and seed registry + shortages exactly once.

    Gates each table on its own emptiness — partial state is repaired, not
    tripped over (same lesson as app-001's seeder).

    Author: Leif Naess
    """
    init_schema(conn)
    init_app_schema(conn)
    if _table_empty(conn, "suppliers"):
        seed_registry(conn)
    if _table_empty(conn, "shortages"):
        seed_shortages(conn)


def _table_empty(conn: psycopg.Connection, table: str) -> bool:
    """True when the table holds no rows.

    Author: Leif Naess
    """
    if table not in {"suppliers", "shortages"}:
        raise ValueError(f"unexpected table {table!r}")
    with conn.cursor() as cur:
        cur.execute(sql.SQL("SELECT COUNT(*) FROM {}").format(sql.Identifier(table)))
        row = cur.fetchone()
    if row is None:
        raise RuntimeError("COUNT query produced no row")
    return int(row[0]) == 0


def create_demo_app() -> FastAPI:
    """Build the demo app from environment configuration (see app-001).

    Raises:
        RuntimeError: If AGENT_VALUE_USD_NOK is unset.

    Author: Leif Naess
    """
    dsn = os.environ.get("AGENT_VALUE_DSN", DEFAULT_DSN)
    fx = os.environ.get("AGENT_VALUE_USD_NOK")
    if fx is None:
        raise RuntimeError(
            "AGENT_VALUE_USD_NOK is not set — export today's USD→NOK rate, "
            "e.g. AGENT_VALUE_USD_NOK=10.4"
        )
    model = os.environ.get("AGENT_VALUE_MODEL", DEFAULT_MODEL)
    with psycopg.connect(dsn) as conn:
        ensure_seeded(conn)
    settings = ApiSettings(
        conn_factory=lambda: psycopg.connect(dsn),
        client_factory=_client_factory,
        usd_to_nok=Decimal(fx),
        model=model,
    )
    return create_app(settings)
