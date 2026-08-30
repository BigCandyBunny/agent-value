"""App-001 data: synthetic equipment-manual corpus and parts stock.

Manual retrieval uses Postgres full-text search, not vectors — Anthropic has
no embeddings API, and FTS is deterministic and plenty for a corpus of ten
sections. Revisit only if a real corpus outgrows it.

Author: Leif Naess
"""

from dataclasses import dataclass

import psycopg

_DDL = """
CREATE TABLE IF NOT EXISTS manuals (
    doc_id      text NOT NULL,
    section     text NOT NULL,
    title       text NOT NULL,
    content     text NOT NULL,
    tsv         tsvector GENERATED ALWAYS AS (
                    to_tsvector('english', title || ' ' || content)
                ) STORED,
    PRIMARY KEY (doc_id, section)
);
CREATE INDEX IF NOT EXISTS manuals_tsv_idx ON manuals USING gin (tsv);

CREATE TABLE IF NOT EXISTS parts_stock (
    part_no     text PRIMARY KEY,
    description text NOT NULL,
    qty         integer NOT NULL CHECK (qty >= 0)
);
"""

# Synthetic corpus for the fictional P-100 centrifugal pump series. All
# values are invented for the demo — they must not read as a real OEM manual.
_MANUAL_SECTIONS: list[tuple[str, str, str, str]] = [
    (
        "man-p100",
        "1.1",
        "Safety — lockout and tagout",
        (
            "Before any intervention on a P-100 series pump, isolate the motor "
            "starter, lock out and tag out the breaker, and verify zero energy "
            "at the local disconnect. Confirm the discharge valve is closed."
        ),
    ),
    (
        "man-p100",
        "4.1",
        "Vibration monitoring limits",
        (
            "P-100 series pumps in continuous duty should run below 1.8 mm/s "
            "RMS at the drive-end bearing housing. Sustained readings above "
            "2.5 mm/s RMS indicate a developing defect and require inspection "
            "within 72 hours. Rising broadband vibration with stable process "
            "conditions points to bearing wear rather than cavitation."
        ),
    ),
    (
        "man-p100",
        "4.2",
        "Drive-end bearing inspection and replacement",
        (
            "Remove the coupling guard and coupling spacer. Inspect the "
            "drive-end deep-groove ball bearing (part SKF-6205) for spalling on "
            "the outer race. Replace the bearing in matched pairs with new "
            "circlips and re-grease to the quantity in section 5.1. Torque the "
            "bearing cover bolts to the schedule in section 7.3."
        ),
    ),
    (
        "man-p100",
        "5.1",
        "Lubrication schedule",
        (
            "Re-grease drive-end and non-drive-end bearings every 4000 running "
            "hours with lithium-complex grease. Over-greasing raises housing "
            "temperature; a steady temperature climb at constant load suggests "
            "seal or lubrication degradation rather than bearing damage."
        ),
    ),
    (
        "man-p100",
        "6.2",
        "Mechanical seal replacement",
        (
            "A creeping bearing-housing temperature combined with seepage at "
            "the gland indicates mechanical seal wear. Replace the cartridge "
            "seal (part JC-CS-40) as a unit; never re-lap used faces. Flush the "
            "seal chamber before fitting the new cartridge."
        ),
    ),
    (
        "man-p100",
        "7.3",
        "Fastener torque schedule",
        (
            "Bearing cover M8 bolts: 22 Nm. Coupling hub set screws: 12 Nm. "
            "Gland plate M10 bolts: 45 Nm, tightened in a cross pattern."
        ),
    ),
]

_PARTS: list[tuple[str, str, int]] = [
    ("SKF-6205", "Deep-groove ball bearing, drive end, P-100 series", 8),
    ("JC-CS-40", "Cartridge mechanical seal, 40 mm, P-100 series", 3),
    ("GR-LC-400", "Lithium-complex grease, 400 g cartridge", 24),
]


@dataclass(frozen=True)
class ManualChunk:
    """One retrieved manual section."""

    doc_id: str
    section: str
    title: str
    content: str


def init_app_schema(conn: psycopg.Connection) -> None:
    """Create app-001 tables; idempotent.

    Args:
        conn: Open connection; committed on success.

    Author: Leif Naess
    """
    with conn.cursor() as cur:
        cur.execute(_DDL)
    conn.commit()


def seed_manual_corpus(conn: psycopg.Connection) -> int:
    """Insert the synthetic P-100-series pump manual.

    Args:
        conn: Open connection; committed on success.

    Returns:
        Number of manual sections inserted.

    Author: Leif Naess
    """
    with conn.cursor() as cur:
        cur.executemany(
            "INSERT INTO manuals (doc_id, section, title, content) "
            "VALUES (%s, %s, %s, %s)",
            _MANUAL_SECTIONS,
        )
    conn.commit()
    return len(_MANUAL_SECTIONS)


def seed_parts(conn: psycopg.Connection) -> int:
    """Insert the synthetic parts stock.

    Args:
        conn: Open connection; committed on success.

    Returns:
        Number of parts inserted.

    Author: Leif Naess
    """
    with conn.cursor() as cur:
        cur.executemany(
            "INSERT INTO parts_stock (part_no, description, qty) VALUES (%s, %s, %s)",
            _PARTS,
        )
    conn.commit()
    return len(_PARTS)


def search_manuals(
    conn: psycopg.Connection, query: str, limit: int = 3
) -> list[ManualChunk]:
    """Full-text search over manual sections, best match first.

    Args:
        conn: Open connection.
        query: Search terms.
        limit: Maximum sections to return.

    Returns:
        Matching sections; empty when nothing matches (a legitimate answer
        the model is told about, not a silent failure).

    Raises:
        ValueError: If the query is blank.

    Author: Leif Naess
    """
    if not query.strip():
        raise ValueError("manual search query must not be blank")
    with conn.cursor() as cur:
        cur.execute(
            "SELECT doc_id, section, title, content FROM manuals "
            "WHERE tsv @@ websearch_to_tsquery('english', %s) "
            "ORDER BY ts_rank(tsv, websearch_to_tsquery('english', %s)) DESC "
            "LIMIT %s",
            (query, query, limit),
        )
        return [ManualChunk(*row) for row in cur.fetchall()]


def get_stock(conn: psycopg.Connection, part_no: str) -> int | None:
    """Look up stock quantity for a part.

    Args:
        conn: Open connection.
        part_no: Part number.

    Returns:
        Quantity on hand, or None when the part has no stock record —
        silent-ok: a missing row is a real answer, rendered as such to the
        model by the tool wrapper.

    Author: Leif Naess
    """
    with conn.cursor() as cur:
        cur.execute("SELECT qty FROM parts_stock WHERE part_no = %s", (part_no,))
        row = cur.fetchone()
    return None if row is None else int(row[0])
