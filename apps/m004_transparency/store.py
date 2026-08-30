"""App-004 data: synthetic supplier portfolio with planted red flags.

The portfolio is the ground truth for the risk engine and for every source
ref a statement claim cites — a ref that does not resolve against these
tables rejects the claim. All suppliers, relations and documents are
fictional.

Author: Leif Naess
"""

import random
import re
from collections import Counter
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

import psycopg

_DDL = """
CREATE TABLE IF NOT EXISTS portfolio_suppliers (
    supplier_id    text PRIMARY KEY,
    name           text NOT NULL,
    country        text NOT NULL,
    sector         text NOT NULL,
    tier           integer NOT NULL CHECK (tier IN (1, 2)),
    certifications text[] NOT NULL DEFAULT '{}',
    spend_nok      numeric(14, 2) NOT NULL,
    last_audit     date
);

CREATE TABLE IF NOT EXISTS supplier_relations (
    relation_id text PRIMARY KEY,
    parent_id   text NOT NULL REFERENCES portfolio_suppliers (supplier_id),
    child_id    text NOT NULL REFERENCES portfolio_suppliers (supplier_id),
    component   text NOT NULL
);

CREATE TABLE IF NOT EXISTS supplier_documents (
    doc_id      text PRIMARY KEY,
    supplier_id text NOT NULL REFERENCES portfolio_suppliers (supplier_id),
    kind        text NOT NULL
                CHECK (kind IN ('audit_report', 'media_report', 'self_assessment')),
    title       text NOT NULL,
    body        text NOT NULL,
    published   date NOT NULL
);
"""

# Hand-planted rows the demo narrates. Fictional names only.
# (id, name, country, sector, tier, certs, spend, last_audit)
_PLANTED: list[tuple[str, str, str, str, int, list[str], str, date | None]] = [
    (
        "port-elektro",
        "Elektrokomponent Norge AS",
        "NO",
        "electronics assembly",
        1,
        ["ISO9001", "amfori BSCI"],
        "8400000",
        date(2026, 1, 15),
    ),
    (
        "port-textil",
        "Dhaka Garment Works Ltd",
        "BD",
        "textiles",
        1,
        [],
        "5200000",
        None,
    ),
    (
        "port-agri",
        "Cerrado Agro Exportadora SA",
        "BR",
        "agriculture",
        1,
        ["GlobalG.A.P.", "SA8000"],
        "3100000",
        date(2025, 9, 10),
    ),
    (
        "port-weld",
        "Wisła Steelworks Sp. z o.o.",
        "PL",
        "metal fabrication",
        1,
        ["ISO9001", "ISO14001"],
        "6700000",
        date(2024, 3, 20),
    ),
    (
        "port-jylland",
        "Jysk Komponentfabrik A/S",
        "DK",
        "machining",
        1,
        ["ISO9001", "Sedex SMETA"],
        "2900000",
        date(2026, 4, 2),
    ),
    (
        "port-kobolt",
        "Katanga Mineral Processing SARL",
        "CD",
        "mineral processing",
        2,
        [],
        "0",
        None,
    ),
]

_RELATIONS: list[tuple[str, str, str, str]] = [
    ("rel-elektro-kobolt", "port-elektro", "port-kobolt", "cobalt cathode material"),
]

_DOCUMENTS: list[tuple[str, str, str, str, str, date]] = [
    (
        "doc-media-agri",
        "port-agri",
        "media_report",
        "Regional press reports labour-rights allegations at Cerrado plantations",
        (
            "A regional newspaper alleges seasonal workers at Cerrado Agro "
            "plantations were subject to withheld wages and forced overtime "
            "during the 2025 harvest. The company disputes the report."
        ),
        date(2026, 2, 11),
    ),
    (
        "doc-audit-jylland",
        "port-jylland",
        "audit_report",
        "Third-party social audit 2026 — no non-conformities",
        (
            "Sedex SMETA 4-pillar audit conducted on site. No non-conformities "
            "in labour, health & safety, environment or business ethics."
        ),
        date(2026, 4, 2),
    ),
    (
        "doc-audit-elektro",
        "port-elektro",
        "audit_report",
        "amfori BSCI audit 2026 — overall rating B",
        (
            "Full audit at the Drammen assembly site. Overall rating B; minor "
            "findings on overtime recording, corrective plan agreed."
        ),
        date(2026, 1, 15),
    ),
]

_GEN_COUNTRIES = ["NO", "SE", "DK", "FI", "DE", "NL", "EE", "LT", "PL", "CZ"]
_GEN_SECTORS = [
    "machining",
    "plastics moulding",
    "logistics",
    "packaging",
    "electrical equipment",
    "metal fabrication",
    "surface treatment",
]
_GEN_SOCIAL_CERTS = ["Sedex SMETA", "amfori BSCI", "SA8000"]

_REF_RE = re.compile(r"^(supplier|relation|doc|portfolio):([A-Za-z0-9_-]+)$")


@dataclass(frozen=True)
class PortfolioSupplier:
    """One portfolio row."""

    supplier_id: str
    name: str
    country: str
    sector: str
    tier: int
    certifications: list[str]
    spend_nok: Decimal
    last_audit: date | None


@dataclass(frozen=True)
class Relation:
    """A tier-1 → tier-2 sourcing link."""

    relation_id: str
    parent_id: str
    child_id: str
    component: str


@dataclass(frozen=True)
class SupplierDocument:
    """A source document attached to a supplier."""

    doc_id: str
    supplier_id: str
    kind: str
    title: str
    body: str
    published: date


def init_app_schema(conn: psycopg.Connection) -> None:
    """Create app-004 tables; idempotent.

    Author: Leif Naess
    """
    with conn.cursor() as cur:
        cur.execute(_DDL)
    conn.commit()


def seed_portfolio(conn: psycopg.Connection, seed: int = 2026) -> int:
    """Insert the synthetic portfolio, deterministically.

    Six planted suppliers carry the demo's red flags (and one clean
    control); 74 generated suppliers are deliberately clean background so
    the engine's precision is testable against the plants alone.

    Args:
        conn: Open connection; committed on success.
        seed: RNG seed for the generated background suppliers.

    Returns:
        Number of suppliers inserted.

    Author: Leif Naess
    """
    rng = random.Random(seed)
    as_of = date(2026, 6, 30)
    suppliers: list[tuple[str, str, str, str, int, list[str], str, date | None]] = list(
        _PLANTED
    )
    for i in range(70):
        certs = ["ISO9001"]
        if rng.random() < 0.8:
            certs.append(rng.choice(_GEN_SOCIAL_CERTS))
        suppliers.append(
            (
                f"port-gen-{i:02d}",
                f"Component Partner {i:02d}",
                rng.choice(_GEN_COUNTRIES),
                rng.choice(_GEN_SECTORS),
                1,
                certs,
                str(round(rng.uniform(200_000, 9_000_000), 2)),
                as_of - timedelta(days=rng.randint(30, 700)),
            )
        )
    relations: list[tuple[str, str, str, str]] = list(_RELATIONS)
    for i in range(4):
        suppliers.append(
            (
                f"port-t2-{i:02d}",
                f"Subsupplier {i:02d} OY",
                rng.choice(_GEN_COUNTRIES),
                rng.choice(_GEN_SECTORS),
                2,
                ["ISO9001"],
                "0",
                as_of - timedelta(days=rng.randint(30, 700)),
            )
        )
        relations.append(
            (f"rel-gen-{i:02d}", f"port-gen-{i:02d}", f"port-t2-{i:02d}", "castings")
        )
    with conn.cursor() as cur:
        cur.executemany(
            "INSERT INTO portfolio_suppliers (supplier_id, name, country, "
            "sector, tier, certifications, spend_nok, last_audit) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
            suppliers,
        )
        cur.executemany(
            "INSERT INTO supplier_relations (relation_id, parent_id, child_id, "
            "component) VALUES (%s, %s, %s, %s)",
            relations,
        )
        cur.executemany(
            "INSERT INTO supplier_documents (doc_id, supplier_id, kind, title, "
            "body, published) VALUES (%s, %s, %s, %s, %s, %s)",
            _DOCUMENTS,
        )
    conn.commit()
    return len(suppliers)


def _supplier_from_row(row: tuple) -> PortfolioSupplier:  # type: ignore[type-arg]
    sid, name, country, sector, tier, certs, spend, last_audit = row
    return PortfolioSupplier(
        supplier_id=sid,
        name=name,
        country=country,
        sector=sector,
        tier=int(tier),
        certifications=list(certs),
        spend_nok=Decimal(spend),
        last_audit=last_audit,
    )


_SUPPLIER_COLS = (
    "supplier_id, name, country, sector, tier, certifications, spend_nok, last_audit"
)


def list_suppliers(conn: psycopg.Connection) -> list[PortfolioSupplier]:
    """All portfolio rows, ordered by supplier_id.

    Author: Leif Naess
    """
    with conn.cursor() as cur:
        cur.execute(
            f"SELECT {_SUPPLIER_COLS} FROM portfolio_suppliers ORDER BY supplier_id"
        )
        return [_supplier_from_row(row) for row in cur.fetchall()]


def get_supplier(
    conn: psycopg.Connection, supplier_id: str
) -> PortfolioSupplier | None:
    """One portfolio row, or None when the supplier is not in the portfolio —
    silent-ok: `resolve_source` turns a missing row into a rejected claim,
    loudly.

    Author: Leif Naess
    """
    with conn.cursor() as cur:
        cur.execute(
            f"SELECT {_SUPPLIER_COLS} FROM portfolio_suppliers WHERE supplier_id = %s",
            (supplier_id,),
        )
        row = cur.fetchone()
    return None if row is None else _supplier_from_row(row)


def list_relations(conn: psycopg.Connection) -> list[Relation]:
    """All sourcing relations, ordered by relation_id.

    Author: Leif Naess
    """
    with conn.cursor() as cur:
        cur.execute(
            "SELECT relation_id, parent_id, child_id, component "
            "FROM supplier_relations ORDER BY relation_id"
        )
        return [Relation(*row) for row in cur.fetchall()]


def list_documents(conn: psycopg.Connection) -> list[SupplierDocument]:
    """All supplier documents, ordered by doc_id.

    Author: Leif Naess
    """
    with conn.cursor() as cur:
        cur.execute(
            "SELECT doc_id, supplier_id, kind, title, body, published "
            "FROM supplier_documents ORDER BY doc_id"
        )
        return [SupplierDocument(*row) for row in cur.fetchall()]


def resolve_source(conn: psycopg.Connection, ref: str) -> str | None:
    """Resolve a `supplier:`/`relation:`/`doc:` ref to readable evidence.

    Returns None for a malformed or unknown ref — the claim validator turns
    that into a rejection; it is never rendered as an empty source.

    Author: Leif Naess
    """
    match = _REF_RE.match(ref)
    if match is None:
        return None
    kind, key = match.groups()
    if kind == "portfolio":
        # Live regression: aggregate claims had no citable source, so the
        # model cited real-but-irrelevant supplier rows. Portfolio-level
        # facts resolve to the computed aggregates themselves.
        if key != "summary":
            return None
        suppliers = list_suppliers(conn)
        tiers = Counter(s.tier for s in suppliers)
        countries = Counter(s.country for s in suppliers)
        sectors = Counter(s.sector for s in suppliers)
        return (
            f"Portfolio summary: {len(suppliers)} suppliers, "
            f"{tiers[1]} tier-1 and {tiers[2]} tier-2, across "
            f"{len(countries)} countries ("
            + ", ".join(f"{c}×{n}" for c, n in countries.most_common())
            + f") and {len(sectors)} sectors ("
            + ", ".join(f"{s}×{n}" for s, n in sectors.most_common())
            + ")"
        )
    if kind == "supplier":
        supplier = get_supplier(conn, key)
        if supplier is None:
            return None
        audited = (
            supplier.last_audit.isoformat() if supplier.last_audit else "never audited"
        )
        return (
            f"Supplier {supplier.name} ({supplier.supplier_id}): "
            f"{supplier.country}, {supplier.sector}, tier {supplier.tier}, "
            f"certifications: {', '.join(supplier.certifications) or 'none'}, "
            f"annual spend {supplier.spend_nok} NOK, last audit {audited}"
        )
    if kind == "relation":
        with conn.cursor() as cur:
            cur.execute(
                "SELECT r.relation_id, p.name, r.component, c.name, r.child_id "
                "FROM supplier_relations r "
                "JOIN portfolio_suppliers p ON p.supplier_id = r.parent_id "
                "JOIN portfolio_suppliers c ON c.supplier_id = r.child_id "
                "WHERE r.relation_id = %s",
                (key,),
            )
            row = cur.fetchone()
        if row is None:
            return None
        rid, parent_name, component, child_name, child_id = row
        return (
            f"Relation {rid}: {parent_name} sources {component} "
            f"from {child_name} ({child_id})"
        )
    with conn.cursor() as cur:
        cur.execute(
            "SELECT kind, title, published, body FROM supplier_documents "
            "WHERE doc_id = %s",
            (key,),
        )
        row = cur.fetchone()
    if row is None:
        return None
    doc_kind, title, published, body = row
    return f"{doc_kind} '{title}' ({published}): {body}"
