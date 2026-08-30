"""Tests for app-004 agent wiring: statement drafting end-to-end minus the API.

Author: Leif Naess
"""

import json
from decimal import Decimal

import psycopg
import pytest

from apps.m004_transparency.agent import build_tools, draft_statement
from apps.m004_transparency.claims import UnresolvableSourceError
from apps.m004_transparency.risk import detect_signals
from apps.m004_transparency.store import init_app_schema, seed_portfolio
from chassis.agentio import MalformedAgentOutput
from chassis.agentloop import SUBMIT_TOOL
from chassis.costs import CostMeter
from tests.fakes import FakeClient, response, tool_use
from tests.statements004 import valid_statement, with_bad_ref


@pytest.fixture
def portfolio(db_conn: psycopg.Connection) -> psycopg.Connection:
    init_app_schema(db_conn)
    seed_portfolio(db_conn)
    return db_conn


def _meter() -> CostMeter:
    return CostMeter(usd_to_nok=Decimal(10))


def test_tools_execute_against_portfolio(portfolio: psycopg.Connection) -> None:
    tools = {t.name: t for t in build_tools(portfolio)}
    assert set(tools) == {
        "get_portfolio_summary",
        "get_risk_signals",
        "get_supplier_details",
    }
    summary = tools["get_portfolio_summary"].fn({})
    assert "80" in summary
    assert "portfolio:summary" in summary
    signals = tools["get_risk_signals"].fn({})
    assert "port-textil" in signals and "supplier:port-textil" in signals
    details = tools["get_supplier_details"].fn({"supplier_id": "port-agri"})
    assert "doc:doc-media-agri" in details
    missing = tools["get_supplier_details"].fn({"supplier_id": "port-ghost"})
    assert "no supplier" in missing.lower()


def test_statement_drafted_one_draft_per_section(
    portfolio: psycopg.Connection,
) -> None:
    statement = valid_statement(detect_signals(portfolio))
    client = FakeClient(
        [
            response("tool_use", [tool_use("get_risk_signals", {})]),
            response("tool_use", [tool_use(SUBMIT_TOOL, statement, "tu_2")]),
        ]
    )
    draft_ids, result = draft_statement(portfolio, client, _meter())
    assert len(draft_ids) == 3
    with portfolio.cursor() as cur:
        cur.execute("SELECT subject_id, status, payload FROM drafts")
        rows = cur.fetchall()
    assert {r[0] for r in rows} == {
        "stmt-organisation",
        "stmt-risk_findings",
        "stmt-measures",
    }
    assert all(r[1] == "pending" for r in rows)
    for _, _, payload in rows:
        for claim in payload["claims"]:
            assert claim["sources"]
            assert all(s["resolved"] for s in claim["sources"])
    with portfolio.cursor() as cur:
        cur.execute(
            "SELECT COUNT(*) FROM agent_steps WHERE draft_id = %s", (draft_ids[0],)
        )
        steps_row = cur.fetchone()
    assert steps_row is not None and steps_row[0] == 2
    assert result.total_cost_nok > 0


def test_bad_ref_gets_one_retry_with_feedback(
    portfolio: psycopg.Connection,
) -> None:
    statement = valid_statement(detect_signals(portfolio))
    client = FakeClient(
        [
            response("tool_use", [tool_use(SUBMIT_TOOL, with_bad_ref(statement))]),
            response("tool_use", [tool_use(SUBMIT_TOOL, statement, "tu_2")]),
        ]
    )
    draft_ids, _result = draft_statement(portfolio, client, _meter())
    assert len(client.requests) == 2
    retry_prompt = client.requests[1]["messages"][0]["content"]
    assert "supplier:port-ghost" in retry_prompt
    assert len(draft_ids) == 3


def test_double_encoded_submission_is_unwrapped_first_try(
    portfolio: psycopg.Connection,
) -> None:
    # Live regression (twice: build day and rehearsal day): the model submits
    # the whole statement as a JSON-encoded STRING under "sections". The
    # chassis boundary now unwraps it deterministically — no retry burned.
    statement = valid_statement(detect_signals(portfolio))
    wrapped = {"sections": json.dumps(statement)}
    client = FakeClient([response("tool_use", [tool_use(SUBMIT_TOOL, wrapped)])])
    draft_ids, _result = draft_statement(portfolio, client, _meter())
    assert len(draft_ids) == 3
    assert len(client.requests) == 1


def test_unrepairable_submission_gets_one_retry(
    portfolio: psycopg.Connection,
) -> None:
    statement = valid_statement(detect_signals(portfolio))
    prose = {"sections": "I describe the statement in prose instead."}
    client = FakeClient(
        [
            response("tool_use", [tool_use(SUBMIT_TOOL, prose)]),
            response("tool_use", [tool_use(SUBMIT_TOOL, statement, "tu_2")]),
        ]
    )
    draft_ids, _result = draft_statement(portfolio, client, _meter())
    assert len(draft_ids) == 3
    assert len(client.requests) == 2
    assert "did not match" in client.requests[1]["messages"][0]["content"]


def test_unrepairable_twice_rejected_and_audited(
    portfolio: psycopg.Connection,
) -> None:
    prose = {"sections": "I describe the statement in prose instead."}
    client = FakeClient(
        [
            response("tool_use", [tool_use(SUBMIT_TOOL, prose)]),
            response("tool_use", [tool_use(SUBMIT_TOOL, prose, "tu_2")]),
        ]
    )
    with pytest.raises(MalformedAgentOutput):
        draft_statement(portfolio, client, _meter())
    with portfolio.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM drafts")
        drafts_row = cur.fetchone()
        cur.execute(
            "SELECT COUNT(*) FROM audit_log WHERE event_type = 'agent_output_rejected'"
        )
        audit_row = cur.fetchone()
    assert drafts_row is not None and drafts_row[0] == 0
    assert audit_row is not None and audit_row[0] == 1


def test_bad_ref_twice_rejected_and_audited(portfolio: psycopg.Connection) -> None:
    statement = valid_statement(detect_signals(portfolio))
    client = FakeClient(
        [
            response("tool_use", [tool_use(SUBMIT_TOOL, with_bad_ref(statement))]),
            response(
                "tool_use", [tool_use(SUBMIT_TOOL, with_bad_ref(statement), "tu_2")]
            ),
        ]
    )
    with pytest.raises(UnresolvableSourceError):
        draft_statement(portfolio, client, _meter())
    with portfolio.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM drafts")
        drafts_row = cur.fetchone()
        cur.execute(
            "SELECT COUNT(*) FROM audit_log WHERE event_type = 'agent_output_rejected'"
        )
        audit_row = cur.fetchone()
    assert drafts_row is not None and drafts_row[0] == 0
    assert audit_row is not None and audit_row[0] == 1
