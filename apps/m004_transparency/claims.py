"""App-004 statement validation: no claim without resolvable evidence.

Two rejections, both structural: a source ref that resolves to nothing
anywhere in the statement, and a flagged supplier none of whose evidence is
cited in the risk_findings section. A rejected statement is never rendered.

Author: Leif Naess
"""

import psycopg

from apps.m004_transparency import store
from apps.m004_transparency.risk import RiskSignal
from apps.m004_transparency.schemas import DueDiligenceStatement


class StatementValidationError(Exception):
    """Base class for statement rejections."""


class UnresolvableSourceError(StatementValidationError):
    """A claim cites a source ref that resolves to nothing."""

    def __init__(self, refs: list[str]) -> None:
        self.refs = refs
        super().__init__(
            "claims cite source refs that resolve to nothing: " + ", ".join(refs)
        )


class MissingFindingError(StatementValidationError):
    """risk_findings cites no evidence for a flagged supplier."""

    def __init__(self, supplier_ids: list[str]) -> None:
        self.supplier_ids = supplier_ids
        super().__init__(
            "risk_findings cites no evidence for flagged suppliers: "
            + ", ".join(supplier_ids)
        )


def validate_statement(
    conn: psycopg.Connection,
    statement: DueDiligenceStatement,
    signals: list[RiskSignal],
) -> None:
    """Reject orphan refs and uncovered flagged suppliers.

    Args:
        conn: Open connection, for ref resolution.
        statement: The schema-valid statement to check.
        signals: The engine's signals; every flagged supplier must have at
            least one of its evidence refs cited in risk_findings.

    Raises:
        UnresolvableSourceError: If any cited ref resolves to nothing.
        MissingFindingError: If a flagged supplier's evidence is uncited.

    Author: Leif Naess
    """
    bad: list[str] = []
    for section in statement.sections:
        for claim in section.claims:
            for ref in claim.source_refs:
                if store.resolve_source(conn, ref) is None and ref not in bad:
                    bad.append(ref)
    if bad:
        raise UnresolvableSourceError(bad)

    findings_refs = {
        ref
        for section in statement.sections
        if section.section == "risk_findings"
        for claim in section.claims
        for ref in claim.source_refs
    }
    evidence_by_supplier: dict[str, set[str]] = {}
    for sig in signals:
        evidence_by_supplier.setdefault(sig.supplier_id, set()).update(sig.source_refs)
    missing = sorted(
        sid for sid, refs in evidence_by_supplier.items() if not refs & findings_refs
    )
    if missing:
        raise MissingFindingError(missing)
