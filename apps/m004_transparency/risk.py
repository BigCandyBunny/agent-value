"""App-004 deterministic risk-signal engine.

The agent never decides what is risky. Every signal is a rule firing on
portfolio rows, carries the source refs that prove it, and is reproducible —
recall on the planted red flags is a test, not a hope. Risk lists here are
synthetic demo parameters, not a legal assessment.

Author: Leif Naess
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

import psycopg

from apps.m004_transparency import store

# Fixed evaluation date: signals must not depend on when the demo runs.
AS_OF = date(2026, 6, 30)
AUDIT_STALE_DAYS = 730
MATERIALITY_SPEND_NOK = Decimal(1_000_000)

HIGH_RISK_COUNTRIES = frozenset({"BD", "CD", "MM", "BR", "TR", "IN", "CN"})
HIGH_RISK_SECTORS = frozenset(
    {
        "textiles",
        "mineral processing",
        "agriculture",
        "electronics assembly",
        "shipbreaking",
    }
)
RECOGNIZED_SOCIAL_CERTS = frozenset({"SA8000", "amfori BSCI", "Sedex SMETA"})

_WEIGHTS = {
    "adverse-media": 4,
    "high-risk-geography": 3,
    "tier2-exposure": 3,
    "uncertified-high-risk-sector": 2,
    "stale-or-missing-audit": 2,
}


@dataclass(frozen=True)
class RiskSignal:
    """One rule firing on one supplier, with its evidence refs."""

    code: str
    supplier_id: str
    reason: str
    source_refs: tuple[str, ...]
    weight: int


@dataclass(frozen=True)
class SupplierRisk:
    """A supplier's aggregate risk position."""

    supplier_id: str
    name: str
    score: int
    signals: tuple[RiskSignal, ...]


def _signal(code: str, supplier_id: str, reason: str, *refs: str) -> RiskSignal:
    return RiskSignal(
        code=code,
        supplier_id=supplier_id,
        reason=reason,
        source_refs=refs,
        weight=_WEIGHTS[code],
    )


def detect_signals(conn: psycopg.Connection) -> list[RiskSignal]:
    """Run every rule over the portfolio.

    Author: Leif Naess
    """
    suppliers = store.list_suppliers(conn)
    by_id = {s.supplier_id: s for s in suppliers}
    signals: list[RiskSignal] = []
    for s in suppliers:
        ref = f"supplier:{s.supplier_id}"
        if s.country in HIGH_RISK_COUNTRIES and s.sector in HIGH_RISK_SECTORS:
            signals.append(
                _signal(
                    "high-risk-geography",
                    s.supplier_id,
                    f"{s.name} operates in a high-risk sector ({s.sector}) "
                    f"in a high-risk geography ({s.country}).",
                    ref,
                )
            )
        if s.sector in HIGH_RISK_SECTORS and not (
            set(s.certifications) & RECOGNIZED_SOCIAL_CERTS
        ):
            signals.append(
                _signal(
                    "uncertified-high-risk-sector",
                    s.supplier_id,
                    f"{s.name} works in {s.sector} without a recognised "
                    "social certification.",
                    ref,
                )
            )
        stale = s.last_audit is None or (AS_OF - s.last_audit).days > AUDIT_STALE_DAYS
        if stale and s.spend_nok > MATERIALITY_SPEND_NOK:
            audited = s.last_audit.isoformat() if s.last_audit else "never"
            signals.append(
                _signal(
                    "stale-or-missing-audit",
                    s.supplier_id,
                    f"{s.name} carries {s.spend_nok} NOK annual spend but was "
                    f"last audited: {audited}.",
                    ref,
                )
            )
    for doc in store.list_documents(conn):
        if doc.kind == "media_report":
            subject = by_id[doc.supplier_id]
            signals.append(
                _signal(
                    "adverse-media",
                    doc.supplier_id,
                    f"Adverse media coverage of {subject.name}: "
                    f"{doc.title} ({doc.published}).",
                    f"doc:{doc.doc_id}",
                )
            )
    for rel in store.list_relations(conn):
        child = by_id[rel.child_id]
        if child.country in HIGH_RISK_COUNTRIES and child.sector in HIGH_RISK_SECTORS:
            parent = by_id[rel.parent_id]
            signals.append(
                _signal(
                    "tier2-exposure",
                    rel.parent_id,
                    f"{parent.name} sources {rel.component} from tier-2 "
                    f"supplier {child.name} in {child.country}.",
                    f"relation:{rel.relation_id}",
                    f"supplier:{child.supplier_id}",
                )
            )
    return signals


def rank_suppliers(conn: psycopg.Connection) -> list[SupplierRisk]:
    """Risk ranking, highest score first; suppliers without signals excluded.

    Author: Leif Naess
    """
    suppliers = {s.supplier_id: s for s in store.list_suppliers(conn)}
    grouped: dict[str, list[RiskSignal]] = {}
    for sig in detect_signals(conn):
        grouped.setdefault(sig.supplier_id, []).append(sig)
    ranking = [
        SupplierRisk(
            supplier_id=sid,
            name=suppliers[sid].name,
            score=sum(s.weight for s in sigs),
            signals=tuple(sigs),
        )
        for sid, sigs in grouped.items()
    ]
    return sorted(ranking, key=lambda r: (-r.score, r.supplier_id))
