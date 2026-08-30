"""Tests for app-001 agent wiring: diagnose_breach end-to-end minus the API.

Author: Leif Naess
"""

from decimal import Decimal
from typing import Any

import psycopg
import pytest

from apps.m001_maintenance.agent import build_tools, diagnose_breach
from apps.m001_maintenance.store import init_app_schema, seed_manual_corpus, seed_parts
from apps.m001_maintenance.telemetry import AssetSpec, Fault
from apps.m001_maintenance.trigger import Breach
from chassis.agentio import MalformedAgentOutput
from chassis.agentloop import SUBMIT_TOOL
from chassis.costs import CostMeter
from chassis.seeder import seed_assets
from tests.fakes import FakeClient, response, tool_use
from tests.test_agentloop import VALID_DRAFT

BREACH = Breach(asset_id="P-101", start_hour=48.0, peak_vib_rms=3.1)


@pytest.fixture
def app_db(db_conn: psycopg.Connection) -> psycopg.Connection:
    init_app_schema(db_conn)
    seed_manual_corpus(db_conn)
    seed_parts(db_conn)
    seed_assets(
        db_conn,
        [
            AssetSpec(
                asset_id="P-101",
                baseline_vib_rms=1.0,
                baseline_temp_c=55.0,
                fault=Fault.BEARING_WEAR,
                fault_severity=3.0,
            )
        ],
        duration_hours=72,
        dt_minutes=10,
        seed=2026,
    )
    return db_conn


def _meter() -> CostMeter:
    return CostMeter(usd_to_nok=Decimal(10))


def test_tools_execute_against_db(app_db: psycopg.Connection) -> None:
    tools = {t.name: t for t in build_tools(app_db)}
    assert set(tools) == {"query_telemetry", "search_manual", "check_parts_stock"}
    stats = tools["query_telemetry"].fn(
        {"asset_id": "P-101", "start_hour": 0.0, "end_hour": 72.0}
    )
    assert "vib_rms" in stats
    manual = tools["search_manual"].fn({"query": "bearing inspection"})
    assert "section" in manual.lower()
    stock = tools["check_parts_stock"].fn({"part_no": "SKF-6205"})
    assert "SKF-6205" in stock
    missing = tools["check_parts_stock"].fn({"part_no": "NO-SUCH-PART"})
    assert "no stock record" in missing.lower()


def test_successful_diagnosis_creates_pending_draft_and_steps(
    app_db: psycopg.Connection,
) -> None:
    client = FakeClient(
        [
            response("tool_use", [tool_use("query_telemetry", {"asset_id": "P-101"})]),
            response("tool_use", [tool_use(SUBMIT_TOOL, VALID_DRAFT, "tu_2")]),
        ]
    )
    draft_id, result = diagnose_breach(app_db, client, _meter(), BREACH)
    with app_db.cursor() as cur:
        cur.execute("SELECT status FROM drafts WHERE draft_id = %s", (draft_id,))
        status_row = cur.fetchone()
        cur.execute("SELECT COUNT(*) FROM agent_steps WHERE draft_id = %s", (draft_id,))
        steps_row = cur.fetchone()
    assert status_row is not None and status_row[0] == "pending"
    assert steps_row is not None and steps_row[0] == 2
    assert result.total_cost_nok > 0
    assert BREACH.asset_id in client.requests[0]["messages"][0]["content"]


def test_malformed_submission_logged_and_no_draft(app_db: psycopg.Connection) -> None:
    bad: dict[str, Any] = dict(VALID_DRAFT, repair_steps=[])
    client = FakeClient([response("tool_use", [tool_use(SUBMIT_TOOL, bad)])])
    with pytest.raises(MalformedAgentOutput):
        diagnose_breach(app_db, client, _meter(), BREACH)
    with app_db.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM drafts")
        drafts_row = cur.fetchone()
        cur.execute(
            "SELECT COUNT(*) FROM audit_log WHERE event_type = 'agent_output_rejected'"
        )
        audit_row = cur.fetchone()
        cur.execute("SELECT COUNT(*) FROM agent_steps")
        steps_row = cur.fetchone()
    assert drafts_row is not None and drafts_row[0] == 0
    assert audit_row is not None and audit_row[0] == 1
    # The failed call still cost money — it must still be logged.
    assert steps_row is not None and steps_row[0] == 1
