"""App-003 agent-facing schemas: scenario extraction or a clarifying question.

The model must submit exactly one of the two — a parsed scenario, or a
clarification when the query is ambiguous. It never submits numbers beyond
the scenario parameters; all arithmetic lives in the engine.

Author: Leif Naess
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class _Strict(BaseModel):
    """Base config shared by all agent-facing schemas."""

    model_config = ConfigDict(extra="forbid")


class Scenario(_Strict):
    """Structured shock parameters extracted from the executive's query."""

    shock_variable: Literal["energy_spot_price", "demand_volume", "other_variable_cost"]
    magnitude: float = Field(gt=-1.0, le=5.0, description="Relative change, e.g. 0.4")
    horizon_quarters: int = Field(ge=1, le=8)
    plant_ids: list[str] | None = None


class ExtractionResponse(_Strict):
    """Exactly one of scenario / clarification_question must be set."""

    scenario: Scenario | None = None
    clarification_question: str | None = None

    @model_validator(mode="after")
    def _exactly_one(self) -> "ExtractionResponse":
        if (self.scenario is None) == (self.clarification_question is None):
            raise ValueError(
                "exactly one of scenario or clarification_question must be set"
            )
        return self
