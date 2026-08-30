"""Tests for the app-005 HTTP API: real DB, real API, scripted model client.

Author: Leif Naess
"""

from decimal import Decimal
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient

from apps.m005_knowledge.api import ApiSettings, create_app
from apps.m005_knowledge.store import init_app_schema, seed_corpus
from chassis.agentloop import SUBMIT_TOOL
from tests.conftest import DSN
from tests.fakes import FakeClient, response, tool_use
from tests.test_agent005 import ANSWER, PROPOSAL, VALVE_SPAN

INGEST_SCRIPT = [
    response(
        "tool_use", [tool_use("get_transcript_spans", {"transcript_id": "tr-001"})]
    ),
    response("tool_use", [tool_use(SUBMIT_TOOL, PROPOSAL, "tu_2")]),
]

QA_SCRIPT = [
    response(
        "tool_use", [tool_use("search_spans", {"query": "P-100 discharge valve cold"})]
    ),
    response("tool_use", [tool_use(SUBMIT_TOOL, ANSWER, "tu_2")]),
]

GAP_SCRIPT = [
    response("tool_use", [tool_use("search_spans", {"query": "flow meter"})]),
    response(
        "tool_use",
        [
            tool_use(
                "report_gap",
                {"question": "How do I calibrate the flow meter?", "asset_id": "P-100"},
                "tu_2",
            )
        ],
    ),
]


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
    with db_conn.cursor() as cur:
        cur.executemany(
            "INSERT INTO assets (asset_id, baseline_vib_rms, baseline_temp_c, "
            "fault, fault_severity) VALUES (%s, %s, %s, %s, %s)",
            [
                ("P-100", 1.0, 55.0, "none", 0.0),
                ("P-101", 1.0, 55.0, "bearing_wear", 3.0),
                ("P-102", 1.0, 58.0, "seal_wear", 15.0),
            ],
        )
    db_conn.commit()
    init_app_schema(db_conn)
    seed_corpus(db_conn)
    return db_conn


@pytest.fixture
def api(seeded: psycopg.Connection) -> TestClient:
    return _client(INGEST_SCRIPT)


def test_transcripts_listed(api: TestClient) -> None:
    resp = api.get("/api/knowledge/transcripts")
    assert resp.status_code == 200
    rows = resp.json()
    assert [t["transcript_id"] for t in rows] == ["tr-001", "tr-002", "tr-003"]
    assert rows[0]["operator"] == "Odd Gundersen"


def test_ingest_unknown_transcript_404(api: TestClient) -> None:
    assert api.post("/api/knowledge/transcripts/tr-999/ingest").status_code == 404


def test_ingest_creates_pending_draft(api: TestClient) -> None:
    resp = api.post("/api/knowledge/transcripts/tr-001/ingest")
    assert resp.status_code == 201
    body = resp.json()
    assert Decimal(body["total_cost_nok"]) > 0
    detail = api.get(f"/api/drafts/{body['draft_id']}").json()
    assert detail["subject_id"] == "tr-001"
    assert detail["status"] == "pending"
    assert api.get("/api/knowledge/entries").json() == []


def test_approval_materializes_entries_once(api: TestClient) -> None:
    draft_id = api.post("/api/knowledge/transcripts/tr-001/ingest").json()["draft_id"]
    resp = api.post(
        f"/api/drafts/{draft_id}/decision",
        json={"action": "approved", "actor": "plant-manager"},
    )
    assert resp.status_code == 200
    entries = api.get("/api/knowledge/entries", params={"asset_id": "P-100"}).json()
    assert len(entries) == 2
    assert all(e["asset_id"] == "P-100" for e in entries)
    again = api.post(
        f"/api/drafts/{draft_id}/decision",
        json={"action": "rejected", "actor": "plant-manager"},
    )
    assert again.status_code == 409
    assert len(api.get("/api/knowledge/entries").json()) == 2


def test_rejection_materializes_nothing(api: TestClient) -> None:
    draft_id = api.post("/api/knowledge/transcripts/tr-001/ingest").json()["draft_id"]
    resp = api.post(
        f"/api/drafts/{draft_id}/decision",
        json={"action": "rejected", "actor": "plant-manager"},
    )
    assert resp.status_code == 200
    assert api.get("/api/knowledge/entries").json() == []


def test_qa_answered_with_resolved_sources(seeded: psycopg.Connection) -> None:
    client = _client(QA_SCRIPT)
    resp = client.post(
        "/api/qa", json={"question": "The valve on P-100 will not open in the cold"}
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["kind"] == "answered"
    assert body["span_refs"] == [VALVE_SPAN]
    assert body["sources"][0]["ref"] == VALVE_SPAN
    assert "nylon mallet" in body["sources"][0]["resolved"]
    assert Decimal(body["total_cost_nok"]) > 0
    history = client.get("/api/qa").json()
    assert len(history) == 1 and history[0]["kind"] == "answered"


def test_qa_gap_lands_on_agenda(seeded: psycopg.Connection) -> None:
    client = _client(GAP_SCRIPT)
    resp = client.post(
        "/api/qa", json={"question": "How do I calibrate the flow meter?"}
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["kind"] == "gap"
    assert body["answer"] is None
    gaps = client.get("/api/gaps").json()
    assert len(gaps) == 1
    assert gaps[0]["question"] == "How do I calibrate the flow meter?"
    assert gaps[0]["asset_id"] == "P-100"
    assert gaps[0]["status"] == "open"


def test_qa_rejected_502_leaks_nothing(seeded: psycopg.Connection) -> None:
    unseen: dict[str, Any] = {"answer": "Grease it.", "span_refs": ["span:tr-002-s02"]}
    client = _client(
        [
            response("tool_use", [tool_use(SUBMIT_TOOL, unseen)]),
            response("tool_use", [tool_use(SUBMIT_TOOL, unseen, "tu_2")]),
        ]
    )
    resp = client.post("/api/qa", json={"question": "Anything about greasing?"})
    assert resp.status_code == 502
    assert "Grease it" not in resp.text
    assert client.get("/api/qa").json() == []


def test_resolve_ref_endpoint(api: TestClient) -> None:
    resp = api.get("/api/resolve", params={"ref": VALVE_SPAN})
    assert resp.status_code == 200
    assert "nylon mallet" in resp.json()["resolved"]
    assert api.get("/api/resolve", params={"ref": "span:tr-999-s01"}).status_code == 404


def test_costs_endpoint_mounted(api: TestClient) -> None:
    assert api.get("/api/costs").status_code == 200
