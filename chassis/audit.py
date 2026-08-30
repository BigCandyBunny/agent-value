"""Draft lifecycle and audit trail: every state change goes through here.

The HITL gate invariant lives in this module — a draft's status changes only
inside `record_decision`, in the same transaction as its decision row and
audit row.

Author: Leif Naess
"""

import json
import uuid
from decimal import Decimal
from typing import TYPE_CHECKING, Literal, get_args

import psycopg

from chassis.costs import TokenUsage

if TYPE_CHECKING:
    from chassis.agentloop import StepCost

DecisionAction = Literal["approved", "rejected"]


class DraftNotFoundError(Exception):
    """Raised when a decision references a draft that does not exist."""


class AlreadyDecidedError(Exception):
    """Raised when a second decision targets an already-decided draft."""


def create_draft(
    conn: psycopg.Connection,
    subject_id: str,
    payload: dict[str, object],
    provenance: dict[str, object] | None = None,
) -> uuid.UUID:
    """Insert a new draft in status 'pending' and write its audit row.

    Args:
        conn: Open connection; committed on success.
        subject_id: What the draft is about — an asset ID, a commodity code,
            whatever the app's domain names its subjects.
        payload: Schema-validated draft content (validate before calling).
        provenance: Prompts and tool traffic that produced the draft.

    Returns:
        The new draft's ID.

    Author: Leif Naess
    """
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO drafts (subject_id, payload, provenance) "
            "VALUES (%s, %s, %s) RETURNING draft_id",
            (subject_id, json.dumps(payload), json.dumps(provenance or {})),
        )
        row = cur.fetchone()
        if row is None:
            raise RuntimeError("INSERT ... RETURNING produced no row")
        draft_id: uuid.UUID = row[0]
        cur.execute(
            "INSERT INTO audit_log (event_type, ref_id, detail) VALUES (%s, %s, %s)",
            ("draft_created", str(draft_id), json.dumps({"subject_id": subject_id})),
        )
    conn.commit()
    return draft_id


def record_decision(
    conn: psycopg.Connection, draft_id: uuid.UUID, action: DecisionAction, actor: str
) -> None:
    """Apply a human decision to a pending draft, atomically.

    Inserts the decision row, flips the draft's status, and writes the audit
    row in one transaction.

    Args:
        conn: Open connection; committed on success.
        draft_id: Draft being decided.
        action: 'approved' or 'rejected'.
        actor: Human who decided.

    Raises:
        DraftNotFoundError: If the draft does not exist.
        AlreadyDecidedError: If the draft is no longer pending.
        ValueError: If action is not a valid decision.

    Author: Leif Naess
    """
    if action not in get_args(DecisionAction):
        raise ValueError(f"invalid decision action {action!r}")
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT status FROM drafts WHERE draft_id = %s FOR UPDATE",
                (draft_id,),
            )
            row = cur.fetchone()
            if row is None:
                raise DraftNotFoundError(f"no draft {draft_id}")
            if row[0] != "pending":
                raise AlreadyDecidedError(f"draft {draft_id} is already {row[0]}")
            cur.execute(
                "INSERT INTO decisions (draft_id, action, actor) VALUES (%s, %s, %s)",
                (draft_id, action, actor),
            )
            cur.execute(
                "UPDATE drafts SET status = %s WHERE draft_id = %s",
                (action, draft_id),
            )
            cur.execute(
                "INSERT INTO audit_log (event_type, ref_id, detail) "
                "VALUES (%s, %s, %s)",
                (
                    "decision",
                    str(draft_id),
                    json.dumps({"action": action, "actor": actor}),
                ),
            )
    except Exception:
        conn.rollback()
        raise
    conn.commit()


def record_rejected_run(
    conn: psycopg.Connection,
    ref_id: str,
    error: str,
    model: str,
    steps: list["StepCost"],
) -> None:
    """Audit a run whose submission failed validation, and log its cost.

    The rejected payload itself is never stored or rendered — only the error
    text. The API calls still cost money, so every step is recorded.

    Args:
        conn: Open connection; committed on success.
        ref_id: What the failed run was about (asset ID, commodity, …).
        error: Validation error text (truncated).
        model: Claude model ID used.
        steps: Per-call usage and cost from the failed loop.

    Author: Leif Naess
    """
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO audit_log (event_type, ref_id, detail) VALUES (%s, %s, %s)",
            ("agent_output_rejected", ref_id, json.dumps({"error": error[:500]})),
        )
    conn.commit()
    for step in steps:
        record_agent_step(conn, model, step.usage, step.cost_nok, draft_id=None)


def record_agent_step(
    conn: psycopg.Connection,
    model: str,
    usage: TokenUsage,
    cost_nok: Decimal,
    draft_id: uuid.UUID | None = None,
) -> int:
    """Log one agent API call with its token usage and cost.

    Args:
        conn: Open connection; committed on success.
        model: Claude model ID used.
        usage: Token counts from the response.
        cost_nok: Cost as computed by the cost meter.
        draft_id: Draft this step produced, when there is one.

    Returns:
        The step row's ID.

    Author: Leif Naess
    """
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO agent_steps (draft_id, model, input_tokens, output_tokens, "
            "cache_read_tokens, cost_nok) VALUES (%s, %s, %s, %s, %s, %s) "
            "RETURNING id",
            (
                draft_id,
                model,
                usage.input_tokens,
                usage.output_tokens,
                usage.cache_read_input_tokens,
                cost_nok,
            ),
        )
        row = cur.fetchone()
        if row is None:
            raise RuntimeError("INSERT ... RETURNING produced no row")
        step_id = int(row[0])
        cur.execute(
            "INSERT INTO audit_log (event_type, ref_id, detail) VALUES (%s, %s, %s)",
            (
                "agent_step",
                str(step_id),
                json.dumps({"model": model, "cost_nok": str(cost_nok)}),
            ),
        )
    conn.commit()
    return step_id
