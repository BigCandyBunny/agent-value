"""App-004 HTTP API: portfolio, risk map, statement drafting and sign-off.

The risk endpoint serves the rule engine's output directly — the agent never
supplies a ranking. The statement endpoint returns the newest draft per
section; sign-off is per section through the chassis decision path, so an
approved organisation section coexists with a pending findings section.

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

from apps.m004_transparency.agent import draft_statement
from apps.m004_transparency.claims import StatementValidationError
from apps.m004_transparency.risk import rank_suppliers
from apps.m004_transparency.schemas import SECTION_ORDER
from apps.m004_transparency.store import list_suppliers, resolve_source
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
    """Human sign-off on one statement section."""

    action: DecisionAction
    actor: str = Field(min_length=1)


def create_app(settings: ApiSettings) -> FastAPI:
    """Build the FastAPI app with injected dependencies.

    Author: Leif Naess
    """
    app = FastAPI(title="Transparency Auditor")
    app.state.settings = settings

    @app.get("/api/portfolio")
    def portfolio(conn: Conn) -> list[dict[str, Any]]:
        return [
            {
                "supplier_id": s.supplier_id,
                "name": s.name,
                "country": s.country,
                "sector": s.sector,
                "tier": s.tier,
                "certifications": s.certifications,
                "spend_nok": str(s.spend_nok),
                "last_audit": s.last_audit.isoformat() if s.last_audit else None,
            }
            for s in list_suppliers(conn)
        ]

    @app.get("/api/risk")
    def risk(conn: Conn) -> list[dict[str, Any]]:
        return [
            {
                "supplier_id": r.supplier_id,
                "name": r.name,
                "score": r.score,
                "signals": [
                    {
                        "code": s.code,
                        "reason": s.reason,
                        "weight": s.weight,
                        "source_refs": list(s.source_refs),
                    }
                    for s in r.signals
                ],
            }
            for r in rank_suppliers(conn)
        ]

    @app.post("/api/statement/draft", status_code=201)
    def draft(conn: Conn) -> dict[str, Any]:
        meter = CostMeter(usd_to_nok=settings.usd_to_nok)
        try:
            draft_ids, result = draft_statement(
                conn, settings.client_factory(), meter, model=settings.model
            )
        except (MalformedAgentOutput, StatementValidationError) as exc:
            logger.exception("statement draft rejected")
            raise HTTPException(
                status_code=502,
                detail="agent output failed validation; recorded in audit log",
            ) from exc
        except AgentLoopError as exc:
            logger.exception("agent loop failed")
            raise HTTPException(status_code=502, detail=str(exc)) from exc
        return {
            "draft_ids": [str(d) for d in draft_ids],
            "calls": len(result.steps),
            "total_cost_nok": str(meter.total_nok),
        }

    @app.get("/api/statement")
    def statement(conn: Conn) -> dict[str, Any]:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT DISTINCT ON (subject_id) draft_id, subject_id, status, "
                "payload, created_at FROM drafts WHERE subject_id LIKE 'stmt-%' "
                "ORDER BY subject_id, created_at DESC"
            )
            rows = cur.fetchall()
        by_section = {row[1].removeprefix("stmt-"): row for row in rows}
        sections: list[dict[str, Any]] = []
        for key in SECTION_ORDER:
            row = by_section.get(key)
            if row is None:
                continue
            sections.append(
                {
                    "draft_id": str(row[0]),
                    "section": key,
                    "status": row[2],
                    "title": row[3]["title"],
                    "claims": row[3]["claims"],
                    "created_at": row[4].isoformat(),
                }
            )
        return {"sections": sections}

    @app.post("/api/drafts/{draft_id}/decision")
    def decide(
        draft_id: uuid.UUID, body: DecisionRequest, conn: Conn
    ) -> dict[str, str]:
        try:
            record_decision(conn, draft_id, body.action, body.actor)
        except DraftNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except AlreadyDecidedError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        return {"draft_id": str(draft_id), "status": body.action}

    @app.get("/api/resolve")
    def resolve(ref: str, conn: Conn) -> dict[str, str]:
        resolved = resolve_source(conn, ref)
        if resolved is None:
            raise HTTPException(status_code=404, detail=f"unresolvable ref {ref!r}")
        return {"ref": ref, "resolved": resolved}

    app.include_router(common_router)
    return app
