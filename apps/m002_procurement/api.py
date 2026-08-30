"""App-002 HTTP API: shortage board, sourcing, gated HITL decisions.

The decision endpoint re-checks the gate at approval time — constraints may
have changed since the draft was created, and an approval must never outrun
the imperative shell.

Author: Leif Naess
"""

import logging
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

import psycopg
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from apps.m002_procurement.agent import Shortage, source_shortage
from apps.m002_procurement.gate import GateViolationError, assert_acceptable
from chassis.agentio import MalformedAgentOutput
from chassis.agentloop import AgentLoopError, LLMClient
from chassis.audit import (
    AlreadyDecidedError,
    DecisionAction,
    DraftNotFoundError,
    record_decision,
)
from chassis.costs import CostMeter
from chassis.webapi import Conn, common_router

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ApiSettings:
    """Everything the API needs from the outside world."""

    conn_factory: Callable[[], psycopg.Connection]
    client_factory: Callable[[], LLMClient]
    usd_to_nok: Decimal
    model: str


class DecisionRequest(BaseModel):
    """Human decision on a sourcing draft."""

    action: DecisionAction
    actor: str = Field(min_length=1)


def _load_shortage(conn: psycopg.Connection, shortage_id: str) -> Shortage:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT shortage_id, commodity, quantity, needed_by_days, status "
            "FROM shortages WHERE shortage_id = %s",
            (shortage_id,),
        )
        row = cur.fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail=f"no shortage {shortage_id}")
    if row[4] == "resolved":
        raise HTTPException(
            status_code=409, detail=f"shortage {shortage_id} is already resolved"
        )
    return Shortage(
        shortage_id=row[0],
        commodity=row[1],
        quantity=int(row[2]),
        needed_by_days=int(row[3]),
    )


def _set_shortage_status(
    conn: psycopg.Connection, shortage_id: str, status: str
) -> None:
    with conn.cursor() as cur:
        cur.execute(
            "UPDATE shortages SET status = %s WHERE shortage_id = %s",
            (status, shortage_id),
        )
    conn.commit()


def create_app(settings: ApiSettings) -> FastAPI:
    """Build the FastAPI app with injected dependencies.

    Author: Leif Naess
    """
    app = FastAPI(title="Procurement Negotiator")
    app.state.settings = settings

    @app.get("/api/shortages")
    def list_shortages(conn: Conn) -> list[dict[str, Any]]:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT shortage_id, commodity, quantity, needed_by_days, status "
                "FROM shortages ORDER BY shortage_id"
            )
            rows = cur.fetchall()
        return [
            {
                "shortage_id": r[0],
                "commodity": r[1],
                "quantity": r[2],
                "needed_by_days": r[3],
                "status": r[4],
            }
            for r in rows
        ]

    @app.post("/api/shortages/{shortage_id}/source", status_code=201)
    def source(shortage_id: str, conn: Conn) -> dict[str, Any]:
        shortage = _load_shortage(conn, shortage_id)
        meter = CostMeter(usd_to_nok=settings.usd_to_nok)
        try:
            draft_id, result = source_shortage(
                conn, settings.client_factory(), meter, shortage, model=settings.model
            )
        except MalformedAgentOutput as exc:
            logger.exception("sourcing rejected for %s", shortage_id)
            raise HTTPException(
                status_code=502,
                detail="agent output failed validation; recorded in audit log",
            ) from exc
        except AgentLoopError as exc:
            logger.exception("agent loop failed for %s", shortage_id)
            raise HTTPException(status_code=502, detail=str(exc)) from exc
        _set_shortage_status(conn, shortage_id, "sourcing")
        with conn.cursor() as cur:
            cur.execute(
                "SELECT payload -> 'selected_supplier_id' FROM drafts "
                "WHERE draft_id = %s",
                (draft_id,),
            )
            selected_row = cur.fetchone()
        return {
            "draft_id": str(draft_id),
            "calls": len(result.steps),
            "total_cost_nok": str(result.total_cost_nok),
            "selected_supplier_id": selected_row[0] if selected_row else None,
        }

    @app.post("/api/drafts/{draft_id}/decision")
    def decide(
        draft_id: uuid.UUID, body: DecisionRequest, conn: Conn
    ) -> dict[str, str]:
        with conn.cursor() as cur:
            cur.execute("SELECT payload FROM drafts WHERE draft_id = %s", (draft_id,))
            row = cur.fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail=f"no draft {draft_id}")
        payload = row[0]
        if body.action == "approved":
            selected = payload.get("selected_supplier_id")
            if selected is None:
                raise HTTPException(
                    status_code=409,
                    detail="no gate-passing bid in this draft — nothing to approve",
                )
            bid = next(b for b in payload["bids"] if b["supplier_id"] == selected)
            try:
                # Re-check at decision time: constraints may have changed
                # since the draft was created.
                assert_acceptable(
                    conn,
                    payload["commodity"],
                    selected,
                    Decimal(str(bid["offered_unit_price_nok"])),
                    int(bid["lead_time_days"]),
                )
            except GateViolationError as exc:
                raise HTTPException(status_code=409, detail=str(exc)) from exc
        try:
            record_decision(conn, draft_id, body.action, body.actor)
        except DraftNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except AlreadyDecidedError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        shortage_id = payload.get("shortage_id")
        if shortage_id is not None:
            new_status = "resolved" if body.action == "approved" else "open"
            _set_shortage_status(conn, str(shortage_id), new_status)
        return {"draft_id": str(draft_id), "status": body.action}

    app.include_router(common_router)
    return app
