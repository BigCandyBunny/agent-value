"""Tests for the app-003 HTTP API.

Author: Leif Naess
"""

from decimal import Decimal

import psycopg
import pytest
from fastapi.testclient import TestClient

from apps.m003_simulator.api import ApiSettings, create_app
from apps.m003_simulator.store import init_app_schema, seed_plants
from chassis.agentloop import SUBMIT_TOOL
from tests.conftest import DSN
from tests.fakes import FakeClient, response, text_block, tool_use
from tests.test_agent003 import SCENARIO, VALID_NARRATION


def _client(script: list) -> TestClient:
    fake = FakeClient(list(script))
    settings = ApiSettings(
        conn_factory=lambda: psycopg.connect(DSN),
        client_factory=lambda: fake,
        usd_to_nok=Decimal(10),
        model="claude-sonnet-5",
    )
    return TestClient(create_app(settings))


HAPPY = [
    response("tool_use", [tool_use(SUBMIT_TOOL, SCENARIO)]),
    response("end_turn", [text_block(VALID_NARRATION)]),
]


@pytest.fixture
def api(db_conn: psycopg.Connection) -> TestClient:
    init_app_schema(db_conn)
    seed_plants(db_conn)
    return _client(HAPPY)


def test_plants_listed(api: TestClient) -> None:
    resp = api.get("/api/plants")
    assert resp.status_code == 200
    assert {p["plant_id"] for p in resp.json()} == {
        "plant-skien",
        "plant-fredrikstad",
    }


def test_simulate_returns_result_and_narration(api: TestClient) -> None:
    resp = api.post("/api/simulate", json={"query": "40% energy shock, one quarter"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["kind"] == "simulation"
    assert body["calls"] == 2
    assert Decimal(body["total_cost_nok"]) > 0
    assert body["narration"] == VALID_NARRATION
    result = body["result"]
    assert result["shocked"]["mean"] < result["baseline"]["mean"]
    assert set(result["tornado"]) == {
        "energy_spot_price",
        "demand_volume",
        "other_variable_cost",
    }
    history = api.get("/api/simulations").json()
    assert len(history) == 1
    detail = api.get(f"/api/simulations/{body['simulation_id']}").json()
    assert detail["narration"] == VALID_NARRATION


def test_identical_query_reproduces_identical_statistics(
    db_conn: psycopg.Connection,
) -> None:
    init_app_schema(db_conn)
    seed_plants(db_conn)
    client = _client(HAPPY + HAPPY)
    first = client.post("/api/simulate", json={"query": "40% shock"}).json()["result"]
    second = client.post("/api/simulate", json={"query": "40% shock"}).json()["result"]
    assert first == second


def test_clarification_flow(db_conn: psycopg.Connection) -> None:
    init_app_schema(db_conn)
    seed_plants(db_conn)
    client = _client(
        [
            response(
                "tool_use",
                [
                    tool_use(
                        SUBMIT_TOOL,
                        {"scenario": None, "clarification_question": "How large?"},
                    )
                ],
            )
        ]
    )
    resp = client.post("/api/simulate", json={"query": "energy gets pricey?"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["kind"] == "clarification"
    assert body["clarification_question"] == "How large?"
    assert client.get("/api/simulations").json() == []


def test_invented_narration_502_and_never_leaks(db_conn: psycopg.Connection) -> None:
    init_app_schema(db_conn)
    seed_plants(db_conn)
    client = _client(
        [
            response("tool_use", [tool_use(SUBMIT_TOOL, SCENARIO)]),
            response("end_turn", [text_block("Margins fall 9.87 MNOK, trust me.")]),
        ]
    )
    resp = client.post("/api/simulate", json={"query": "40% shock"})
    assert resp.status_code == 502
    assert "9.87" not in resp.text
    assert client.get("/api/simulations").json() == []


def test_unknown_simulation_404(api: TestClient) -> None:
    assert api.get("/api/simulations/9999").status_code == 404


def test_short_query_422(api: TestClient) -> None:
    assert api.post("/api/simulate", json={"query": "ok"}).status_code == 422


def test_costs_endpoint_mounted(api: TestClient) -> None:
    api.post("/api/simulate", json={"query": "40% energy shock now"})
    body = api.get("/api/costs").json()
    assert body["calls"] == 2
