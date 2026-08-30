"""Demo entry point for app-005: seed on first start, serve the API.

Reuses app-001's fleet seeding — the transcripts talk about the same
P-100/P-101/P-102 the maintenance demo monitors.

Author: Leif Naess
"""

import os
from decimal import Decimal

import psycopg
from fastapi import FastAPI
from psycopg import sql

from apps.m001_maintenance.main import DEFAULT_DSN, _client_factory
from apps.m001_maintenance.main import ensure_seeded as ensure_fleet_seeded
from apps.m005_knowledge.agent import DEFAULT_MODEL
from apps.m005_knowledge.api import ApiSettings, create_app
from apps.m005_knowledge.store import init_app_schema, seed_corpus


def ensure_seeded(conn: psycopg.Connection) -> None:
    """Seed the 001 fleet, then the transcript corpus, exactly once.

    `seed_corpus` writes both corpus tables in one commit, so gating on the
    transcripts table alone cannot leave partial state.

    Author: Leif Naess
    """
    ensure_fleet_seeded(conn)
    init_app_schema(conn)
    with conn.cursor() as cur:
        cur.execute(
            sql.SQL("SELECT COUNT(*) FROM {}").format(sql.Identifier("transcripts"))
        )
        row = cur.fetchone()
    if row is None:
        raise RuntimeError("COUNT query produced no row")
    if int(row[0]) == 0:
        seed_corpus(conn)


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
