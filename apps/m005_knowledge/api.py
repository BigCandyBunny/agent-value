"""App-005 HTTP API: transcripts, ingestion, cited Q&A, gap agenda.

Approval is the materialization point: knowledge entries exist in the
browser only after the plant manager approves the transcript's draft —
in the same transaction path as the decision, so a 409 means nothing
was added twice.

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

from apps.m005_knowledge import store
from apps.m005_knowledge.agent import answer_question, ingest_transcript
from apps.m005_knowledge.validate import ProposalValidationError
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


class QuestionRequest(BaseModel):
    """A junior technician's free-text question."""

    question: str = Field(min_length=3, max_length=1000)


class DecisionRequest(BaseModel):
    """Human decision on an ingestion draft."""

    action: DecisionAction
    actor: str = Field(min_length=1)


def create_app(settings: ApiSettings) -> FastAPI:
    """Build the FastAPI app with injected dependencies.

    Author: Leif Naess
    """
    app = FastAPI(title="Knowledge Capture")
    app.state.settings = settings

    @app.get("/api/knowledge/transcripts")
    def transcripts(conn: Conn) -> list[dict[str, Any]]:
        return [
            {
                "transcript_id": t.transcript_id,
                "operator": t.operator,
                "title": t.title,
                "interview_date": t.interview_date.isoformat(),
                "spans": len(store.get_transcript_spans(conn, t.transcript_id)),
            }
            for t in store.list_transcripts(conn)
        ]

    @app.post("/api/knowledge/transcripts/{transcript_id}/ingest", status_code=201)
    def ingest(transcript_id: str, conn: Conn) -> dict[str, Any]:
        if not store.get_transcript_spans(conn, transcript_id):
            raise HTTPException(
                status_code=404, detail=f"no transcript {transcript_id}"
            )
        meter = CostMeter(usd_to_nok=settings.usd_to_nok)
        try:
            draft_id, result = ingest_transcript(
                conn,
                settings.client_factory(),
                meter,
                transcript_id,
                model=settings.model,
            )
        except (MalformedAgentOutput, ProposalValidationError) as exc:
            logger.exception("ingestion rejected for %s", transcript_id)
            raise HTTPException(
                status_code=502,
                detail="agent output failed validation; recorded in audit log",
            ) from exc
        except AgentLoopError as exc:
            logger.exception("agent loop failed for %s", transcript_id)
            raise HTTPException(status_code=502, detail=str(exc)) from exc
        return {
            "draft_id": str(draft_id),
            "calls": len(result.steps),
            "total_cost_nok": str(meter.total_nok),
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
        try:
            record_decision(conn, draft_id, body.action, body.actor)
        except DraftNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except AlreadyDecidedError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        if body.action == "approved":
            store.insert_entries(
                conn,
                [
                    {
                        "asset_id": entry["asset_id"],
                        "title": entry["title"],
                        "summary": entry["summary"],
                        "span_ids": [
                            ref.removeprefix("span:") for ref in entry["span_refs"]
                        ],
                    }
                    for entry in payload["entries"]
                ],
            )
        return {"draft_id": str(draft_id), "status": body.action}

    @app.get("/api/knowledge/entries")
    def entries(conn: Conn, asset_id: str | None = None) -> list[dict[str, Any]]:
        return [
            {
                "entry_id": e.entry_id,
                "asset_id": e.asset_id,
                "title": e.title,
                "summary": e.summary,
                "span_refs": [f"span:{sid}" for sid in e.span_ids],
            }
            for e in store.list_entries(conn, asset_id=asset_id)
        ]

    @app.post("/api/qa")
    def qa(body: QuestionRequest, conn: Conn) -> dict[str, Any]:
        meter = CostMeter(usd_to_nok=settings.usd_to_nok)
        try:
            outcome = answer_question(
                conn,
                settings.client_factory(),
                meter,
                body.question,
                model=settings.model,
            )
        except (MalformedAgentOutput, ProposalValidationError) as exc:
            logger.exception("qa rejected")
            raise HTTPException(
                status_code=502,
                detail="agent output failed validation; recorded in audit log",
            ) from exc
        except AgentLoopError as exc:
            logger.exception("agent loop failed")
            raise HTTPException(status_code=502, detail=str(exc)) from exc
        return {
            "kind": outcome.kind,
            "answer": outcome.answer,
            "span_refs": outcome.span_refs,
            "sources": [
                {"ref": ref, "resolved": store.resolve_source(conn, ref)}
                for ref in outcome.span_refs
            ],
            "gap_id": outcome.gap_id,
            "calls": meter.calls,
            "total_cost_nok": str(meter.total_nok),
        }

    @app.get("/api/qa")
    def qa_history(conn: Conn) -> list[dict[str, Any]]:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, question, kind, answer, span_refs, created_at "
                "FROM qa_exchanges ORDER BY id DESC"
            )
            rows = cur.fetchall()
        return [
            {
                "id": r[0],
                "question": r[1],
                "kind": r[2],
                "answer": r[3],
                "span_refs": list(r[4]),
                "created_at": r[5].isoformat(),
            }
            for r in rows
        ]

    @app.get("/api/gaps")
    def gaps(conn: Conn) -> list[dict[str, Any]]:
        return [
            {
                "gap_id": g.gap_id,
                "question": g.question,
                "asset_id": g.asset_id,
                "status": g.status,
                "created_at": g.created_at.isoformat(),
            }
            for g in store.list_gaps(conn)
        ]

    @app.get("/api/resolve")
    def resolve(ref: str, conn: Conn) -> dict[str, str]:
        resolved = store.resolve_source(conn, ref)
        if resolved is None:
            raise HTTPException(status_code=404, detail=f"unresolvable ref {ref!r}")
        return {"ref": ref, "resolved": resolved}

    app.include_router(common_router)
    return app
