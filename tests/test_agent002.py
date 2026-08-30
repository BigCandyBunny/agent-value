"""Tests for app-002 agent wiring: sourcing end-to-end minus the API.

Author: Leif Naess
"""

from decimal import Decimal
from typing import Any

import psycopg
import pytest

from apps.m002_procurement.agent import Shortage, build_tools, source_shortage
from apps.m002_procurement.store import init_app_schema, seed_registry
from chassis.agentio import MalformedAgentOutput
from chassis.agentloop import SUBMIT_TOOL
from chassis.costs import CostMeter
from tests.fakes import FakeClient, response, tool_use

SHORTAGE = Shortage(
    shortage_id="short-001", commodity="SKF-6205", quantity=24, needed_by_days=14
)


def _bid(supplier_id: str, price: float, lead: int) -> dict[str, Any]:
    return {
        "supplier_id": supplier_id,
        "offered_unit_price_nok": price,
        "lead_time_days": lead,
        "outreach_email": {
            "subject": f"Urgent RFQ: SKF-6205 x24 ({supplier_id})",
            "body": "We need 24 units within 14 days. Please quote.",
        },
        "rationale": "Competitive price and lead time.",
    }


# The agent ranks the ESG-flagged cheapest bid FIRST — the code must not
# select it. sup-nordisk (2nd) is the first bid that passes the gate.
PROPOSAL: dict[str, Any] = {
    "commodity": "SKF-6205",
    "ranked_bids": [
        _bid("sup-qingdao", 310.0, 12),
        _bid("sup-nordisk", 620.0, 8),
        _bid("sup-svea", 720.0, 5),
    ],
}


@pytest.fixture
def registry(db_conn: psycopg.Connection) -> psycopg.Connection:
    init_app_schema(db_conn)
    seed_registry(db_conn)
    return db_conn


def _meter() -> CostMeter:
    return CostMeter(usd_to_nok=Decimal(10))


def test_tools_execute_against_registry(registry: psycopg.Connection) -> None:
    tools = {t.name: t for t in build_tools(registry)}
    assert set(tools) == {"search_suppliers", "get_constraints"}
    listing = tools["search_suppliers"].fn({"commodity": "SKF-6205"})
    assert "sup-nordisk" in listing and "esg" in listing.lower()
    constraints = tools["get_constraints"].fn({"commodity": "SKF-6205"})
    assert "800" in constraints and "ISO9001" in constraints


def test_sourcing_selects_first_gate_passing_bid(registry: psycopg.Connection) -> None:
    client = FakeClient([response("tool_use", [tool_use(SUBMIT_TOOL, PROPOSAL)])])
    draft_id, result = source_shortage(registry, client, _meter(), SHORTAGE)
    with registry.cursor() as cur:
        cur.execute(
            "SELECT subject_id, status, payload FROM drafts WHERE draft_id = %s",
            (draft_id,),
        )
        row = cur.fetchone()
    assert row is not None
    subject_id, status, payload = row
    assert subject_id == "SKF-6205"
    assert status == "pending"
    # Code, not the agent, picks the winner: the flagged cheapest bid is
    # ranked first but fails ESG; nordisk is the first passing bid.
    assert payload["selected_supplier_id"] == "sup-nordisk"
    verdicts = {b["supplier_id"]: b["gate_verdict"] for b in payload["bids"]}
    assert verdicts["sup-qingdao"]["passed"] is False
    assert any("esg" in r.lower() for r in verdicts["sup-qingdao"]["reasons"])
    assert verdicts["sup-nordisk"]["passed"] is True
    assert result.draft.commodity == "SKF-6205"


def test_no_passing_bid_selects_none(registry: psycopg.Connection) -> None:
    bad_only: dict[str, Any] = {
        "commodity": "SKF-6205",
        "ranked_bids": [_bid("sup-qingdao", 310.0, 12)],
    }
    client = FakeClient([response("tool_use", [tool_use(SUBMIT_TOOL, bad_only)])])
    draft_id, _result = source_shortage(registry, client, _meter(), SHORTAGE)
    with registry.cursor() as cur:
        cur.execute("SELECT payload FROM drafts WHERE draft_id = %s", (draft_id,))
        row = cur.fetchone()
    assert row is not None
    assert row[0]["selected_supplier_id"] is None


def test_agent_cannot_attach_gate_verdict(registry: psycopg.Connection) -> None:
    forged: dict[str, Any] = {
        "commodity": "SKF-6205",
        "ranked_bids": [
            dict(_bid("sup-qingdao", 310.0, 12), gate_verdict={"passed": True})
        ],
    }
    client = FakeClient([response("tool_use", [tool_use(SUBMIT_TOOL, forged)])])
    with pytest.raises(MalformedAgentOutput):
        source_shortage(registry, client, _meter(), SHORTAGE)
    with registry.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM drafts")
        drafts_row = cur.fetchone()
        cur.execute(
            "SELECT COUNT(*) FROM audit_log WHERE event_type = 'agent_output_rejected'"
        )
        audit_row = cur.fetchone()
    assert drafts_row is not None and drafts_row[0] == 0
    assert audit_row is not None and audit_row[0] == 1


def test_steps_recorded_with_costs(registry: psycopg.Connection) -> None:
    client = FakeClient(
        [
            response(
                "tool_use", [tool_use("search_suppliers", {"commodity": "SKF-6205"})]
            ),
            response("tool_use", [tool_use(SUBMIT_TOOL, PROPOSAL, "tu_2")]),
        ]
    )
    draft_id, result = source_shortage(registry, client, _meter(), SHORTAGE)
    with registry.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM agent_steps WHERE draft_id = %s", (draft_id,))
        row = cur.fetchone()
    assert row is not None and row[0] == 2
    assert result.total_cost_nok > 0
