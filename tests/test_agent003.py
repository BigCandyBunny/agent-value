"""Tests for app-003 wiring: extraction, engine hand-off, guarded narration.

Author: Leif Naess
"""

from decimal import Decimal
from typing import Any

import psycopg
import pytest

from apps.m003_simulator.agent import run_simulation
from apps.m003_simulator.engine import ScenarioSpec, simulate
from apps.m003_simulator.narration import NarrationRejected
from apps.m003_simulator.store import init_app_schema, load_plants, seed_plants
from chassis.agentio import MalformedAgentOutput
from chassis.agentloop import SUBMIT_TOOL
from chassis.costs import CostMeter
from tests.fakes import FakeClient, response, text_block, tool_use

SCENARIO: dict[str, Any] = {
    "shock_variable": "energy_spot_price",
    "magnitude": 0.4,
    "horizon_quarters": 1,
    "plant_ids": None,
}

VALID_NARRATION = (
    "Expected quarterly margin falls under a 40% energy spot shock; "
    "see the dashboard for the distribution."
)


@pytest.fixture
def company(db_conn: psycopg.Connection) -> psycopg.Connection:
    init_app_schema(db_conn)
    seed_plants(db_conn)
    return db_conn


def _meter() -> CostMeter:
    return CostMeter(usd_to_nok=Decimal(10))


def _happy_client(narration: str = VALID_NARRATION) -> FakeClient:
    return FakeClient(
        [
            response("tool_use", [tool_use(SUBMIT_TOOL, SCENARIO)]),
            response("end_turn", [text_block(narration)]),
        ]
    )


def test_simulation_run_persists_and_matches_direct_engine(
    company: psycopg.Connection,
) -> None:
    outcome = run_simulation(
        company, _happy_client(), _meter(), "simulate a 40% energy price shock"
    )
    assert outcome.kind == "simulation"
    assert outcome.simulation_id is not None
    assert outcome.narration == VALID_NARRATION
    assert len(outcome.steps) == 2
    # The stored result must equal a direct engine run: LLM contributed
    # parameters only.
    direct = simulate(
        load_plants(company),
        ScenarioSpec("energy_spot_price", 0.4, 1, None),
        n_paths=5000,
        seed=2026,
    )
    assert outcome.result == direct
    with company.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM simulations")
        sim_row = cur.fetchone()
        cur.execute("SELECT COUNT(*) FROM agent_steps")
        steps_row = cur.fetchone()
    assert sim_row is not None and sim_row[0] == 1
    assert steps_row is not None and steps_row[0] == 2


def test_ambiguous_query_returns_clarification_and_runs_no_engine(
    company: psycopg.Connection,
) -> None:
    client = FakeClient(
        [
            response(
                "tool_use",
                [
                    tool_use(
                        "ask_clarification",
                        {"question": "Which plant, and how large an increase?"},
                    )
                ],
            )
        ]
    )
    outcome = run_simulation(company, client, _meter(), "what if energy gets pricey?")
    assert outcome.kind == "clarification"
    assert outcome.clarification_question is not None
    assert outcome.result is None
    assert len(outcome.steps) == 1
    with company.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM simulations")
        row = cur.fetchone()
        cur.execute("SELECT COUNT(*) FROM agent_steps")
        steps_row = cur.fetchone()
    assert row is not None and row[0] == 0
    assert steps_row is not None and steps_row[0] == 1


def test_wrapped_scenario_is_malformed(company: psycopg.Connection) -> None:
    # Regression from the first live run: the model wrapped the scenario in an
    # extra {"scenario": {...}} envelope; extra keys must reject, not pass.
    wrapped = {"scenario": SCENARIO}
    client = FakeClient([response("tool_use", [tool_use(SUBMIT_TOOL, wrapped)])])
    with pytest.raises(MalformedAgentOutput):
        run_simulation(company, client, _meter(), "shock it")
    with company.cursor() as cur:
        cur.execute(
            "SELECT COUNT(*) FROM audit_log WHERE event_type = 'agent_output_rejected'"
        )
        row = cur.fetchone()
    assert row is not None and row[0] == 1


def test_narration_retry_recovers_from_one_rejection(
    company: psycopg.Connection,
) -> None:
    # Live pattern: the first narration derives a figure; the retry, fed the
    # rejection, succeeds. Three metered calls, run stored.
    client = FakeClient(
        [
            response("tool_use", [tool_use(SUBMIT_TOOL, SCENARIO)]),
            response("end_turn", [text_block("Margins fall by 9.87 MNOK.")]),
            response("end_turn", [text_block(VALID_NARRATION)]),
        ]
    )
    outcome = run_simulation(company, client, _meter(), "simulate a 40% energy shock")
    assert outcome.kind == "simulation"
    assert outcome.narration == VALID_NARRATION
    assert len(outcome.steps) == 3


def test_narration_with_invented_figure_rejected_and_not_stored(
    company: psycopg.Connection,
) -> None:
    bad = "Margins fall by exactly 9.87 MNOK, trust me."
    client = FakeClient(
        [
            response("tool_use", [tool_use(SUBMIT_TOOL, SCENARIO)]),
            response("end_turn", [text_block(bad)]),
            response("end_turn", [text_block(bad)]),
        ]
    )
    with pytest.raises(NarrationRejected):
        run_simulation(company, client, _meter(), "simulate a 40% energy shock")
    with company.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM simulations")
        sims = cur.fetchone()
        cur.execute(
            "SELECT COUNT(*) FROM audit_log WHERE event_type = 'agent_output_rejected'"
        )
        audits = cur.fetchone()
        cur.execute("SELECT COUNT(*) FROM agent_steps")
        steps = cur.fetchone()
    assert sims is not None and sims[0] == 0
    assert audits is not None and audits[0] == 1
    # All three calls (extraction + narration + retry) cost money; all logged.
    assert steps is not None and steps[0] == 3


def test_empty_company_refuses_to_simulate(db_conn: psycopg.Connection) -> None:
    init_app_schema(db_conn)  # plants table exists but is empty
    with pytest.raises(RuntimeError):
        run_simulation(db_conn, _happy_client(), _meter(), "simulate anything")
