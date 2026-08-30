"""Tests for the draft lifecycle and the HITL gate invariant.

Author: Leif Naess
"""

import uuid
from decimal import Decimal

import psycopg
import pytest

from chassis.audit import (
    AlreadyDecidedError,
    DraftNotFoundError,
    create_draft,
    record_agent_step,
    record_decision,
)
from chassis.costs import TokenUsage

PAYLOAD: dict[str, object] = {
    "root_cause_hypothesis": "bearing wear",
    "confidence": 0.9,
}


def _insert_asset(conn: psycopg.Connection, asset_id: str = "P-101") -> str:
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO assets (asset_id, baseline_vib_rms, baseline_temp_c, "
            "fault, fault_severity) VALUES (%s, 1.0, 55.0, 'none', 0.0)",
            (asset_id,),
        )
    conn.commit()
    return asset_id


def _draft_status(conn: psycopg.Connection, draft_id: uuid.UUID) -> str:
    with conn.cursor() as cur:
        cur.execute("SELECT status FROM drafts WHERE draft_id = %s", (draft_id,))
        row = cur.fetchone()
    assert row is not None, f"draft {draft_id} not found"
    return row[0]


def _audit_events(conn: psycopg.Connection) -> list[str]:
    with conn.cursor() as cur:
        cur.execute("SELECT event_type FROM audit_log ORDER BY id")
        return [row[0] for row in cur.fetchall()]


def test_new_draft_is_pending_and_audited(db_conn: psycopg.Connection) -> None:
    asset = _insert_asset(db_conn)
    draft_id = create_draft(db_conn, asset, PAYLOAD)
    assert _draft_status(db_conn, draft_id) == "pending"
    assert "draft_created" in _audit_events(db_conn)


def test_approval_flips_status_and_writes_decision_and_audit(
    db_conn: psycopg.Connection,
) -> None:
    asset = _insert_asset(db_conn)
    draft_id = create_draft(db_conn, asset, PAYLOAD)
    record_decision(db_conn, draft_id, "approved", actor="leif")
    assert _draft_status(db_conn, draft_id) == "approved"
    with db_conn.cursor() as cur:
        cur.execute(
            "SELECT action, actor FROM decisions WHERE draft_id = %s", (draft_id,)
        )
        assert cur.fetchone() == ("approved", "leif")
    assert "decision" in _audit_events(db_conn)


def test_rejection_flips_status(db_conn: psycopg.Connection) -> None:
    asset = _insert_asset(db_conn)
    draft_id = create_draft(db_conn, asset, PAYLOAD)
    record_decision(db_conn, draft_id, "rejected", actor="leif")
    assert _draft_status(db_conn, draft_id) == "rejected"


def test_second_decision_raises(db_conn: psycopg.Connection) -> None:
    asset = _insert_asset(db_conn)
    draft_id = create_draft(db_conn, asset, PAYLOAD)
    record_decision(db_conn, draft_id, "approved", actor="leif")
    with pytest.raises(AlreadyDecidedError):
        record_decision(db_conn, draft_id, "rejected", actor="leif")
    assert _draft_status(db_conn, draft_id) == "approved"


def test_decision_on_unknown_draft_raises(db_conn: psycopg.Connection) -> None:
    with pytest.raises(DraftNotFoundError):
        record_decision(db_conn, uuid.uuid4(), "approved", actor="leif")


def test_invalid_action_raises(db_conn: psycopg.Connection) -> None:
    asset = _insert_asset(db_conn)
    draft_id = create_draft(db_conn, asset, PAYLOAD)
    with pytest.raises(ValueError):
        record_decision(db_conn, draft_id, "auto-approved", actor="leif")  # type: ignore[arg-type]


def test_agent_step_logged_with_cost(db_conn: psycopg.Connection) -> None:
    asset = _insert_asset(db_conn)
    draft_id = create_draft(db_conn, asset, PAYLOAD)
    usage = TokenUsage(input_tokens=5000, output_tokens=800)
    step_id = record_agent_step(
        db_conn, "claude-sonnet-5", usage, Decimal("0.1800"), draft_id=draft_id
    )
    with db_conn.cursor() as cur:
        cur.execute(
            "SELECT model, input_tokens, output_tokens, cost_nok, draft_id "
            "FROM agent_steps WHERE id = %s",
            (step_id,),
        )
        row = cur.fetchone()
    assert row is not None
    assert row[0] == "claude-sonnet-5"
    assert row[1] == 5000
    assert row[2] == 800
    assert row[3] == Decimal("0.1800")
    assert row[4] == draft_id
    assert "agent_step" in _audit_events(db_conn)
