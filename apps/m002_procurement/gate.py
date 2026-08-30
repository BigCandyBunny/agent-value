"""The imperative shell: deterministic bid admissibility against Postgres.

The agent ranks; this module decides admissibility. Verdicts are computed
from the registry row and the constraints table — never from agent claims.

Author: Leif Naess
"""

from dataclasses import dataclass
from decimal import Decimal

import psycopg

from apps.m002_procurement.store import get_constraints, get_supplier


class GateViolationError(Exception):
    """Raised when an acceptance is attempted for a bid that fails the gate."""


@dataclass(frozen=True)
class GateVerdict:
    """Outcome of the deterministic check for one bid."""

    passed: bool
    reasons: list[str]


def check_bid(
    conn: psycopg.Connection,
    commodity: str,
    supplier_id: str,
    unit_price_nok: Decimal,
    lead_time_days: int,
) -> GateVerdict:
    """Check one bid against constraints and the supplier registry.

    Args:
        conn: Open connection.
        commodity: Commodity being sourced.
        supplier_id: Bidding supplier (must be in the registry).
        unit_price_nok: Offered unit price.
        lead_time_days: Offered lead time.

    Returns:
        The verdict; `reasons` is empty exactly when `passed` is True.

    Raises:
        MissingConstraintsError: If the commodity has no constraints row.

    Author: Leif Naess
    """
    constraints = get_constraints(conn, commodity)
    supplier = get_supplier(conn, supplier_id)
    if supplier is None:
        return GateVerdict(
            passed=False,
            reasons=[f"supplier {supplier_id!r} is not in the approved registry"],
        )
    reasons: list[str] = []
    if unit_price_nok > constraints.max_unit_price_nok:
        reasons.append(
            f"price {unit_price_nok} NOK exceeds max "
            f"{constraints.max_unit_price_nok} NOK"
        )
    if lead_time_days > constraints.max_lead_time_days:
        reasons.append(
            f"lead time {lead_time_days} d exceeds max "
            f"{constraints.max_lead_time_days} d"
        )
    if constraints.required_certification not in supplier.certifications:
        reasons.append(
            f"missing required certification {constraints.required_certification}"
        )
    if constraints.esg_verified_required and supplier.esg_status != "verified":
        reasons.append(
            f"ESG status {supplier.esg_status!r} is not 'verified' "
            "(transparency due diligence)"
        )
    return GateVerdict(passed=not reasons, reasons=reasons)


def assert_acceptable(
    conn: psycopg.Connection,
    commodity: str,
    supplier_id: str,
    unit_price_nok: Decimal,
    lead_time_days: int,
) -> None:
    """Raise unless the bid passes the gate — the accept path calls this.

    Raises:
        GateViolationError: If the verdict fails, with the reasons.
        MissingConstraintsError: If the commodity has no constraints row.

    Author: Leif Naess
    """
    verdict = check_bid(conn, commodity, supplier_id, unit_price_nok, lead_time_days)
    if not verdict.passed:
        raise GateViolationError(
            f"bid from {supplier_id} fails the gate: {'; '.join(verdict.reasons)}"
        )
