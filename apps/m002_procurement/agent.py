"""App-002 agent wiring: sourcing tools, prompts, and the shortage entry point.

Author: Leif Naess
"""

import logging
import uuid
from dataclasses import asdict, dataclass
from decimal import Decimal
from typing import Any

import psycopg

from apps.m002_procurement import store
from apps.m002_procurement.gate import check_bid
from apps.m002_procurement.schemas import SourcingProposal
from chassis.agentio import MalformedAgentOutput
from chassis.agentloop import AgentLoop, AgentResult, LLMClient, ToolDef
from chassis.audit import create_draft, record_agent_step, record_rejected_run
from chassis.costs import CostMeter

logger = logging.getLogger(__name__)

DEFAULT_MODEL = "claude-sonnet-5"

SYSTEM_PROMPT = (
    "You are a procurement assistant sourcing an urgent material shortage. "
    "Use the tools to read the hard constraints for the commodity and to "
    "search the approved supplier registry (prices, lead times, "
    "certifications, ESG status). Draft a personalised outreach email per "
    "candidate and submit one ranked proposal via submit_draft. Rank by "
    "total value, not price alone. Always include the cheapest available "
    "offer in the ranking even when you expect it to violate constraints — "
    "the buyer must see why the gate excludes it. "
    "Do not claim any bid is compliant — a "
    "deterministic gate decides admissibility after you submit, and the "
    "purchasing manager decides dispatch. Emails are drafts; nothing is sent."
)


@dataclass(frozen=True)
class Shortage:
    """The trigger: a commodity short of stock."""

    shortage_id: str
    commodity: str
    quantity: int
    needed_by_days: int


def build_tools(conn: psycopg.Connection) -> list[ToolDef]:
    """Construct the app tools bound to a DB connection.

    Author: Leif Naess
    """

    def search_suppliers_tool(tool_input: dict[str, Any]) -> str:
        commodity = str(tool_input["commodity"])
        suppliers = store.search_suppliers(conn, commodity)
        if not suppliers:
            return f"no registered suppliers for {commodity}"
        return "\n".join(
            f"{s.supplier_id} | {s.name} | {s.country} | "
            f"{s.unit_price_nok} NOK/unit | {s.lead_time_days} d lead | "
            f"certs: {', '.join(s.certifications) or 'none'} | esg: {s.esg_status}"
            for s in suppliers
        )

    def get_constraints_tool(tool_input: dict[str, Any]) -> str:
        c = store.get_constraints(conn, str(tool_input["commodity"]))
        return (
            f"{c.commodity}: max unit price {c.max_unit_price_nok} NOK; "
            f"max lead time {c.max_lead_time_days} d; required certification "
            f"{c.required_certification}; ESG verified required: "
            f"{'yes' if c.esg_verified_required else 'no'}"
        )

    return [
        ToolDef(
            name="search_suppliers",
            description="Approved supplier registry for a commodity, cheapest first.",
            input_schema={
                "type": "object",
                "properties": {"commodity": {"type": "string"}},
                "required": ["commodity"],
            },
            fn=search_suppliers_tool,
        ),
        ToolDef(
            name="get_constraints",
            description="Hard procurement constraints for a commodity.",
            input_schema={
                "type": "object",
                "properties": {"commodity": {"type": "string"}},
                "required": ["commodity"],
            },
            fn=get_constraints_tool,
        ),
    ]


def source_shortage(
    conn: psycopg.Connection,
    client: LLMClient,
    meter: CostMeter,
    shortage: Shortage,
    model: str = DEFAULT_MODEL,
) -> tuple[uuid.UUID, AgentResult[SourcingProposal]]:
    """Run the sourcing agent on a shortage and persist the outcome.

    The draft payload carries the agent's ranked proposal plus, per bid, the
    code-computed gate verdict, and `selected_supplier_id` — the first bid in
    the agent's ranking that PASSES the gate (None when none passes). A
    malformed submission is audited ('agent_output_rejected') and re-raised.

    Args:
        conn: Open connection.
        client: Anthropic client (or fake).
        meter: Session cost meter.
        shortage: The shortage that fired.
        model: Claude model ID.

    Returns:
        The new draft's ID and the full agent result.

    Raises:
        MalformedAgentOutput: If the model's submission fails validation.
        AgentLoopError: On refusal, protocol breach, or iteration limit.

    Author: Leif Naess
    """
    loop: AgentLoop[SourcingProposal] = AgentLoop(
        client=client,
        model=model,
        meter=meter,
        tools=build_tools(conn),
        output_schema=SourcingProposal,
        system_prompt=SYSTEM_PROMPT,
    )
    prompt = (
        f"Shortage: {shortage.quantity} units of {shortage.commodity} needed "
        f"within {shortage.needed_by_days} days. Source candidate suppliers "
        "and submit a ranked proposal with a drafted outreach email each."
    )
    try:
        result = loop.run(prompt)
        if result.draft.commodity != shortage.commodity:
            raise MalformedAgentOutput(
                f"proposal commodity {result.draft.commodity!r} does not match "
                f"shortage commodity {shortage.commodity!r}"
            )
    except MalformedAgentOutput as exc:
        logger.exception("sourcing proposal rejected for %s", shortage.commodity)
        record_rejected_run(conn, shortage.commodity, str(exc), model, loop.last_steps)
        raise

    bids: list[dict[str, Any]] = []
    selected: str | None = None
    for bid in result.draft.ranked_bids:
        verdict = check_bid(
            conn,
            result.draft.commodity,
            bid.supplier_id,
            Decimal(str(bid.offered_unit_price_nok)),
            bid.lead_time_days,
        )
        if verdict.passed and selected is None:
            selected = bid.supplier_id
        bids.append(
            {
                **bid.model_dump(mode="json"),
                "gate_verdict": {"passed": verdict.passed, "reasons": verdict.reasons},
            }
        )
    payload: dict[str, Any] = {
        "shortage_id": shortage.shortage_id,
        "commodity": result.draft.commodity,
        "quantity": shortage.quantity,
        "needed_by_days": shortage.needed_by_days,
        "bids": bids,
        "selected_supplier_id": selected,
    }
    draft_id = create_draft(
        conn, shortage.commodity, payload, provenance=asdict(result.provenance)
    )
    for step in result.steps:
        record_agent_step(conn, model, step.usage, step.cost_nok, draft_id=draft_id)
    return draft_id, result
