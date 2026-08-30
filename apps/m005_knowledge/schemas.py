"""App-005 agent-facing schemas: ingestion proposal and cited answer.

`extra="forbid"` throughout; an answer or entry without at least one span
ref is malformed at the schema level — the uncited claim cannot exist.

Author: Leif Naess
"""

from pydantic import BaseModel, ConfigDict, Field


class _Strict(BaseModel):
    """Base config shared by all agent-facing schemas."""

    model_config = ConfigDict(extra="forbid")


class EntryProposal(_Strict):
    """One proposed knowledge entry."""

    asset_id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    summary: str = Field(min_length=1)
    span_refs: list[str] = Field(min_length=1)


class IngestProposal(_Strict):
    """The agent's structuring of one transcript."""

    entries: list[EntryProposal] = Field(min_length=1)


class Answer(_Strict):
    """A cited answer to a junior technician's question."""

    answer: str = Field(min_length=1)
    span_refs: list[str] = Field(min_length=1)
