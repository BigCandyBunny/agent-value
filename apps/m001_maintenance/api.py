"""App-001 HTTP API: fleet view, telemetry, diagnose, HITL decisions, costs.

All dependencies are injected through `ApiSettings` so tests run the real
API against the real DB with a scripted fake model client.

Author: Leif Naess
"""

import logging
import uuid
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from decimal import Decimal
from typing import Annotated, Any

import numpy as np
import psycopg
from fastapi import Depends, FastAPI, HTTPException, Request
from pydantic import BaseModel, Field

from apps.m001_maintenance.agent import diagnose_breach
from apps.m001_maintenance.telemetry import TelemetrySeries
from apps.m001_maintenance.trigger import NoTelemetryError, detect_breach
from chassis.agentio import MalformedAgentOutput
from chassis.agentloop import AgentLoopError, LLMClient
from chassis.audit import (
    AlreadyDecidedError,
    DecisionAction,
    DraftNotFoundError,
    record_decision,
)
from chassis.costs import CostMeter

logger = logging.getLogger(__name__)

# Manual section 4.1 (synthetic): sustained > 2.5 mm/s RMS requires action.
DEFAULT_VIB_THRESHOLD = 2.5


@dataclass(frozen=True)
class ApiSettings:
    """Everything the API needs from the outside world."""

    conn_factory: Callable[[], psycopg.Connection]
    client_factory: Callable[[], LLMClient]
    usd_to_nok: Decimal
    model: str
    vib_threshold: float = DEFAULT_VIB_THRESHOLD


class DecisionRequest(BaseModel):
    """Human decision on a draft."""

    action: DecisionAction
    actor: str = Field(min_length=1)


def _get_conn(request: Request) -> Iterator[psycopg.Connection]:
    settings: ApiSettings = request.app.state.settings
    conn = settings.conn_factory()
    try:
        yield conn
    finally:
        conn.close()


Conn = Annotated[psycopg.Connection, Depends(_get_conn)]


def _load_series(conn: psycopg.Connection, asset_id: str) -> TelemetrySeries:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT hour, vib_rms, temp_c FROM telemetry "
            "WHERE asset_id = %s ORDER BY hour",
            (asset_id,),
        )
        rows = cur.fetchall()
    hours = np.array([r[0] for r in rows], dtype=np.float64)
    vib = np.array([r[1] for r in rows], dtype=np.float64)
    temp = np.array([r[2] for r in rows], dtype=np.float64)
    return TelemetrySeries(asset_id=asset_id, hours=hours, vib_rms=vib, temp_c=temp)


def _require_asset(conn: psycopg.Connection, asset_id: str) -> None:
    with conn.cursor() as cur:
        cur.execute("SELECT 1 FROM assets WHERE asset_id = %s", (asset_id,))
        if cur.fetchone() is None:
            raise HTTPException(status_code=404, detail=f"no asset {asset_id}")


def create_app(settings: ApiSettings) -> FastAPI:
    """Build the FastAPI app with injected dependencies.

    Args:
        settings: Injected connections, model client, and demo parameters.

    Returns:
        The configured application.

    Author: Leif Naess
    """
    app = FastAPI(title="Shadow Maintenance Planner")
    app.state.settings = settings

    @app.get("/api/assets")
    def list_assets(conn: Conn) -> list[dict[str, Any]]:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT a.asset_id, a.baseline_vib_rms, a.baseline_temp_c, "
                "a.fault, t.vib_rms, t.temp_c "
                "FROM assets a LEFT JOIN LATERAL ("
                "  SELECT vib_rms, temp_c FROM telemetry "
                "  WHERE asset_id = a.asset_id ORDER BY hour DESC LIMIT 1"
                ") t ON true ORDER BY a.asset_id",
            )
            rows = cur.fetchall()
        fleet: list[dict[str, Any]] = []
        for asset_id, base_vib, base_temp, fault, vib, temp in rows:
            if vib is None:
                # No telemetry must be visible, never read as healthy.
                status = "no-data"
            elif vib > settings.vib_threshold:
                status = "alert"
            else:
                status = "ok"
            fleet.append(
                {
                    "asset_id": asset_id,
                    "baseline_vib_rms": base_vib,
                    "baseline_temp_c": base_temp,
                    "fault": fault,
                    "latest_vib_rms": vib,
                    "latest_temp_c": temp,
                    "status": status,
                }
            )
        return fleet

    @app.get("/api/assets/{asset_id}/telemetry")
    def get_telemetry(asset_id: str, conn: Conn) -> dict[str, list[float]]:
        _require_asset(conn, asset_id)
        series = _load_series(conn, asset_id)
        return {
            "hours": series.hours.tolist(),
            "vib_rms": series.vib_rms.tolist(),
            "temp_c": series.temp_c.tolist(),
        }

    @app.post("/api/assets/{asset_id}/diagnose", status_code=201)
    def diagnose(asset_id: str, conn: Conn) -> dict[str, Any]:
        _require_asset(conn, asset_id)
        series = _load_series(conn, asset_id)
        try:
            breach = detect_breach(series, settings.vib_threshold)
        except NoTelemetryError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        if breach is None:
            raise HTTPException(
                status_code=409,
                detail=f"no sustained breach on {asset_id} at "
                f"{settings.vib_threshold} mm/s RMS",
            )
        meter = CostMeter(usd_to_nok=settings.usd_to_nok)
        try:
            draft_id, result = diagnose_breach(
                conn, settings.client_factory(), meter, breach, model=settings.model
            )
        except MalformedAgentOutput as exc:
            logger.exception("diagnosis rejected for %s", asset_id)
            raise HTTPException(
                status_code=502,
                detail="agent output failed validation; recorded in audit log",
            ) from exc
        except AgentLoopError as exc:
            logger.exception("agent loop failed for %s", asset_id)
            raise HTTPException(status_code=502, detail=str(exc)) from exc
        return {
            "draft_id": str(draft_id),
            "calls": len(result.steps),
            "total_cost_nok": str(result.total_cost_nok),
        }

    @app.get("/api/drafts")
    def list_drafts(conn: Conn, status: str | None = None) -> list[dict[str, Any]]:
        query = (
            "SELECT draft_id, subject_id, status, created_at FROM drafts "
            "WHERE (%s::text IS NULL OR status = %s) ORDER BY created_at DESC"
        )
        with conn.cursor() as cur:
            cur.execute(query, (status, status))
            rows = cur.fetchall()
        return [
            {
                "draft_id": str(d),
                "asset_id": a,
                "status": s,
                "created_at": c.isoformat(),
            }
            for d, a, s, c in rows
        ]

    @app.get("/api/drafts/{draft_id}")
    def get_draft(draft_id: uuid.UUID, conn: Conn) -> dict[str, Any]:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT subject_id, payload, provenance, status, created_at "
                "FROM drafts WHERE draft_id = %s",
                (draft_id,),
            )
            row = cur.fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail=f"no draft {draft_id}")
        asset_id, payload, provenance, status, created_at = row
        with conn.cursor() as cur:
            cur.execute(
                "SELECT COALESCE(SUM(cost_nok), 0) FROM agent_steps "
                "WHERE draft_id = %s",
                (draft_id,),
            )
            cost_row = cur.fetchone()
        return {
            "draft_id": str(draft_id),
            "asset_id": asset_id,
            "payload": payload,
            "provenance": provenance,
            "status": status,
            "created_at": created_at.isoformat(),
            "cost_nok": str(cost_row[0]) if cost_row is not None else "0",
        }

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

    @app.get("/api/costs")
    def costs(conn: Conn) -> dict[str, Any]:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*), COALESCE(SUM(cost_nok), 0) FROM agent_steps")
            row = cur.fetchone()
        if row is None:
            raise RuntimeError("aggregate query produced no row")
        return {"calls": int(row[0]), "total_nok": str(row[1])}

    return app
