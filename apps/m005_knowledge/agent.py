"""App-005 agent wiring: ingestion and cited Q&A with a refusal path.

Two loops on the chassis. Ingestion structures one transcript into a
pending knowledge-entry draft (the plant manager approves before it counts
as knowledge). Q&A answers a technician's question citing only spans this
run's search returned — or refuses via the report_gap tool, which queues
the question for the next interview instead of inventing a procedure.

Author: Leif Naess
"""

import logging
import uuid
from dataclasses import asdict, dataclass, field
from typing import Any

import psycopg

from apps.m005_knowledge import store
from apps.m005_knowledge.schemas import Answer, IngestProposal
from apps.m005_knowledge.validate import (
    ProposalValidationError,
    validate_answer,
    validate_entries,
)
from chassis.agentio import MalformedAgentOutput
from chassis.agentloop import AgentLoop, AgentResult, LLMClient, StepCost, ToolDef
from chassis.audit import create_draft, record_agent_step, record_rejected_run
from chassis.costs import CostMeter

logger = logging.getLogger(__name__)

DEFAULT_MODEL = "claude-sonnet-5"

INGEST_SYSTEM_PROMPT = (
    "You are structuring an interview transcript from a retiring senior "
    "operator into knowledge entries for the maintenance team. Read the "
    "transcript spans and the asset fleet with the tools, then submit via "
    "submit_draft: one entry per distinct piece of operational knowledge, "
    "each linked to the asset it concerns and citing the span_refs "
    "(span:…) it came from, copied verbatim from tool output. Only cite "
    "spans of the transcript you were asked to ingest. Skip pure "
    "war stories with no operational content. A human reviews and approves "
    "the entries before they become searchable knowledge."
)

QA_SYSTEM_PROMPT = (
    "You help junior technicians with operational questions, answering "
    "ONLY from the captured interview corpus. Search it with search_spans "
    "(use plant vocabulary and the asset id as keywords; search more than "
    "once with different terms if needed). Submit via submit_draft an "
    "answer grounded in the passages you found, citing their span refs "
    "(span:…) copied verbatim from search output — cite only spans your "
    "searches returned this session. If the corpus does not cover the "
    "question, do NOT answer from general knowledge and do NOT guess: call "
    "report_gap with the question instead, so it lands on the agenda for "
    "the next interview. An operational procedure that is not in the "
    "corpus does not exist for you."
)

_INGEST_PROMPT = (
    "Structure transcript {transcript_id} into knowledge entries and "
    "submit the proposal."
)

_QA_PROMPT = "Question from a junior technician: {question}"


class GapReported(Exception):
    """The model declared the question outside the captured knowledge."""

    def __init__(self, question: str, asset_id: str | None) -> None:
        self.question = question
        self.asset_id = asset_id
        super().__init__(question)


@dataclass(frozen=True)
class QAOutcome:
    """What came back for a technician's question."""

    kind: str  # 'answered' | 'gap'
    answer: str | None = None
    span_refs: list[str] = field(default_factory=list)
    gap_id: int | None = None


def build_ingest_tools(conn: psycopg.Connection) -> list[ToolDef]:
    """Tools for the ingestion loop.

    Author: Leif Naess
    """

    def get_transcript_spans_tool(tool_input: dict[str, Any]) -> str:
        transcript_id = str(tool_input["transcript_id"])
        spans = store.get_transcript_spans(conn, transcript_id)
        if not spans:
            return f"unknown transcript {transcript_id}"
        return "\n".join(f"span:{s.span_id} | {s.content}" for s in spans)

    def list_assets_tool(tool_input: dict[str, Any]) -> str:
        with conn.cursor() as cur:
            cur.execute("SELECT asset_id, fault FROM assets ORDER BY asset_id")
            rows = cur.fetchall()
        return "\n".join(f"{a} (known fault state: {f})" for a, f in rows)

    return [
        ToolDef(
            name="get_transcript_spans",
            description="All passages of one transcript, with their span refs.",
            input_schema={
                "type": "object",
                "properties": {"transcript_id": {"type": "string"}},
                "required": ["transcript_id"],
            },
            fn=get_transcript_spans_tool,
        ),
        ToolDef(
            name="list_assets",
            description="The asset fleet knowledge entries may link to.",
            input_schema={"type": "object", "properties": {}},
            fn=list_assets_tool,
        ),
    ]


def build_qa_tools(conn: psycopg.Connection, seen_refs: set[str]) -> list[ToolDef]:
    """Tools for the Q&A loop; search results are recorded into seen_refs.

    Author: Leif Naess
    """

    def search_spans_tool(tool_input: dict[str, Any]) -> str:
        spans = store.search_spans(conn, str(tool_input["query"]))
        if not spans:
            return "no passages matched"
        for span in spans:
            seen_refs.add(f"span:{span.span_id}")
        return "\n".join(f"span:{s.span_id} | {s.content}" for s in spans)

    def report_gap_tool(tool_input: dict[str, Any]) -> str:
        raise GapReported(
            question=str(tool_input["question"]),
            asset_id=(
                str(tool_input["asset_id"]) if tool_input.get("asset_id") else None
            ),
        )

    return [
        ToolDef(
            name="search_spans",
            description=(
                "Full-text search over the interview corpus; returns the best "
                "matching passages with their span refs."
            ),
            input_schema={
                "type": "object",
                "properties": {"query": {"type": "string"}},
                "required": ["query"],
            },
            fn=search_spans_tool,
        ),
        ToolDef(
            name="report_gap",
            description=(
                "Declare the question not answerable from the captured "
                "corpus; it is queued for the next interview. Ends the run."
            ),
            input_schema={
                "type": "object",
                "properties": {
                    "question": {"type": "string"},
                    "asset_id": {"type": "string"},
                },
                "required": ["question"],
            },
            fn=report_gap_tool,
        ),
    ]


def _run_with_retry[T: (IngestProposal, Answer)](
    conn: psycopg.Connection,
    loop: AgentLoop[T],
    base_prompt: str,
    validate: Any,
    ref_id: str,
    model: str,
) -> tuple[AgentResult[T], list[StepCost]]:
    """One corrective retry for both rejection layers (the 004 lesson)."""
    spent: list[StepCost] = []
    prompt = base_prompt
    for attempt in (1, 2):
        try:
            result = loop.run(prompt)
        except MalformedAgentOutput as exc:
            spent.extend(loop.last_steps)
            logger.warning("submission malformed (attempt %d): %.300s", attempt, exc)
            if attempt == 2:
                record_rejected_run(conn, ref_id, str(exc), model, spent)
                raise
            prompt = (
                f"{base_prompt}\n\nYour previous submission did not match "
                f"the submit_draft schema: {exc}. Submit a plain JSON "
                "object matching the schema — never a JSON-encoded string."
            )
            continue
        spent.extend(loop.last_steps)
        try:
            validate(result.draft)
            return result, spent
        except ProposalValidationError as exc:
            logger.warning("submission rejected (attempt %d): %.300s", attempt, exc)
            if attempt == 2:
                record_rejected_run(conn, ref_id, str(exc), model, spent)
                raise
            prompt = (
                f"{base_prompt}\n\nYour previous submission was rejected: "
                f"{exc}. Correct it and submit again, citing only span refs "
                "that appear verbatim in tool output for this task."
            )
    raise AssertionError("unreachable")


def ingest_transcript(
    conn: psycopg.Connection,
    client: LLMClient,
    meter: CostMeter,
    transcript_id: str,
    model: str = DEFAULT_MODEL,
) -> tuple[uuid.UUID, AgentResult[IngestProposal]]:
    """Structure one transcript into a pending knowledge-entry draft.

    The draft payload freezes each entry's cited passages; approval (API
    layer) materializes the entries into the knowledge browser.

    Author: Leif Naess
    """
    loop: AgentLoop[IngestProposal] = AgentLoop(
        client=client,
        model=model,
        meter=meter,
        tools=build_ingest_tools(conn),
        output_schema=IngestProposal,
        system_prompt=INGEST_SYSTEM_PROMPT,
    )
    result, spent = _run_with_retry(
        conn,
        loop,
        _INGEST_PROMPT.format(transcript_id=transcript_id),
        lambda draft: validate_entries(conn, draft, transcript_id),
        transcript_id,
        model,
    )
    payload: dict[str, Any] = {
        "transcript_id": transcript_id,
        "entries": [
            {
                **entry.model_dump(mode="json"),
                "sources": [
                    {"ref": ref, "resolved": store.resolve_source(conn, ref)}
                    for ref in entry.span_refs
                ],
            }
            for entry in result.draft.entries
        ],
    }
    draft_id = create_draft(
        conn, transcript_id, payload, provenance=asdict(result.provenance)
    )
    for step in spent:
        record_agent_step(conn, model, step.usage, step.cost_nok, draft_id=draft_id)
    return draft_id, result


def answer_question(
    conn: psycopg.Connection,
    client: LLMClient,
    meter: CostMeter,
    question: str,
    model: str = DEFAULT_MODEL,
) -> QAOutcome:
    """Answer with citations, or record a knowledge gap.

    Author: Leif Naess
    """
    seen_refs: set[str] = set()
    loop: AgentLoop[Answer] = AgentLoop(
        client=client,
        model=model,
        meter=meter,
        tools=build_qa_tools(conn, seen_refs),
        output_schema=Answer,
        system_prompt=QA_SYSTEM_PROMPT,
    )
    try:
        result, spent = _run_with_retry(
            conn,
            loop,
            _QA_PROMPT.format(question=question),
            lambda draft: validate_answer(conn, draft, seen_refs),
            "qa",
            model,
        )
    except GapReported as gap:
        for step in loop.last_steps:
            record_agent_step(conn, model, step.usage, step.cost_nok)
        gap_id = store.record_gap(conn, gap.question, gap.asset_id)
        store.record_exchange(conn, question, "gap", None, [])
        return QAOutcome(kind="gap", gap_id=gap_id)
    for step in spent:
        record_agent_step(conn, model, step.usage, step.cost_nok)
    store.record_exchange(
        conn, question, "answered", result.draft.answer, result.draft.span_refs
    )
    return QAOutcome(
        kind="answered",
        answer=result.draft.answer,
        span_refs=result.draft.span_refs,
    )
