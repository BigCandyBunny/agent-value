"""Demo entry point: seed on first start, serve the API with real settings.

Author: Leif Naess
"""

import os
from decimal import Decimal

import anthropic
import psycopg
from fastapi import FastAPI
from psycopg import sql

from apps.m001_maintenance.agent import DEFAULT_MODEL
from apps.m001_maintenance.api import ApiSettings, create_app
from apps.m001_maintenance.store import init_app_schema, seed_manual_corpus, seed_parts
from apps.m001_maintenance.telemetry import AssetSpec, Fault
from chassis.db import init_schema
from chassis.seeder import seed_assets

DEFAULT_DSN = "postgresql://agent:agent@localhost:5436/agent_value"

DEMO_FLEET = [
    AssetSpec(asset_id="P-100", baseline_vib_rms=1.0, baseline_temp_c=55.0),
    AssetSpec(
        asset_id="P-101",
        baseline_vib_rms=1.0,
        baseline_temp_c=55.0,
        fault=Fault.BEARING_WEAR,
        fault_severity=3.0,
    ),
    AssetSpec(
        asset_id="P-102",
        baseline_vib_rms=1.0,
        baseline_temp_c=58.0,
        fault=Fault.SEAL_WEAR,
        fault_severity=15.0,
    ),
]


def ensure_seeded(conn: psycopg.Connection) -> None:
    """Create all schemas and seed the demo fleet exactly once.

    Args:
        conn: Open connection; committed on success.

    Author: Leif Naess
    """
    init_schema(conn)
    init_app_schema(conn)
    # Gate each table on its own emptiness — a partial state (e.g. a test run
    # leaving manuals populated with assets empty) must be repaired, not
    # tripped over.
    if _table_empty(conn, "assets"):
        seed_assets(conn, DEMO_FLEET, duration_hours=72, dt_minutes=10, seed=2026)
    if _table_empty(conn, "manuals"):
        seed_manual_corpus(conn)
    if _table_empty(conn, "parts_stock"):
        seed_parts(conn)


def _table_empty(conn: psycopg.Connection, table: str) -> bool:
    """True when the table holds no rows.

    Args:
        conn: Open connection.
        table: Table name from the fixed schema (never user input).

    Author: Leif Naess
    """
    if table not in {"assets", "manuals", "parts_stock"}:
        raise ValueError(f"unexpected table {table!r}")
    with conn.cursor() as cur:
        cur.execute(sql.SQL("SELECT COUNT(*) FROM {}").format(sql.Identifier(table)))
        row = cur.fetchone()
    if row is None:
        raise RuntimeError("COUNT query produced no row")
    return int(row[0]) == 0


def create_demo_app() -> FastAPI:
    """Build the demo app from environment configuration.

    Env:
        AGENT_VALUE_DSN: Postgres DSN (default: local docker on 5436).
        AGENT_VALUE_USD_NOK: required FX rate — no default, a stale baked-in
            rate would display wrong prices with confidence.
        AGENT_VALUE_MODEL: Claude model ID (default: claude-sonnet-5).

    Returns:
        The FastAPI app, seeded and ready.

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


def _client_factory() -> anthropic.Anthropic:
    """Anthropic client; identity-linked keys need a workspace header."""
    workspace = os.environ.get("ANTHROPIC_WORKSPACE_ID")
    if workspace:
        return anthropic.Anthropic(
            default_headers={"anthropic-workspace-id": workspace}
        )
    return anthropic.Anthropic()
