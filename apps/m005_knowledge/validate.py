"""App-005 validation: entries cite their own transcript, answers cite seen spans.

The Q&A rule is stricter than 004's resolvability check: an answer may only
cite spans that this run's search actually returned — a real-but-unread
passage is as inadmissible as an invented one.

Author: Leif Naess
"""

import psycopg

from apps.m005_knowledge import store
from apps.m005_knowledge.schemas import Answer, IngestProposal


class ProposalValidationError(Exception):
    """Base class for rejected agent proposals."""


class UnresolvableSpanError(ProposalValidationError):
    """A cited span ref resolves to nothing."""

    def __init__(self, refs: list[str]) -> None:
        self.refs = refs
        super().__init__("cited span refs resolve to nothing: " + ", ".join(refs))


class ForeignSpanError(ProposalValidationError):
    """An entry cites a span from a different transcript."""

    def __init__(self, refs: list[str], transcript_id: str) -> None:
        self.refs = refs
        super().__init__(
            f"entries for {transcript_id} cite spans from other transcripts: "
            + ", ".join(refs)
        )


class UnknownAssetError(ProposalValidationError):
    """An entry links to an asset that is not in the fleet."""

    def __init__(self, asset_ids: list[str]) -> None:
        self.asset_ids = asset_ids
        super().__init__("entries link unknown assets: " + ", ".join(asset_ids))


class UnseenSpanError(ProposalValidationError):
    """An answer cites a span the search never returned this run."""

    def __init__(self, refs: list[str]) -> None:
        self.refs = refs
        super().__init__(
            "answer cites spans the search did not return this run: " + ", ".join(refs)
        )


def _resolve_all(conn: psycopg.Connection, refs: list[str]) -> None:
    bad = []
    for ref in refs:
        if store.resolve_source(conn, ref) is None and ref not in bad:
            bad.append(ref)
    if bad:
        raise UnresolvableSpanError(bad)


def validate_entries(
    conn: psycopg.Connection, proposal: IngestProposal, transcript_id: str
) -> None:
    """Reject foreign spans, orphan refs, and unknown assets.

    Author: Leif Naess
    """
    all_refs = [ref for e in proposal.entries for ref in e.span_refs]
    _resolve_all(conn, all_refs)
    own_ids = {s.span_id for s in store.get_transcript_spans(conn, transcript_id)}
    foreign = sorted(
        {ref for ref in all_refs if ref.removeprefix("span:") not in own_ids}
    )
    if foreign:
        raise ForeignSpanError(foreign, transcript_id)
    with conn.cursor() as cur:
        cur.execute("SELECT asset_id FROM assets")
        fleet = {row[0] for row in cur.fetchall()}
    unknown = sorted({e.asset_id for e in proposal.entries} - fleet)
    if unknown:
        raise UnknownAssetError(unknown)


def validate_answer(
    conn: psycopg.Connection, answer: Answer, seen_refs: set[str]
) -> None:
    """Reject unresolvable refs and refs outside this run's search results.

    Author: Leif Naess
    """
    _resolve_all(conn, answer.span_refs)
    unseen = sorted({ref for ref in answer.span_refs if ref not in seen_refs})
    if unseen:
        raise UnseenSpanError(unseen)
