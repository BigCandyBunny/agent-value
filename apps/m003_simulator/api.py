"""App-003 HTTP API: company model, NL simulation, run history.

Author: Leif Naess
"""

import logging
from collections.abc import Callable
from dataclasses import asdict, dataclass
from decimal import Decimal
from typing import Any

import psycopg
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from apps.m003_simulator.agent import run_simulation
from apps.m003_simulator.narration import NarrationRejected
from chassis.agentio import MalformedAgentOutput
from chassis.agentloop import AgentLoopError, LLMClient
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


class SimulateRequest(BaseModel):
    """The executive's natural-language query."""

    query: str = Field(min_length=3, max_length=1000)


def create_app(settings: ApiSettings) -> FastAPI:
    """Build the FastAPI app with injected dependencies.

    Author: Leif Naess
    """
    app = FastAPI(title="Strategy Simulator")
    app.state.settings = settings

    @app.get("/api/plants")
    def plants(conn: Conn) -> list[dict[str, Any]]:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT plant_id, name, quarterly_volume_units, hedged_share "
                "FROM plants ORDER BY plant_id"
            )
            rows = cur.fetchall()
        return [
            {
                "plant_id": r[0],
                "name": r[1],
                "quarterly_volume_units": r[2],
                "hedged_share": r[3],
            }
            for r in rows
        ]

    @app.post("/api/simulate")
    def simulate_query(body: SimulateRequest, conn: Conn) -> dict[str, Any]:
        meter = CostMeter(usd_to_nok=settings.usd_to_nok)
        try:
            outcome = run_simulation(
                conn,
                settings.client_factory(),
                meter,
                body.query,
                model=settings.model,
            )
        except (MalformedAgentOutput, NarrationRejected) as exc:
            logger.exception("simulation rejected")
            raise HTTPException(
                status_code=502,
                detail="agent output failed validation; recorded in audit log",
            ) from exc
        except AgentLoopError as exc:
            logger.exception("agent loop failed")
            raise HTTPException(status_code=502, detail=str(exc)) from exc
        base: dict[str, Any] = {
            "kind": outcome.kind,
            "total_cost_nok": str(meter.total_nok),
            "calls": meter.calls,
        }
        if outcome.kind == "clarification":
            return {**base, "clarification_question": outcome.clarification_question}
        if outcome.result is None:
            raise RuntimeError("simulation outcome carries no result")
        return {
            **base,
            "simulation_id": outcome.simulation_id,
            "result": asdict(outcome.result),
            "narration": outcome.narration,
        }

    @app.get("/api/simulations")
    def history(conn: Conn) -> list[dict[str, Any]]:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT simulation_id, query, created_at FROM simulations "
                "ORDER BY simulation_id DESC"
            )
            rows = cur.fetchall()
        return [
            {"simulation_id": r[0], "query": r[1], "created_at": r[2].isoformat()}
            for r in rows
        ]

    @app.get("/api/simulations/{simulation_id}")
    def get_simulation(simulation_id: int, conn: Conn) -> dict[str, Any]:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT query, scenario, result, narration, created_at "
                "FROM simulations WHERE simulation_id = %s",
                (simulation_id,),
            )
            row = cur.fetchone()
        if row is None:
            raise HTTPException(
                status_code=404, detail=f"no simulation {simulation_id}"
            )
        return {
            "simulation_id": simulation_id,
            "query": row[0],
            "scenario": row[1],
            "result": row[2],
            "narration": row[3],
            "created_at": row[4].isoformat(),
        }

    app.include_router(common_router)
    return app
