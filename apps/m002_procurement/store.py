"""App-002 data: synthetic supplier registry and procurement constraints.

The registry is the ground truth the gate reads — the agent can describe a
supplier, but admissibility is always checked against these rows, never
against the agent's claims. All suppliers are fictional.

Author: Leif Naess
"""

import random
from dataclasses import dataclass
from decimal import Decimal

import psycopg

_DDL = """
CREATE TABLE IF NOT EXISTS suppliers (
    supplier_id     text PRIMARY KEY,
    name            text NOT NULL,
    country         text NOT NULL,
    commodity       text NOT NULL,
    unit_price_nok  numeric(12, 2) NOT NULL,
    lead_time_days  integer NOT NULL,
    certifications  text[] NOT NULL DEFAULT '{}',
    esg_status      text NOT NULL
                    CHECK (esg_status IN ('verified', 'flagged', 'unknown')),
    contact_email   text NOT NULL
);

CREATE TABLE IF NOT EXISTS procurement_constraints (
    commodity               text PRIMARY KEY,
    max_unit_price_nok      numeric(12, 2) NOT NULL,
    max_lead_time_days      integer NOT NULL,
    required_certification  text NOT NULL,
    esg_verified_required   boolean NOT NULL
);

CREATE TABLE IF NOT EXISTS shortages (
    shortage_id     text PRIMARY KEY,
    commodity       text NOT NULL,
    quantity        integer NOT NULL CHECK (quantity > 0),
    needed_by_days  integer NOT NULL,
    status          text NOT NULL DEFAULT 'open'
                    CHECK (status IN ('open', 'sourcing', 'resolved'))
);
"""

_SHORTAGES: list[tuple[str, str, int, int, str]] = [
    ("short-001", "SKF-6205", 24, 14, "open"),
    ("short-002", "GR-LC-400", 40, 30, "open"),
    ("short-003", "JC-CS-40", 2, 21, "resolved"),
]

# Hand-planted suppliers the demo narrates. Fictional names only.
_PLANTED: list[tuple[str, str, str, str, str, int, list[str], str]] = [
    (
        "sup-nordisk",
        "Nordisk Lagerteknikk AS",
        "NO",
        "SKF-6205",
        "620",
        8,
        ["ISO9001"],
        "verified",
    ),
    (
        "sup-qingdao",
        "Qingdao FastBearing Ltd",
        "CN",
        "SKF-6205",
        "310",
        12,
        ["ISO9001"],
        "flagged",
    ),
    (
        "sup-baltic",
        "Baltic Bearing OU",
        "EE",
        "SKF-6205",
        "540",
        21,
        ["ISO9001"],
        "verified",
    ),
    ("sup-rhein", "Rheinlager GmbH", "DE", "SKF-6205", "690", 6, [], "verified"),
    (
        "sup-svea",
        "Svea Industrilager AB",
        "SE",
        "SKF-6205",
        "720",
        5,
        ["ISO9001"],
        "verified",
    ),
    (
        "sup-unknown-esg",
        "Adria Kuglager d.o.o.",
        "HR",
        "SKF-6205",
        "700",
        10,
        ["ISO9001"],
        "unknown",
    ),
]

_GEN_COMMODITIES = ["SKF-6205", "JC-CS-40", "GR-LC-400"]
_GEN_COUNTRIES = ["NO", "SE", "DK", "FI", "DE", "PL", "NL", "CZ"]
_ESG = ["verified", "verified", "flagged", "unknown"]

_CONSTRAINTS: list[tuple[str, str, int, str, bool]] = [
    ("SKF-6205", "800", 14, "ISO9001", True),
    ("JC-CS-40", "2500", 21, "ISO9001", True),
    ("GR-LC-400", "300", 30, "ISO9001", False),
]


class MissingConstraintsError(Exception):
    """Raised when a commodity has no constraints row.

    No constraints must never mean "everything is allowed".
    """


@dataclass(frozen=True)
class Supplier:
    """One registry row."""

    supplier_id: str
    name: str
    country: str
    commodity: str
    unit_price_nok: Decimal
    lead_time_days: int
    certifications: list[str]
    esg_status: str
    contact_email: str


@dataclass(frozen=True)
class Constraints:
    """Hard procurement limits for one commodity."""

    commodity: str
    max_unit_price_nok: Decimal
    max_lead_time_days: int
    required_certification: str
    esg_verified_required: bool


def init_app_schema(conn: psycopg.Connection) -> None:
    """Create app-002 tables; idempotent.

    Author: Leif Naess
    """
    with conn.cursor() as cur:
        cur.execute(_DDL)
    conn.commit()


def seed_registry(conn: psycopg.Connection, seed: int = 2026) -> int:
    """Insert the synthetic supplier registry and constraints, deterministically.

    Args:
        conn: Open connection; committed on success.
        seed: RNG seed for the generated background suppliers.

    Returns:
        Number of suppliers inserted.

    Author: Leif Naess
    """
    rng = random.Random(seed)
    rows: list[tuple[str, str, str, str, str, int, list[str], str, str]] = [
        (
            sid,
            name,
            country,
            commodity,
            price,
            lead,
            certs,
            esg,
            f"rfq@{sid.replace('sup-', '')}.example",
        )
        for sid, name, country, commodity, price, lead, certs, esg in _PLANTED
    ]
    for i in range(45):
        commodity = _GEN_COMMODITIES[0] if i < 15 else _GEN_COMMODITIES[1 + i % 2]
        sid = f"sup-gen-{i:02d}"
        rows.append(
            (
                sid,
                f"Component Partner {i:02d}",
                rng.choice(_GEN_COUNTRIES),
                commodity,
                str(round(rng.uniform(600, 1400), 2)),
                rng.randint(5, 40),
                ["ISO9001"] if rng.random() < 0.7 else [],
                rng.choice(_ESG),
                f"rfq@{sid}.example",
            )
        )
    with conn.cursor() as cur:
        cur.executemany(
            "INSERT INTO suppliers (supplier_id, name, country, commodity, "
            "unit_price_nok, lead_time_days, certifications, esg_status, "
            "contact_email) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
            rows,
        )
        cur.executemany(
            "INSERT INTO procurement_constraints (commodity, max_unit_price_nok, "
            "max_lead_time_days, required_certification, esg_verified_required) "
            "VALUES (%s, %s, %s, %s, %s)",
            _CONSTRAINTS,
        )
    conn.commit()
    return len(rows)


def seed_shortages(conn: psycopg.Connection) -> int:
    """Insert the demo shortages.

    Author: Leif Naess
    """
    with conn.cursor() as cur:
        cur.executemany(
            "INSERT INTO shortages (shortage_id, commodity, quantity, "
            "needed_by_days, status) VALUES (%s, %s, %s, %s, %s)",
            _SHORTAGES,
        )
    conn.commit()
    return len(_SHORTAGES)


def _supplier_from_row(row: tuple) -> Supplier:  # type: ignore[type-arg]
    sid, name, country, commodity, price, lead, certs, esg, email = row
    return Supplier(
        supplier_id=sid,
        name=name,
        country=country,
        commodity=commodity,
        unit_price_nok=Decimal(price),
        lead_time_days=int(lead),
        certifications=list(certs),
        esg_status=esg,
        contact_email=email,
    )


_SUPPLIER_COLS = (
    "supplier_id, name, country, commodity, unit_price_nok, lead_time_days, "
    "certifications, esg_status, contact_email"
)


def search_suppliers(conn: psycopg.Connection, commodity: str) -> list[Supplier]:
    """All registry rows for a commodity, cheapest first.

    Author: Leif Naess
    """
    with conn.cursor() as cur:
        cur.execute(
            f"SELECT {_SUPPLIER_COLS} FROM suppliers WHERE commodity = %s "
            "ORDER BY unit_price_nok",
            (commodity,),
        )
        return [_supplier_from_row(row) for row in cur.fetchall()]


def get_supplier(conn: psycopg.Connection, supplier_id: str) -> Supplier | None:
    """One registry row, or None when the supplier is not registered —
    silent-ok: the gate turns a missing row into a failed verdict, loudly.

    Author: Leif Naess
    """
    with conn.cursor() as cur:
        cur.execute(
            f"SELECT {_SUPPLIER_COLS} FROM suppliers WHERE supplier_id = %s",
            (supplier_id,),
        )
        row = cur.fetchone()
    return None if row is None else _supplier_from_row(row)


def get_constraints(conn: psycopg.Connection, commodity: str) -> Constraints:
    """The constraints row for a commodity.

    Raises:
        MissingConstraintsError: If no row exists — absence of constraints
            must never read as permission.

    Author: Leif Naess
    """
    with conn.cursor() as cur:
        cur.execute(
            "SELECT commodity, max_unit_price_nok, max_lead_time_days, "
            "required_certification, esg_verified_required "
            "FROM procurement_constraints WHERE commodity = %s",
            (commodity,),
        )
        row = cur.fetchone()
    if row is None:
        raise MissingConstraintsError(
            f"no procurement constraints for {commodity!r} — refusing to treat "
            "absence as permission"
        )
    return Constraints(
        commodity=row[0],
        max_unit_price_nok=Decimal(row[1]),
        max_lead_time_days=int(row[2]),
        required_certification=row[3],
        esg_verified_required=bool(row[4]),
    )
