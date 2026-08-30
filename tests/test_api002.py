"""Tests for the app-002 HTTP API: real DB, real API, scripted model client.

Author: Leif Naess
"""

from decimal import Decimal

import psycopg
import pytest
from fastapi.testclient import TestClient

from apps.m002_procurement.api import ApiSettings, create_app
from apps.m002_procurement.store import init_app_schema, seed_registry, seed_shortages
from chassis.agentloop import SUBMIT_TOOL
from tests.conftest import DSN
from tests.fakes import FakeClient, response, tool_use
from tests.test_agent002 import PROPOSAL

HAPPY_SCRIPT = [response("tool_use", [tool_use(SUBMIT_TOOL, PROPOSAL)])]


def _client(script: list) -> TestClient:
    fake = FakeClient(list(script))
    settings = ApiSettings(
        conn_factory=lambda: psycopg.connect(DSN),
        client_factory=lambda: fake,
        usd_to_nok=Decimal(10),
        model="claude-sonnet-5",
    )
    return TestClient(create_app(settings))


@pytest.fixture
def api(db_conn: psycopg.Connection) -> TestClient:
    init_app_schema(db_conn)
    seed_registry(db_conn)
    seed_shortages(db_conn)
    return _client(HAPPY_SCRIPT)


def test_shortage_board_lists_all(api: TestClient) -> None:
    resp = api.get("/api/shortages")
    assert resp.status_code == 200
    by_id = {s["shortage_id"]: s for s in resp.json()}
    assert set(by_id) == {"short-001", "short-002", "short-003"}
    assert by_id["short-001"]["status"] == "open"
    assert by_id["short-003"]["status"] == "resolved"


def test_source_creates_draft_and_marks_sourcing(api: TestClient) -> None:
    resp = api.post("/api/shortages/short-001/source")
    assert resp.status_code == 201
    body = resp.json()
    assert body["selected_supplier_id"] == "sup-nordisk"
    assert Decimal(body["total_cost_nok"]) > 0
    board = {s["shortage_id"]: s for s in api.get("/api/shortages").json()}
    assert board["short-001"]["status"] == "sourcing"
    detail = api.get(f"/api/drafts/{body['draft_id']}").json()
    assert detail["subject_id"] == "SKF-6205"
    verdicts = {b["supplier_id"]: b["gate_verdict"] for b in detail["payload"]["bids"]}
    assert verdicts["sup-qingdao"]["passed"] is False
    assert detail["payload"]["bids"][0]["outreach_email"]["subject"]


def test_source_unknown_shortage_404(api: TestClient) -> None:
    assert api.post("/api/shortages/short-999/source").status_code == 404


def test_source_resolved_shortage_409(api: TestClient) -> None:
    assert api.post("/api/shortages/short-003/source").status_code == 409


def test_approval_resolves_shortage(api: TestClient) -> None:
    draft_id = api.post("/api/shortages/short-001/source").json()["draft_id"]
    resp = api.post(
        f"/api/drafts/{draft_id}/decision",
        json={"action": "approved", "actor": "leif"},
    )
    assert resp.status_code == 200
    board = {s["shortage_id"]: s for s in api.get("/api/shortages").json()}
    assert board["short-001"]["status"] == "resolved"
    second = api.post(
        f"/api/drafts/{draft_id}/decision",
        json={"action": "rejected", "actor": "leif"},
    )
    assert second.status_code == 409


def test_rejection_reopens_shortage(api: TestClient) -> None:
    draft_id = api.post("/api/shortages/short-001/source").json()["draft_id"]
    resp = api.post(
        f"/api/drafts/{draft_id}/decision",
        json={"action": "rejected", "actor": "leif"},
    )
    assert resp.status_code == 200
    board = {s["shortage_id"]: s for s in api.get("/api/shortages").json()}
    assert board["short-001"]["status"] == "open"


def test_approval_without_passing_bid_409(db_conn: psycopg.Connection) -> None:
    init_app_schema(db_conn)
    seed_registry(db_conn)
    seed_shortages(db_conn)
    bad_only = {
        "commodity": "SKF-6205",
        "ranked_bids": [dict(PROPOSAL["ranked_bids"][0])],  # flagged supplier only
    }
    client = _client([response("tool_use", [tool_use(SUBMIT_TOOL, bad_only)])])
    draft_id = client.post("/api/shortages/short-001/source").json()["draft_id"]
    resp = client.post(
        f"/api/drafts/{draft_id}/decision",
        json={"action": "approved", "actor": "leif"},
    )
    assert resp.status_code == 409
    assert "no gate-passing bid" in resp.json()["detail"]
    detail = client.get(f"/api/drafts/{draft_id}").json()
    assert detail["status"] == "pending"


def test_approval_recheck_blocks_when_constraints_tightened(
    db_conn: psycopg.Connection,
) -> None:
    init_app_schema(db_conn)
    seed_registry(db_conn)
    seed_shortages(db_conn)
    client = _client(HAPPY_SCRIPT)
    draft_id = client.post("/api/shortages/short-001/source").json()["draft_id"]
    # Constraints change between draft creation and approval.
    with db_conn.cursor() as cur:
        cur.execute(
            "UPDATE procurement_constraints SET max_unit_price_nok = 500 "
            "WHERE commodity = 'SKF-6205'"
        )
    db_conn.commit()
    resp = client.post(
        f"/api/drafts/{draft_id}/decision",
        json={"action": "approved", "actor": "leif"},
    )
    assert resp.status_code == 409
    assert "gate" in resp.json()["detail"].lower()
    detail = client.get(f"/api/drafts/{draft_id}").json()
    assert detail["status"] == "pending"


def test_costs_endpoint_mounted(api: TestClient) -> None:
    assert api.get("/api/costs").status_code == 200
