"""Tests for the app-004 HTTP API: real DB, real API, scripted model client.

Author: Leif Naess
"""

from decimal import Decimal
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient

from apps.m004_transparency.api import ApiSettings, create_app
from apps.m004_transparency.risk import detect_signals
from apps.m004_transparency.store import init_app_schema, seed_portfolio
from chassis.agentloop import SUBMIT_TOOL
from tests.conftest import DSN
from tests.fakes import FakeClient, response, tool_use
from tests.statements004 import valid_statement, with_bad_ref


def _client(script: list[Any]) -> TestClient:
    fake = FakeClient(list(script))
    settings = ApiSettings(
        conn_factory=lambda: psycopg.connect(DSN),
        client_factory=lambda: fake,
        usd_to_nok=Decimal(10),
        model="claude-sonnet-5",
    )
    return TestClient(create_app(settings))


@pytest.fixture
def seeded(db_conn: psycopg.Connection) -> psycopg.Connection:
    init_app_schema(db_conn)
    seed_portfolio(db_conn)
    return db_conn


@pytest.fixture
def api(seeded: psycopg.Connection) -> TestClient:
    statement = valid_statement(detect_signals(seeded))
    return _client(
        [
            response("tool_use", [tool_use("get_risk_signals", {})]),
            response("tool_use", [tool_use(SUBMIT_TOOL, statement, "tu_2")]),
        ]
    )


def test_portfolio_lists_all_suppliers(api: TestClient) -> None:
    resp = api.get("/api/portfolio")
    assert resp.status_code == 200
    rows = resp.json()
    assert len(rows) == 80
    by_id = {r["supplier_id"]: r for r in rows}
    assert by_id["port-kobolt"]["tier"] == 2
    assert by_id["port-textil"]["last_audit"] is None


def test_risk_endpoint_serves_engine_ranking(api: TestClient) -> None:
    resp = api.get("/api/risk")
    assert resp.status_code == 200
    ranking = resp.json()
    assert {r["supplier_id"] for r in ranking} == {
        "port-textil",
        "port-agri",
        "port-kobolt",
        "port-elektro",
        "port-weld",
    }
    scores = [r["score"] for r in ranking]
    assert scores == sorted(scores, reverse=True)
    for entry in ranking:
        for signal in entry["signals"]:
            assert signal["reason"]
            assert signal["source_refs"]


def test_statement_empty_before_draft(api: TestClient) -> None:
    resp = api.get("/api/statement")
    assert resp.status_code == 200
    assert resp.json() == {"sections": []}


def test_draft_statement_creates_signed_off_sections(api: TestClient) -> None:
    resp = api.post("/api/statement/draft")
    assert resp.status_code == 201
    body = resp.json()
    assert len(body["draft_ids"]) == 3
    assert Decimal(body["total_cost_nok"]) > 0
    statement = api.get("/api/statement").json()
    sections = statement["sections"]
    assert [s["section"] for s in sections] == [
        "organisation",
        "risk_findings",
        "measures",
    ]
    assert all(s["status"] == "pending" for s in sections)
    for section in sections:
        for claim in section["claims"]:
            assert claim["sources"]
            assert all(src["resolved"] for src in claim["sources"])


def test_section_sign_off_is_independent(api: TestClient) -> None:
    api.post("/api/statement/draft")
    sections = api.get("/api/statement").json()["sections"]
    first = sections[0]["draft_id"]
    resp = api.post(
        f"/api/drafts/{first}/decision",
        json={"action": "approved", "actor": "leif"},
    )
    assert resp.status_code == 200
    after = api.get("/api/statement").json()["sections"]
    assert [s["status"] for s in after] == ["approved", "pending", "pending"]
    second_decision = api.post(
        f"/api/drafts/{first}/decision",
        json={"action": "rejected", "actor": "leif"},
    )
    assert second_decision.status_code == 409


def test_decision_unknown_draft_404(api: TestClient) -> None:
    resp = api.post(
        "/api/drafts/00000000-0000-0000-0000-000000000000/decision",
        json={"action": "approved", "actor": "leif"},
    )
    assert resp.status_code == 404


def test_redraft_supersedes_previous_sections(api: TestClient) -> None:
    first = api.post("/api/statement/draft").json()["draft_ids"]
    second = api.post("/api/statement/draft").json()["draft_ids"]
    sections = api.get("/api/statement").json()["sections"]
    assert {s["draft_id"] for s in sections} == set(second)
    assert not {s["draft_id"] for s in sections} & set(first)


def test_rejected_statement_502_leaks_nothing(seeded: psycopg.Connection) -> None:
    statement = valid_statement(detect_signals(seeded))
    client = _client(
        [
            response("tool_use", [tool_use(SUBMIT_TOOL, with_bad_ref(statement))]),
            response(
                "tool_use", [tool_use(SUBMIT_TOOL, with_bad_ref(statement), "tu_2")]
            ),
        ]
    )
    resp = client.post("/api/statement/draft")
    assert resp.status_code == 502
    assert "port-ghost" not in resp.text
    assert client.get("/api/statement").json() == {"sections": []}
    with seeded.cursor() as cur:
        cur.execute(
            "SELECT COUNT(*) FROM audit_log WHERE event_type = 'agent_output_rejected'"
        )
        row = cur.fetchone()
    assert row is not None and row[0] == 1


def test_resolve_ref_endpoint(api: TestClient) -> None:
    resp = api.get("/api/resolve", params={"ref": "supplier:port-textil"})
    assert resp.status_code == 200
    assert "Dhaka Garment Works" in resp.json()["resolved"]
    assert (
        api.get("/api/resolve", params={"ref": "supplier:port-ghost"}).status_code
        == 404
    )
    assert api.get("/api/resolve", params={"ref": "gibberish"}).status_code == 404


def test_costs_endpoint_mounted(api: TestClient) -> None:
    assert api.get("/api/costs").status_code == 200
