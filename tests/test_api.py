"""Tests for the app-001 HTTP API: real DB, real API, scripted model client.

Author: Leif Naess
"""

from decimal import Decimal

import psycopg
import pytest
from fastapi.testclient import TestClient

from apps.m001_maintenance.api import ApiSettings, create_app
from apps.m001_maintenance.store import init_app_schema, seed_manual_corpus, seed_parts
from apps.m001_maintenance.telemetry import AssetSpec, Fault
from chassis.agentloop import SUBMIT_TOOL
from chassis.seeder import seed_assets
from tests.conftest import DSN
from tests.fakes import FakeClient, response, tool_use
from tests.test_agentloop import VALID_DRAFT

SPECS = [
    AssetSpec(asset_id="P-100", baseline_vib_rms=1.0, baseline_temp_c=55.0),
    AssetSpec(
        asset_id="P-101",
        baseline_vib_rms=1.0,
        baseline_temp_c=55.0,
        fault=Fault.BEARING_WEAR,
        fault_severity=3.0,
    ),
]

HAPPY_SCRIPT = [
    response("tool_use", [tool_use("query_telemetry", {"asset_id": "P-101"})]),
    response("tool_use", [tool_use(SUBMIT_TOOL, VALID_DRAFT, "tu_2")]),
]


@pytest.fixture
def api(db_conn: psycopg.Connection) -> TestClient:
    init_app_schema(db_conn)
    seed_manual_corpus(db_conn)
    seed_parts(db_conn)
    seed_assets(db_conn, SPECS, duration_hours=72, dt_minutes=10, seed=2026)
    fake = FakeClient(list(HAPPY_SCRIPT))
    settings = ApiSettings(
        conn_factory=lambda: psycopg.connect(DSN),
        client_factory=lambda: fake,
        usd_to_nok=Decimal(10),
        model="claude-sonnet-5",
    )
    return TestClient(create_app(settings))


def test_fleet_view_lists_assets_with_alert_status(api: TestClient) -> None:
    resp = api.get("/api/assets")
    assert resp.status_code == 200
    by_id = {a["asset_id"]: a for a in resp.json()}
    assert set(by_id) == {"P-100", "P-101"}
    assert by_id["P-100"]["status"] == "ok"
    assert by_id["P-101"]["status"] == "alert"


def test_telemetry_endpoint_returns_full_series(api: TestClient) -> None:
    resp = api.get("/api/assets/P-101/telemetry")
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["hours"]) == len(body["vib_rms"]) == len(body["temp_c"]) == 432


def test_telemetry_unknown_asset_404(api: TestClient) -> None:
    assert api.get("/api/assets/NOPE/telemetry").status_code == 404


def test_diagnose_creates_pending_draft(api: TestClient) -> None:
    resp = api.post("/api/assets/P-101/diagnose")
    assert resp.status_code == 201
    body = resp.json()
    assert body["calls"] == 2
    assert Decimal(body["total_cost_nok"]) > 0
    detail = api.get(f"/api/drafts/{body['draft_id']}")
    assert detail.status_code == 200
    draft = detail.json()
    assert draft["status"] == "pending"
    assert draft["payload"]["asset_id"] == "P-101"
    assert draft["provenance"]["tool_events"][0]["name"] == "query_telemetry"
    assert Decimal(draft["cost_nok"]) == Decimal(body["total_cost_nok"])


def test_diagnose_healthy_asset_409(api: TestClient) -> None:
    resp = api.post("/api/assets/P-100/diagnose")
    assert resp.status_code == 409


def test_diagnose_unknown_asset_404(api: TestClient) -> None:
    assert api.post("/api/assets/NOPE/diagnose").status_code == 404


def test_decision_approves_draft(api: TestClient) -> None:
    draft_id = api.post("/api/assets/P-101/diagnose").json()["draft_id"]
    resp = api.post(
        f"/api/drafts/{draft_id}/decision",
        json={"action": "approved", "actor": "leif"},
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "approved"
    second = api.post(
        f"/api/drafts/{draft_id}/decision",
        json={"action": "rejected", "actor": "leif"},
    )
    assert second.status_code == 409


def test_decision_unknown_draft_404(api: TestClient) -> None:
    resp = api.post(
        "/api/drafts/00000000-0000-0000-0000-000000000000/decision",
        json={"action": "approved", "actor": "leif"},
    )
    assert resp.status_code == 404


def test_decision_invalid_action_422(api: TestClient) -> None:
    draft_id = api.post("/api/assets/P-101/diagnose").json()["draft_id"]
    resp = api.post(
        f"/api/drafts/{draft_id}/decision",
        json={"action": "auto-approved", "actor": "leif"},
    )
    assert resp.status_code == 422


def test_costs_endpoint_reflects_steps(api: TestClient) -> None:
    api.post("/api/assets/P-101/diagnose")
    resp = api.get("/api/costs")
    assert resp.status_code == 200
    body = resp.json()
    assert body["calls"] == 2
    assert Decimal(body["total_nok"]) > 0


def test_malformed_submission_is_502_and_never_rendered(
    db_conn: psycopg.Connection,
) -> None:
    init_app_schema(db_conn)
    seed_manual_corpus(db_conn)
    seed_parts(db_conn)
    seed_assets(db_conn, SPECS, duration_hours=72, dt_minutes=10, seed=2026)
    bad = dict(VALID_DRAFT, confidence=9.9, root_cause_hypothesis="SMOKING-GUN-TEXT")
    fake = FakeClient([response("tool_use", [tool_use(SUBMIT_TOOL, bad)])])
    settings = ApiSettings(
        conn_factory=lambda: psycopg.connect(DSN),
        client_factory=lambda: fake,
        usd_to_nok=Decimal(10),
        model="claude-sonnet-5",
    )
    client = TestClient(create_app(settings))
    resp = client.post("/api/assets/P-101/diagnose")
    assert resp.status_code == 502
    # The rejected payload must not leak into the response.
    assert "SMOKING-GUN-TEXT" not in resp.text
    with db_conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM drafts")
        drafts_row = cur.fetchone()
        cur.execute(
            "SELECT COUNT(*) FROM audit_log WHERE event_type = 'agent_output_rejected'"
        )
        audit_row = cur.fetchone()
    assert drafts_row is not None and drafts_row[0] == 0
    assert audit_row is not None and audit_row[0] == 1
