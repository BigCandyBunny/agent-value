"""App-004 agent wiring: portfolio tools, prompts, statement drafting.

The agent drafts; the rule engine decides what is risky and the claim
validator decides what may render. A statement that cites an unknown ref or
skips a flagged supplier gets exactly one retry with the rejection as
feedback, then fails loudly.

Author: Leif Naess
"""

import logging
import uuid
from collections import Counter
from dataclasses import asdict
from typing import Any

import psycopg

from apps.m004_transparency import store
from apps.m004_transparency.claims import StatementValidationError, validate_statement
from apps.m004_transparency.risk import RiskSignal, detect_signals
from apps.m004_transparency.schemas import DueDiligenceStatement
from chassis.agentio import MalformedAgentOutput
from chassis.agentloop import AgentLoop, AgentResult, LLMClient, StepCost, ToolDef
from chassis.audit import create_draft, record_agent_step, record_rejected_run
from chassis.costs import CostMeter

logger = logging.getLogger(__name__)

DEFAULT_MODEL = "claude-sonnet-5"

SYSTEM_PROMPT = (
    "You are a compliance-drafting assistant preparing the annual Norwegian "
    "Åpenhetsloven (Transparency Act) due-diligence statement for a supplier "
    "portfolio. Use the tools to read the portfolio summary, the "
    "code-computed risk signals, and supplier details, then submit the "
    "statement via submit_draft with exactly three sections in order: "
    "organisation, risk_findings, measures. Every claim must carry "
    "source_refs copied verbatim from refs shown in tool output "
    "(supplier:…, relation:…, doc:…) — never invent a ref. The "
    "risk_findings section must cite evidence for every flagged supplier. "
    "Proposed measures are recommendations for the client to decide, not "
    "commitments. This is work-product support for the client's own "
    "compliance process, not legal advice; a human reviews and signs off "
    "each section before anything is published."
)

_BASE_PROMPT = (
    "Draft this year's Åpenhetsloven due-diligence statement for the "
    "portfolio. Investigate with the tools first, then submit the "
    "three-section statement."
)


def build_tools(conn: psycopg.Connection) -> list[ToolDef]:
    """Construct the app tools bound to a DB connection.

    Author: Leif Naess
    """

    def get_portfolio_summary_tool(tool_input: dict[str, Any]) -> str:
        suppliers = store.list_suppliers(conn)
        tiers = Counter(s.tier for s in suppliers)
        countries = Counter(s.country for s in suppliers)
        sectors = Counter(s.sector for s in suppliers)
        return (
            f"{len(suppliers)} suppliers: {tiers[1]} tier-1, {tiers[2]} tier-2. "
            "Countries: "
            + ", ".join(f"{c}×{n}" for c, n in countries.most_common())
            + ". Sectors: "
            + ", ".join(f"{s}×{n}" for s, n in sectors.most_common())
            + "."
        )

    def get_risk_signals_tool(tool_input: dict[str, Any]) -> str:
        signals = detect_signals(conn)
        if not signals:
            return "no risk signals detected"
        return "\n".join(
            f"{s.code} | supplier {s.supplier_id} | weight {s.weight} | "
            f"{s.reason} | sources: {', '.join(s.source_refs)}"
            for s in signals
        )

    def get_supplier_details_tool(tool_input: dict[str, Any]) -> str:
        supplier_id = str(tool_input["supplier_id"])
        resolved = store.resolve_source(conn, f"supplier:{supplier_id}")
        if resolved is None:
            return f"no supplier {supplier_id} in the portfolio"
        lines = [f"supplier:{supplier_id} | {resolved}"]
        for doc in store.list_documents(conn):
            if doc.supplier_id == supplier_id:
                lines.append(
                    f"doc:{doc.doc_id} | {doc.kind} | {doc.title} ({doc.published})"
                )
        for rel in store.list_relations(conn):
            if supplier_id in (rel.parent_id, rel.child_id):
                lines.append(
                    f"relation:{rel.relation_id} | {rel.parent_id} sources "
                    f"{rel.component} from {rel.child_id}"
                )
        return "\n".join(lines)

    return [
        ToolDef(
            name="get_portfolio_summary",
            description="Portfolio head counts by tier, country and sector.",
            input_schema={"type": "object", "properties": {}},
            fn=get_portfolio_summary_tool,
        ),
        ToolDef(
            name="get_risk_signals",
            description=(
                "The code-computed risk signals with their evidence source refs."
            ),
            input_schema={"type": "object", "properties": {}},
            fn=get_risk_signals_tool,
        ),
        ToolDef(
            name="get_supplier_details",
            description=(
                "One supplier's row plus its documents and sourcing relations, "
                "each with its citable source ref."
            ),
            input_schema={
                "type": "object",
                "properties": {"supplier_id": {"type": "string"}},
                "required": ["supplier_id"],
            },
            fn=get_supplier_details_tool,
        ),
    ]


def _run_validated(
    conn: psycopg.Connection,
    loop: AgentLoop[DueDiligenceStatement],
    signals: list[RiskSignal],
    model: str,
) -> tuple[AgentResult[DueDiligenceStatement], list[StepCost]]:
    """Run the loop; on a validation rejection, retry once with feedback."""
    spent: list[StepCost] = []
    prompt = _BASE_PROMPT
    for attempt in (1, 2):
        try:
            result = loop.run(prompt)
        except MalformedAgentOutput as exc:
            spent.extend(loop.last_steps)
            logger.exception("statement submission malformed")
            record_rejected_run(conn, "statement", str(exc), model, spent)
            raise
        spent.extend(loop.last_steps)
        try:
            validate_statement(conn, result.draft, signals)
            return result, spent
        except StatementValidationError as exc:
            logger.warning("statement rejected (attempt %d): %.300s", attempt, exc)
            if attempt == 2:
                record_rejected_run(conn, "statement", str(exc), model, spent)
                raise
            prompt = (
                f"{_BASE_PROMPT}\n\nYour previous submission was rejected: "
                f"{exc}. Correct the statement and submit again, citing only "
                "source refs that appear verbatim in tool output."
            )
    raise AssertionError("unreachable")


def draft_statement(
    conn: psycopg.Connection,
    client: LLMClient,
    meter: CostMeter,
    model: str = DEFAULT_MODEL,
) -> tuple[list[uuid.UUID], AgentResult[DueDiligenceStatement]]:
    """Run the drafting agent and persist one draft per section.

    Each section becomes its own chassis draft (subject `stmt-<section>`) so
    the HITL gate signs sections independently. Claim sources are resolved
    and frozen into the payload at draft time — the provenance panel shows
    the evidence as it stood when the draft was made.

    Args:
        conn: Open connection.
        client: Anthropic client (or fake).
        meter: Session cost meter.
        model: Claude model ID.

    Returns:
        The three section draft IDs (statement order) and the agent result.

    Raises:
        StatementValidationError: If the statement fails validation twice.
        MalformedAgentOutput: If the model's submission fails the schema.
        AgentLoopError: On refusal, protocol breach, or iteration limit.

    Author: Leif Naess
    """
    signals = detect_signals(conn)
    loop: AgentLoop[DueDiligenceStatement] = AgentLoop(
        client=client,
        model=model,
        meter=meter,
        tools=build_tools(conn),
        output_schema=DueDiligenceStatement,
        system_prompt=SYSTEM_PROMPT,
    )
    result, spent = _run_validated(conn, loop, signals, model)

    provenance = asdict(result.provenance)
    draft_ids: list[uuid.UUID] = []
    for section in result.draft.sections:
        payload: dict[str, Any] = {
            "section": section.section,
            "title": section.title,
            "claims": [
                {
                    "text": claim.text,
                    "source_refs": claim.source_refs,
                    "sources": [
                        {"ref": ref, "resolved": store.resolve_source(conn, ref)}
                        for ref in claim.source_refs
                    ],
                }
                for claim in section.claims
            ],
        }
        draft_ids.append(
            create_draft(conn, f"stmt-{section.section}", payload, provenance)
        )
    for step in spent:
        record_agent_step(conn, model, step.usage, step.cost_nok, draft_id=draft_ids[0])
    return draft_ids, result
