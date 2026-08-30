"""App-004 agent-facing schemas: the sourced due-diligence statement.

`extra="forbid"` throughout, and a claim cannot exist without at least one
source ref — the orphan claim is malformed at the schema level, before any
resolver runs.

Author: Leif Naess
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

SectionKey = Literal["organisation", "risk_findings", "measures"]

SECTION_ORDER: tuple[SectionKey, ...] = ("organisation", "risk_findings", "measures")


class _Strict(BaseModel):
    """Base config shared by all agent-facing schemas."""

    model_config = ConfigDict(extra="forbid")


class SourcedClaim(_Strict):
    """One claim with the evidence refs that back it."""

    text: str = Field(min_length=1)
    source_refs: list[str] = Field(min_length=1)


class StatementSection(_Strict):
    """One signable section of the statement."""

    section: SectionKey
    title: str = Field(min_length=1)
    claims: list[SourcedClaim] = Field(min_length=1)


class DueDiligenceStatement(_Strict):
    """The full statement the agent submits."""

    # min/max 3 is enforced by the model_validator below, not here: strict
    # tool use only supports minItems 0 or 1, and the validator's
    # exactly-three-in-order check subsumes the bound anyway.
    sections: list[StatementSection] = Field(min_length=1)

    @model_validator(mode="after")
    def _sections_complete_and_ordered(self) -> "DueDiligenceStatement":
        keys = tuple(s.section for s in self.sections)
        if keys != SECTION_ORDER:
            raise ValueError(
                f"sections must be exactly {list(SECTION_ORDER)} in order, "
                f"got {list(keys)}"
            )
        return self
