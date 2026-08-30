"""Work-order draft schema: every repair claim must carry a manual reference.

`extra="forbid"` throughout — the model cannot smuggle fields (e.g. an
`approved` flag) past the validation boundary.

Author: Leif Naess
"""

from pydantic import BaseModel, ConfigDict, Field


class _Strict(BaseModel):
    """Base config shared by all agent-facing schemas."""

    model_config = ConfigDict(extra="forbid")


class ManualRef(_Strict):
    """Reference into the equipment-manual corpus."""

    doc_id: str = Field(min_length=1)
    section: str = Field(min_length=1)


class RepairStep(_Strict):
    """One repair instruction, with its provenance."""

    step: str = Field(min_length=1)
    manual_ref: ManualRef


class Part(_Strict):
    """One required spare part."""

    part_no: str = Field(min_length=1)
    quantity: int = Field(gt=0)


class TelemetryWindow(_Strict):
    """The telemetry slice the diagnosis is based on."""

    asset_id: str = Field(min_length=1)
    start_hour: float = Field(ge=0)
    end_hour: float = Field(ge=0)


class WorkOrderDraft(_Strict):
    """Agent-drafted work order awaiting human approval."""

    asset_id: str = Field(min_length=1)
    root_cause_hypothesis: str = Field(min_length=1)
    repair_steps: list[RepairStep] = Field(min_length=1)
    parts: list[Part]
    telemetry_window: TelemetryWindow
    confidence: float = Field(ge=0.0, le=1.0)
