"""App-002 agent-facing schemas: the sourcing proposal the model submits.

`extra="forbid"` throughout — in particular, the model cannot attach a
`gate_verdict` or any compliance claim; verdicts are computed in code only.

Author: Leif Naess
"""

from pydantic import BaseModel, ConfigDict, Field


class _Strict(BaseModel):
    """Base config shared by all agent-facing schemas."""

    model_config = ConfigDict(extra="forbid")


class OutreachEmail(_Strict):
    """Drafted outreach to one supplier — rendered, never sent."""

    subject: str = Field(min_length=1)
    body: str = Field(min_length=1)


class CandidateBid(_Strict):
    """One supplier the agent proposes to engage."""

    supplier_id: str = Field(min_length=1)
    offered_unit_price_nok: float = Field(gt=0)
    lead_time_days: int = Field(gt=0)
    outreach_email: OutreachEmail
    rationale: str = Field(min_length=1)


class SourcingProposal(_Strict):
    """The agent's ranked sourcing proposal for one shortage."""

    commodity: str = Field(min_length=1)
    ranked_bids: list[CandidateBid] = Field(min_length=1)
