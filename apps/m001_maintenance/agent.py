"""App-001 agent wiring: tools, prompts, and the diagnose-breach entry point.

Author: Leif Naess
"""

import json
import logging
import uuid
from dataclasses import asdict
from typing import Any

import psycopg

from apps.m001_maintenance import store
from apps.m001_maintenance.schemas import WorkOrderDraft
from apps.m001_maintenance.trigger import Breach
from chassis.agentio import MalformedAgentOutput
from chassis.agentloop import AgentLoop, AgentResult, LLMClient, ToolDef
from chassis.audit import create_draft, record_agent_step
from chassis.costs import CostMeter

logger = logging.getLogger(__name__)

# Default per the cost posture agreed 2026-08-30 (öre per draft); flip to
# claude-opus-5 in one place if draft quality needs it.
DEFAULT_MODEL = "claude-sonnet-5"

SYSTEM_PROMPT = (
    "You are a maintenance engineer's diagnostic assistant for rotating "
    "equipment. Investigate the reported vibration breach using the tools: "
    "query telemetry statistics, search the equipment manual, and check "
    "parts stock before listing a part. Then submit exactly one work-order "
    "draft via the submit_draft tool. Every repair step must cite the manual "
    "section it comes from (doc_id and section from search results). Always "
    "begin the repair steps with the applicable safety procedure (lockout/"
    "tagout) from the manual. State confidence honestly; a human engineer "
    "approves or rejects your draft."
)


def build_tools(conn: psycopg.Connection) -> list[ToolDef]:
    """Construct the three app tools bound to a DB connection.

    Args:
        conn: Open connection used by all tool executions.

    Returns:
        Tool definitions for the agent loop.

    Author: Leif Naess
    """

    def query_telemetry(tool_input: dict[str, Any]) -> str:
        asset_id = str(tool_input["asset_id"])
        start = float(tool_input.get("start_hour", 0.0))
        end = float(tool_input.get("end_hour", 1e9))
        with conn.cursor() as cur:
            cur.execute(
                "SELECT COUNT(*), AVG(vib_rms), MAX(vib_rms), AVG(temp_c), "
                "MAX(temp_c) FROM telemetry WHERE asset_id = %s "
                "AND hour BETWEEN %s AND %s",
                (asset_id, start, end),
            )
            row = cur.fetchone()
        if row is None or row[0] == 0:
            return f"no telemetry for asset {asset_id} in hours {start}-{end}"
        n, avg_vib, max_vib, avg_temp, max_temp = row
        return (
            f"asset {asset_id}, hours {start}-{end}: {n} samples, "
            f"vib_rms mean {avg_vib:.2f} max {max_vib:.2f} mm/s, "
            f"temp mean {avg_temp:.1f} max {max_temp:.1f} °C"
        )

    def search_manual(tool_input: dict[str, Any]) -> str:
        chunks = store.search_manuals(conn, str(tool_input["query"]))
        if not chunks:
            return "no manual sections match that query"
        return "\n\n".join(
            f"[doc_id {c.doc_id}, section {c.section}] {c.title}\n{c.content}"
            for c in chunks
        )

    def check_parts_stock(tool_input: dict[str, Any]) -> str:
        part_no = str(tool_input["part_no"])
        qty = store.get_stock(conn, part_no)
        if qty is None:
            return f"no stock record for part {part_no}"
        return f"part {part_no}: {qty} on hand"

    return [
        ToolDef(
            name="query_telemetry",
            description=(
                "Summary statistics (vibration RMS, temperature) for one "
                "asset over an hour window."
            ),
            input_schema={
                "type": "object",
                "properties": {
                    "asset_id": {"type": "string"},
                    "start_hour": {"type": "number"},
                    "end_hour": {"type": "number"},
                },
                "required": ["asset_id"],
            },
            fn=query_telemetry,
        ),
        ToolDef(
            name="search_manual",
            description="Full-text search in the equipment manual.",
            input_schema={
                "type": "object",
                "properties": {"query": {"type": "string"}},
                "required": ["query"],
            },
            fn=search_manual,
        ),
        ToolDef(
            name="check_parts_stock",
            description="Stock on hand for a part number.",
            input_schema={
                "type": "object",
                "properties": {"part_no": {"type": "string"}},
                "required": ["part_no"],
            },
            fn=check_parts_stock,
        ),
    ]


def diagnose_breach(
    conn: psycopg.Connection,
    client: LLMClient,
    meter: CostMeter,
    breach: Breach,
    model: str = DEFAULT_MODEL,
) -> tuple[uuid.UUID, AgentResult[WorkOrderDraft]]:
    """Run the diagnostic agent on a breach and persist the outcome.

    Every API call is recorded as an agent step. On success the draft lands
    in status 'pending'. A malformed submission is recorded in the audit log
    ('agent_output_rejected') and re-raised — it never becomes a draft.

    Args:
        conn: Open connection.
        client: Anthropic client (or fake).
        meter: Session cost meter.
        breach: The trigger that fired.
        model: Claude model ID.

    Returns:
        The new draft's ID and the full agent result.

    Raises:
        MalformedAgentOutput: If the model's submission fails validation.
        AgentLoopError: On refusal, protocol breach, or iteration limit.

    Author: Leif Naess
    """
    loop: AgentLoop[WorkOrderDraft] = AgentLoop(
        client=client,
        model=model,
        meter=meter,
        tools=build_tools(conn),
        output_schema=WorkOrderDraft,
        system_prompt=SYSTEM_PROMPT,
    )
    prompt = (
        f"Vibration breach on asset {breach.asset_id}: sustained crossing "
        f"from hour {breach.start_hour:.1f}, peak {breach.peak_vib_rms:.2f} "
        "mm/s RMS. Investigate and submit a work-order draft."
    )
    try:
        result = loop.run(prompt)
    except MalformedAgentOutput as exc:
        logger.exception("agent submission rejected for %s", breach.asset_id)
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO audit_log (event_type, ref_id, detail) "
                "VALUES (%s, %s, %s)",
                (
                    "agent_output_rejected",
                    breach.asset_id,
                    json.dumps({"error": str(exc)[:500]}),
                ),
            )
        conn.commit()
        _record_steps(conn, model, loop)
        raise
    draft_id = create_draft(
        conn,
        breach.asset_id,
        result.draft.model_dump(mode="json"),
        provenance=asdict(result.provenance),
    )
    for step in result.steps:
        record_agent_step(conn, model, step.usage, step.cost_nok, draft_id=draft_id)
    return draft_id, result


def _record_steps(conn: psycopg.Connection, model: str, loop: AgentLoop[Any]) -> None:
    """Persist steps from a failed run — the calls cost money either way."""
    for step in loop.last_steps:
        record_agent_step(conn, model, step.usage, step.cost_nok, draft_id=None)
