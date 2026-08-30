"""Tests for the app-005 transcript corpus, search recall, and gap store.

Author: Leif Naess
"""

import psycopg
import pytest

from apps.m005_knowledge.store import (
    PLANTED_QA,
    get_transcript_spans,
    init_app_schema,
    insert_entries,
    list_entries,
    list_gaps,
    list_transcripts,
    record_exchange,
    record_gap,
    resolve_source,
    search_spans,
    seed_corpus,
)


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


def test_schema_is_idempotent(db_conn: psycopg.Connection) -> None:
    init_app_schema(db_conn)
    init_app_schema(db_conn)


def test_corpus_shape(corpus: psycopg.Connection) -> None:
    transcripts = list_transcripts(corpus)
    assert len(transcripts) >= 3
    for t in transcripts:
        spans = get_transcript_spans(corpus, t.transcript_id)
        assert len(spans) >= 4
        assert [s.seq for s in spans] == sorted(s.seq for s in spans)


def test_answer_key_spans_exist_verbatim(corpus: psycopg.Connection) -> None:
    assert len(PLANTED_QA) >= 5
    for _question, span_id in PLANTED_QA:
        resolved = resolve_source(corpus, f"span:{span_id}")
        assert resolved is not None, span_id


def test_recall_every_planted_item_found_by_natural_question(
    corpus: psycopg.Connection,
) -> None:
    for question, span_id in PLANTED_QA:
        hits = search_spans(corpus, question, limit=5)
        assert span_id in [h.span_id for h in hits], question


def test_search_handles_stopword_only_query(corpus: psycopg.Connection) -> None:
    assert search_spans(corpus, "the of and") == []


def test_resolve_span_ref_carries_provenance(corpus: psycopg.Connection) -> None:
    _question, span_id = PLANTED_QA[0]
    resolved = resolve_source(corpus, f"span:{span_id}")
    assert resolved is not None
    assert "Odd Gundersen" in resolved
    assert "passage" in resolved


def test_unresolvable_and_malformed_refs_are_none(
    corpus: psycopg.Connection,
) -> None:
    assert resolve_source(corpus, "span:tr-999-s01") is None
    assert resolve_source(corpus, "supplier:port-textil") is None
    assert resolve_source(corpus, "gibberish") is None


def test_gap_roundtrip(corpus: psycopg.Connection) -> None:
    gap_id = record_gap(corpus, "How do I calibrate the flow meter?", "P-100")
    gaps = list_gaps(corpus)
    assert any(g.gap_id == gap_id and g.status == "open" for g in gaps)
    assert list_gaps(corpus, status="open")


def test_entries_materialize_and_list_by_asset(corpus: psycopg.Connection) -> None:
    inserted = insert_entries(
        corpus,
        [
            {
                "asset_id": "P-100",
                "title": "Cold-weather valve handling",
                "summary": "Tap the actuator before opening below -15C.",
                "span_ids": [PLANTED_QA[0][1]],
            }
        ],
    )
    assert inserted == 1
    entries = list_entries(corpus, asset_id="P-100")
    assert len(entries) == 1
    assert entries[0].span_ids == [PLANTED_QA[0][1]]
    assert list_entries(corpus, asset_id="P-102") == []


def test_exchange_log_roundtrip(corpus: psycopg.Connection) -> None:
    record_exchange(corpus, "q1", "answered", "a1", ["span:tr-001-s03"])
    record_exchange(corpus, "q2", "gap", None, [])
    with corpus.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM qa_exchanges")
        row = cur.fetchone()
    assert row is not None and row[0] == 2
