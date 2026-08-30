"""App-005 data: interview transcripts, spans, knowledge entries, gaps.

The transcript spans are the only citable ground truth — an answer that
cannot point at a span is not rendered. Retrieval is Postgres full-text
search (the 001 decision stands: no embeddings API on the direct Anthropic
SDK, and one stack means no second vendor). All people and events are
fictional.

Author: Leif Naess
"""

import re
from dataclasses import dataclass
from datetime import date, datetime

import psycopg

_DDL = """
CREATE TABLE IF NOT EXISTS transcripts (
    transcript_id  text PRIMARY KEY,
    operator       text NOT NULL,
    title          text NOT NULL,
    interview_date date NOT NULL
);

CREATE TABLE IF NOT EXISTS transcript_spans (
    span_id       text PRIMARY KEY,
    transcript_id text NOT NULL REFERENCES transcripts (transcript_id),
    seq           integer NOT NULL,
    content       text NOT NULL,
    tsv           tsvector GENERATED ALWAYS AS (
                      to_tsvector('english', content)
                  ) STORED,
    UNIQUE (transcript_id, seq)
);
CREATE INDEX IF NOT EXISTS transcript_spans_tsv ON transcript_spans USING gin (tsv);

CREATE TABLE IF NOT EXISTS knowledge_entries (
    entry_id  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    asset_id  text NOT NULL REFERENCES assets (asset_id),
    title     text NOT NULL,
    summary   text NOT NULL,
    span_ids  text[] NOT NULL
);

CREATE TABLE IF NOT EXISTS knowledge_gaps (
    gap_id     bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    question   text NOT NULL,
    asset_id   text,
    status     text NOT NULL DEFAULT 'open'
               CHECK (status IN ('open', 'scheduled')),
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS qa_exchanges (
    id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    question   text NOT NULL,
    kind       text NOT NULL CHECK (kind IN ('answered', 'gap')),
    answer     text,
    span_refs  text[] NOT NULL DEFAULT '{}',
    created_at timestamptz NOT NULL DEFAULT now()
);
"""

_OPERATOR = "Odd Gundersen"

# (transcript_id, operator, title, interview_date)
_TRANSCRIPTS: list[tuple[str, str, str, date]] = [
    ("tr-001", _OPERATOR, "Pumps and winter operation", date(2026, 5, 12)),
    ("tr-002", _OPERATOR, "Bearings and greasing", date(2026, 5, 19)),
    ("tr-003", _OPERATOR, "Alarms, quirks and the log book", date(2026, 5, 26)),
]

# The authored corpus. Spans s03/s05 (tr-001), s02/s04 (tr-002) and s03
# (tr-003) carry the planted tacit knowledge; the rest is realistic filler.
_SPANS: list[tuple[str, int, str]] = [
    (
        "tr-001",
        1,
        (
            "I started here in 1992, and P-100 has been mine since it was "
            "commissioned in 1998. Most of what I know about it never made it "
            "into the manuals, that is just how it went."
        ),
    ),
    (
        "tr-001",
        2,
        (
            "Before the first frost we walk the heat tracing on all three pump "
            "lines. The junction near the pipe bridge is the one that fails; "
            "check it with the back of your hand, not the glove."
        ),
    ),
    (
        "tr-001",
        3,
        (
            "The discharge valve on P-100 sticks in the cold, anything below "
            "minus 15. Before you open it, tap the actuator housing twice with "
            "the nylon mallet — never the steel wrench, you will crack the limit "
            "switch. It has been like that since the actuator was changed in "
            "2011."
        ),
    ),
    (
        "tr-001",
        4,
        (
            "The suction strainer on P-100 wants cleaning before winter, not on "
            "the calendar interval. Ice slush in November loads it faster than "
            "the whole summer does."
        ),
    ),
    (
        "tr-001",
        5,
        (
            "P-100 is always slow to prime on Monday mornings after standing "
            "over the weekend. Do not keep cranking it. Crack the vent plug on "
            "top half a turn until you hear it gurgle, close it, and she primes "
            "straight away."
        ),
    ),
    (
        "tr-001",
        6,
        (
            "Write the odd things in the log book the same day. The stuff you "
            "think you will remember in spring, you will not."
        ),
    ),
    (
        "tr-002",
        1,
        (
            "Keep one grease gun per grease type and label them. Half the "
            "bearing trouble I have seen started with the wrong cartridge in "
            "the wrong gun."
        ),
    ),
    (
        "tr-002",
        2,
        (
            "If the vibration on P-101 climbs right after a grease change, it "
            "is over-greasing, not the bearing. Run it twenty minutes at low "
            "load and it purges the excess itself. Whatever you do, do not add "
            "more grease — that is how the drive-end got cooked in 2016."
        ),
    ),
    (
        "tr-002",
        3,
        (
            "You can hear a bearing going long before the analyser sees it. "
            "Screwdriver to the housing, handle to the ear bone. Ten seconds "
            "every round costs nothing."
        ),
    ),
    (
        "tr-002",
        4,
        (
            "The drive-end temperature probe on P-101 reads about four degrees "
            "high on sunny summer afternoons — the sun hits the housing after "
            "lunch. Trust the handheld reading, not the panel, before you write "
            "a deviation."
        ),
    ),
    (
        "tr-002",
        5,
        (
            "Grease quantity is in grams, not pumps. The gun on the east wall "
            "gives 1.4 grams a stroke; the new blue one gives nearly 3. People "
            "forget that."
        ),
    ),
    (
        "tr-003",
        1,
        (
            "When the alarm list floods, silence nothing until you have found "
            "the first alarm in time. The first one is the cause; the rest are "
            "children."
        ),
    ),
    (
        "tr-003",
        2,
        (
            "P-102 has had three mechanical seals in ten years, which is fine "
            "for that service. The trick is flushing the seal pot every shift "
            "when the product is off-spec."
        ),
    ),
    (
        "tr-003",
        3,
        (
            "P-102 trips on startup after a washdown, every time. It is water "
            "in the junction box — the drain hole clogs. Blow it out with the "
            "air line, let it sit ten minutes, and it starts clean. The "
            "electricians have looked three times; the fix is the air line."
        ),
    ),
    (
        "tr-003",
        4,
        (
            "Handover is fifteen minutes if you do it properly. Walk the board, "
            "name what you silenced and why, and point at the log book line you "
            "wrote. That is the whole method."
        ),
    ),
]

# (natural question, span_id) — the answer key for the planted tacit items.
PLANTED_QA: list[tuple[str, str]] = [
    ("The discharge valve on P-100 will not open in the cold", "tr-001-s03"),
    ("P-100 is slow to prime after the weekend", "tr-001-s05"),
    ("Vibration went up right after greasing P-101", "tr-002-s02"),
    (
        "Why does the P-101 bearing temperature read high on sunny afternoons?",
        "tr-002-s04",
    ),
    ("P-102 trips right after a washdown", "tr-003-s03"),
]

_REF_RE = re.compile(r"^span:([A-Za-z0-9_-]+)$")
_TERM_RE = re.compile(r"[a-z0-9][a-z0-9-]*")


@dataclass(frozen=True)
class Transcript:
    """One interview session."""

    transcript_id: str
    operator: str
    title: str
    interview_date: date


@dataclass(frozen=True)
class Span:
    """One citable transcript passage."""

    span_id: str
    transcript_id: str
    seq: int
    content: str


@dataclass(frozen=True)
class KnowledgeEntry:
    """One curated knowledge item linked to an asset."""

    entry_id: str
    asset_id: str
    title: str
    summary: str
    span_ids: list[str]


@dataclass(frozen=True)
class Gap:
    """A question the captured knowledge could not answer."""

    gap_id: int
    question: str
    asset_id: str | None
    status: str
    created_at: datetime


def init_app_schema(conn: psycopg.Connection) -> None:
    """Create app-005 tables; idempotent.

    Author: Leif Naess
    """
    with conn.cursor() as cur:
        cur.execute(_DDL)
    conn.commit()


def seed_corpus(conn: psycopg.Connection) -> int:
    """Insert the authored transcript corpus (no RNG — the text is the seed).

    Author: Leif Naess
    """
    with conn.cursor() as cur:
        cur.executemany(
            "INSERT INTO transcripts (transcript_id, operator, title, "
            "interview_date) VALUES (%s, %s, %s, %s)",
            _TRANSCRIPTS,
        )
        cur.executemany(
            "INSERT INTO transcript_spans (span_id, transcript_id, seq, content) "
            "VALUES (%s, %s, %s, %s)",
            [(f"{tid}-s{seq:02d}", tid, seq, content) for tid, seq, content in _SPANS],
        )
    conn.commit()
    return len(_SPANS)


def list_transcripts(conn: psycopg.Connection) -> list[Transcript]:
    """All transcripts, oldest first.

    Author: Leif Naess
    """
    with conn.cursor() as cur:
        cur.execute(
            "SELECT transcript_id, operator, title, interview_date "
            "FROM transcripts ORDER BY interview_date"
        )
        return [Transcript(*row) for row in cur.fetchall()]


def get_transcript_spans(conn: psycopg.Connection, transcript_id: str) -> list[Span]:
    """All spans of one transcript, in order.

    Author: Leif Naess
    """
    with conn.cursor() as cur:
        cur.execute(
            "SELECT span_id, transcript_id, seq, content FROM transcript_spans "
            "WHERE transcript_id = %s ORDER BY seq",
            (transcript_id,),
        )
        return [Span(*row) for row in cur.fetchall()]


def search_spans(conn: psycopg.Connection, query: str, limit: int = 5) -> list[Span]:
    """Full-text search over spans, best match first.

    Terms are OR-ed (websearch 'or' syntax) so a natural question recalls a
    span it shares only a few words with; ts_rank does the precision.

    Author: Leif Naess
    """
    terms = _TERM_RE.findall(query.lower())
    if not terms:
        return []
    processed = " or ".join(terms)
    with conn.cursor() as cur:
        cur.execute(
            "SELECT span_id, transcript_id, seq, content FROM transcript_spans "
            "WHERE tsv @@ websearch_to_tsquery('english', %s) "
            "ORDER BY ts_rank(tsv, websearch_to_tsquery('english', %s)) DESC "
            "LIMIT %s",
            (processed, processed, limit),
        )
        return [Span(*row) for row in cur.fetchall()]


def resolve_source(conn: psycopg.Connection, ref: str) -> str | None:
    """Resolve a `span:` ref to the passage with its provenance, or None.

    Author: Leif Naess
    """
    match = _REF_RE.match(ref)
    if match is None:
        return None
    span_id = match.group(1)
    with conn.cursor() as cur:
        cur.execute(
            "SELECT t.operator, t.title, t.interview_date, s.seq, s.content "
            "FROM transcript_spans s "
            "JOIN transcripts t ON t.transcript_id = s.transcript_id "
            "WHERE s.span_id = %s",
            (span_id,),
        )
        row = cur.fetchone()
    if row is None:
        return None
    operator, title, interview_date, seq, content = row
    return f"{operator}, '{title}' ({interview_date}), passage {seq}: {content}"


def record_gap(
    conn: psycopg.Connection, question: str, asset_id: str | None = None
) -> int:
    """Insert one gap-report row; returns its id.

    Author: Leif Naess
    """
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO knowledge_gaps (question, asset_id) VALUES (%s, %s) "
            "RETURNING gap_id",
            (question, asset_id),
        )
        row = cur.fetchone()
        if row is None:
            raise RuntimeError("INSERT ... RETURNING produced no row")
        gap_id = int(row[0])
    conn.commit()
    return gap_id


def list_gaps(conn: psycopg.Connection, status: str | None = None) -> list[Gap]:
    """Gap rows, newest first.

    Author: Leif Naess
    """
    with conn.cursor() as cur:
        cur.execute(
            "SELECT gap_id, question, asset_id, status, created_at "
            "FROM knowledge_gaps WHERE (%s::text IS NULL OR status = %s) "
            "ORDER BY gap_id DESC",
            (status, status),
        )
        return [Gap(*row) for row in cur.fetchall()]


def insert_entries(conn: psycopg.Connection, entries: list[dict[str, object]]) -> int:
    """Materialize approved knowledge entries.

    Author: Leif Naess
    """
    with conn.cursor() as cur:
        cur.executemany(
            "INSERT INTO knowledge_entries (asset_id, title, summary, span_ids) "
            "VALUES (%s, %s, %s, %s)",
            [(e["asset_id"], e["title"], e["summary"], e["span_ids"]) for e in entries],
        )
    conn.commit()
    return len(entries)


def list_entries(
    conn: psycopg.Connection, asset_id: str | None = None
) -> list[KnowledgeEntry]:
    """Knowledge entries, optionally for one asset.

    Author: Leif Naess
    """
    with conn.cursor() as cur:
        cur.execute(
            "SELECT entry_id, asset_id, title, summary, span_ids "
            "FROM knowledge_entries WHERE (%s::text IS NULL OR asset_id = %s) "
            "ORDER BY asset_id, title",
            (asset_id, asset_id),
        )
        return [
            KnowledgeEntry(
                entry_id=str(row[0]),
                asset_id=row[1],
                title=row[2],
                summary=row[3],
                span_ids=list(row[4]),
            )
            for row in cur.fetchall()
        ]


def record_exchange(
    conn: psycopg.Connection,
    question: str,
    kind: str,
    answer: str | None,
    span_refs: list[str],
) -> int:
    """Log one Q&A exchange; returns its id.

    Author: Leif Naess
    """
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO qa_exchanges (question, kind, answer, span_refs) "
            "VALUES (%s, %s, %s, %s) RETURNING id",
            (question, kind, answer, span_refs),
        )
        row = cur.fetchone()
        if row is None:
            raise RuntimeError("INSERT ... RETURNING produced no row")
        exchange_id = int(row[0])
    conn.commit()
    return exchange_id
