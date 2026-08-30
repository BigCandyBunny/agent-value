"""Shared HTTP surface: draft listing/detail and the session cost meter.

Apps mount `common_router` and add their own domain endpoints. The app's
`app.state.settings` must expose a `conn_factory`.

Author: Leif Naess
"""

import uuid
from collections.abc import Iterator
from typing import Annotated, Any

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Request


def get_conn(request: Request) -> Iterator[psycopg.Connection]:
    """Per-request connection from the app's settings.

    Author: Leif Naess
    """
    conn = request.app.state.settings.conn_factory()
    try:
        yield conn
    finally:
        conn.close()


Conn = Annotated[psycopg.Connection, Depends(get_conn)]

common_router = APIRouter()


@common_router.get("/api/drafts")
def list_drafts(conn: Conn, status: str | None = None) -> list[dict[str, Any]]:
    """Drafts, newest first, optionally filtered by status.

    Author: Leif Naess
    """
    with conn.cursor() as cur:
        cur.execute(
            "SELECT draft_id, subject_id, status, created_at FROM drafts "
            "WHERE (%s::text IS NULL OR status = %s) ORDER BY created_at DESC",
            (status, status),
        )
        rows = cur.fetchall()
    return [
        {
            "draft_id": str(d),
            "subject_id": s_id,
            "status": s,
            "created_at": c.isoformat(),
        }
        for d, s_id, s, c in rows
    ]


@common_router.get("/api/drafts/{draft_id}")
def get_draft(draft_id: uuid.UUID, conn: Conn) -> dict[str, Any]:
    """One draft with payload, provenance, and its summed model cost.

    Author: Leif Naess
    """
    with conn.cursor() as cur:
        cur.execute(
            "SELECT subject_id, payload, provenance, status, created_at "
            "FROM drafts WHERE draft_id = %s",
            (draft_id,),
        )
        row = cur.fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail=f"no draft {draft_id}")
    subject_id, payload, provenance, status, created_at = row
    with conn.cursor() as cur:
        cur.execute(
            "SELECT COALESCE(SUM(cost_nok), 0) FROM agent_steps WHERE draft_id = %s",
            (draft_id,),
        )
        cost_row = cur.fetchone()
    return {
        "draft_id": str(draft_id),
        "subject_id": subject_id,
        "payload": payload,
        "provenance": provenance,
        "status": status,
        "created_at": created_at.isoformat(),
        "cost_nok": str(cost_row[0]) if cost_row is not None else "0",
    }


@common_router.get("/api/costs")
def costs(conn: Conn) -> dict[str, Any]:
    """Session totals from the agent-step log.

    Author: Leif Naess
    """
    with conn.cursor() as cur:
        cur.execute("SELECT COUNT(*), COALESCE(SUM(cost_nok), 0) FROM agent_steps")
        row = cur.fetchone()
    if row is None:
        raise RuntimeError("aggregate query produced no row")
    return {"calls": int(row[0]), "total_nok": str(row[1])}
