"""App-003 agent-facing schemas: scenario extraction or a clarifying question.

The model must submit exactly one of the two — a parsed scenario, or a
clarification when the query is ambiguous. It never submits numbers beyond
the scenario parameters; all arithmetic lives in the engine.

Author: Leif Naess
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class _Strict(BaseModel):
    """Base config shared by all agent-facing schemas."""

    model_config = ConfigDict(extra="forbid")


class Scenario(_Strict):
    """Structured shock parameters extracted from the executive's query."""

    shock_variable: Literal["energy_spot_price", "demand_volume", "other_variable_cost"]
    magnitude: float = Field(gt=-1.0, le=5.0, description="Relative change, e.g. 0.4")
    horizon_quarters: int = Field(ge=1, le=8)
    plant_ids: list[str] | None = None


# NOTE: extraction submits the flat Scenario directly; clarification is a
# separate ask_clarification tool. The earlier XOR wrapper (scenario |
# clarification_question in one schema) confused the live model into nesting
# the payload — see the 2026-08-30 live-run log entry.
