"""Tests for app-005 agent wiring: ingestion and cited Q&A with refusal.

Author: Leif Naess
"""

from decimal import Decimal
from typing import Any

import psycopg
import pytest

from apps.m005_knowledge.agent import (
    GapReported,
    answer_question,
    build_ingest_tools,
    build_qa_tools,
    ingest_transcript,
)
from apps.m005_knowledge.store import init_app_schema, seed_corpus
from apps.m005_knowledge.validate import UnknownAssetError, UnseenSpanError
from chassis.agentloop import SUBMIT_TOOL
from chassis.costs import CostMeter
from tests.fakes import FakeClient, response, tool_use

VALVE_SPAN = "span:tr-001-s03"
PRIME_SPAN = "span:tr-001-s05"
GREASE_SPAN = "span:tr-002-s02"


@pytest.fixture
def corpus(db_conn: psycopg.Connection) -> psycopg.Connection:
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


def _meter() -> CostMeter:
    return CostMeter(usd_to_nok=Decimal(10))


def _entry(span_refs: list[str], asset_id: str = "P-100") -> dict[str, Any]:
    return {
        "asset_id": asset_id,
        "title": "Cold-weather valve handling",
        "summary": "Below -15C, tap the actuator with the nylon mallet first.",
        "span_refs": span_refs,
    }


PROPOSAL: dict[str, Any] = {"entries": [_entry([VALVE_SPAN]), _entry([PRIME_SPAN])]}

ANSWER: dict[str, Any] = {
    "answer": "Tap the actuator housing twice with the nylon mallet before opening.",
    "span_refs": [VALVE_SPAN],
}


def test_ingest_tools_execute(corpus: psycopg.Connection) -> None:
    tools = {t.name: t for t in build_ingest_tools(corpus)}
    assert set(tools) == {"get_transcript_spans", "list_assets"}
    spans = tools["get_transcript_spans"].fn({"transcript_id": "tr-001"})
    assert VALVE_SPAN in spans
    assert "unknown transcript" in tools["get_transcript_spans"].fn(
        {"transcript_id": "tr-999"}
    )
    assets = tools["list_assets"].fn({})
    assert "P-100" in assets and "P-102" in assets


def test_qa_tools_record_seen_and_raise_gap(corpus: psycopg.Connection) -> None:
    seen: set[str] = set()
    tools = {t.name: t for t in build_qa_tools(corpus, seen)}
    assert set(tools) == {"search_spans", "report_gap"}
    output = tools["search_spans"].fn({"query": "P-100 discharge valve cold stick"})
    assert VALVE_SPAN in output
    assert VALVE_SPAN in seen
    with pytest.raises(GapReported):
        tools["report_gap"].fn(
            {"question": "Torque for coupling bolts?", "asset_id": "P-100"}
        )


def test_ingest_creates_pending_draft_with_frozen_spans(
    corpus: psycopg.Connection,
) -> None:
    client = FakeClient(
        [
            response(
                "tool_use",
                [tool_use("get_transcript_spans", {"transcript_id": "tr-001"})],
            ),
            response("tool_use", [tool_use(SUBMIT_TOOL, PROPOSAL, "tu_2")]),
        ]
    )
    draft_id, result = ingest_transcript(corpus, client, _meter(), "tr-001")
    with corpus.cursor() as cur:
        cur.execute(
            "SELECT subject_id, status, payload FROM drafts WHERE draft_id = %s",
            (draft_id,),
        )
        row = cur.fetchone()
    assert row is not None
    subject_id, status, payload = row
    assert subject_id == "tr-001" and status == "pending"
    assert len(payload["entries"]) == 2
    for entry in payload["entries"]:
        assert entry["sources"]
        assert all(s["resolved"] for s in entry["sources"])
    with corpus.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM agent_steps WHERE draft_id = %s", (draft_id,))
        steps_row = cur.fetchone()
    assert steps_row is not None and steps_row[0] == 2
    assert result.total_cost_nok > 0


def test_ingest_foreign_span_gets_one_retry(corpus: psycopg.Connection) -> None:
    foreign: dict[str, Any] = {"entries": [_entry([GREASE_SPAN])]}
    client = FakeClient(
        [
            response("tool_use", [tool_use(SUBMIT_TOOL, foreign)]),
            response("tool_use", [tool_use(SUBMIT_TOOL, PROPOSAL, "tu_2")]),
        ]
    )
    draft_id, _result = ingest_transcript(corpus, client, _meter(), "tr-001")
    assert len(client.requests) == 2
    assert GREASE_SPAN in client.requests[1]["messages"][0]["content"]
    assert draft_id is not None


def test_ingest_unknown_asset_twice_rejected_and_audited(
    corpus: psycopg.Connection,
) -> None:
    bad: dict[str, Any] = {"entries": [_entry([VALVE_SPAN], asset_id="P-999")]}
    client = FakeClient(
        [
            response("tool_use", [tool_use(SUBMIT_TOOL, bad)]),
            response("tool_use", [tool_use(SUBMIT_TOOL, bad, "tu_2")]),
        ]
    )
    with pytest.raises(UnknownAssetError):
        ingest_transcript(corpus, client, _meter(), "tr-001")
    with corpus.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM drafts")
        drafts_row = cur.fetchone()
        cur.execute(
            "SELECT COUNT(*) FROM audit_log WHERE event_type = 'agent_output_rejected'"
        )
        audit_row = cur.fetchone()
    assert drafts_row is not None and drafts_row[0] == 0
    assert audit_row is not None and audit_row[0] == 1


def test_answer_cites_seen_spans(corpus: psycopg.Connection) -> None:
    client = FakeClient(
        [
            response(
                "tool_use",
                [tool_use("search_spans", {"query": "P-100 discharge valve cold"})],
            ),
            response("tool_use", [tool_use(SUBMIT_TOOL, ANSWER, "tu_2")]),
        ]
    )
    outcome = answer_question(
        corpus, client, _meter(), "The discharge valve on P-100 will not open"
    )
    assert outcome.kind == "answered"
    assert outcome.span_refs == [VALVE_SPAN]
    with corpus.cursor() as cur:
        cur.execute("SELECT kind, answer FROM qa_exchanges")
        rows = cur.fetchall()
    assert rows == [("answered", ANSWER["answer"])]
    with corpus.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM agent_steps")
        steps_row = cur.fetchone()
    assert steps_row is not None and steps_row[0] == 2


def test_answer_citing_unseen_span_gets_one_retry(
    corpus: psycopg.Connection,
) -> None:
    # The grease span exists and resolves — but this run never searched it up,
    # so citing it is rejected: an answer may only cite what it actually read.
    unseen: dict[str, Any] = {"answer": "Grease it.", "span_refs": [GREASE_SPAN]}
    client = FakeClient(
        [
            response(
                "tool_use",
                [tool_use("search_spans", {"query": "P-100 discharge valve cold"})],
            ),
            response("tool_use", [tool_use(SUBMIT_TOOL, unseen, "tu_2")]),
            response("tool_use", [tool_use(SUBMIT_TOOL, ANSWER, "tu_3")]),
        ]
    )
    outcome = answer_question(
        corpus, client, _meter(), "The discharge valve on P-100 will not open"
    )
    assert outcome.kind == "answered"
    assert len(client.requests) == 3
    assert GREASE_SPAN in client.requests[2]["messages"][0]["content"]


def test_answer_unseen_twice_rejected_and_audited(
    corpus: psycopg.Connection,
) -> None:
    unseen: dict[str, Any] = {"answer": "Grease it.", "span_refs": [GREASE_SPAN]}
    client = FakeClient(
        [
            response("tool_use", [tool_use(SUBMIT_TOOL, unseen)]),
            response("tool_use", [tool_use(SUBMIT_TOOL, unseen, "tu_2")]),
        ]
    )
    with pytest.raises(UnseenSpanError):
        answer_question(corpus, client, _meter(), "Some question")
    with corpus.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM qa_exchanges")
        exchanges_row = cur.fetchone()
        cur.execute(
            "SELECT COUNT(*) FROM audit_log WHERE event_type = 'agent_output_rejected'"
        )
        audit_row = cur.fetchone()
    assert exchanges_row is not None and exchanges_row[0] == 0
    assert audit_row is not None and audit_row[0] == 1


def test_out_of_corpus_question_records_gap(corpus: psycopg.Connection) -> None:
    client = FakeClient(
        [
            response(
                "tool_use",
                [tool_use("search_spans", {"query": "flow meter calibration"})],
            ),
            response(
                "tool_use",
                [
                    tool_use(
                        "report_gap",
                        {
                            "question": "How do I calibrate the flow meter on P-100?",
                            "asset_id": "P-100",
                        },
                        "tu_2",
                    )
                ],
            ),
        ]
    )
    outcome = answer_question(
        corpus, client, _meter(), "How do I calibrate the flow meter on P-100?"
    )
    assert outcome.kind == "gap"
    assert outcome.answer is None
    assert outcome.gap_id is not None
    with corpus.cursor() as cur:
        cur.execute("SELECT question, asset_id, status FROM knowledge_gaps")
        rows = cur.fetchall()
    assert rows == [("How do I calibrate the flow meter on P-100?", "P-100", "open")]
    with corpus.cursor() as cur:
        cur.execute("SELECT kind FROM qa_exchanges")
        kinds = [r[0] for r in cur.fetchall()]
    assert kinds == ["gap"]
