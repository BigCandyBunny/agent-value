"""Tests for the agent-output validation boundary.

Author: Leif Naess
"""

import json

import pytest

from apps.m001_maintenance.schemas import WorkOrderDraft
from chassis.agentio import MalformedAgentOutput, validate_output


def _valid_payload() -> dict[str, object]:
    return {
        "asset_id": "P-101",
        "root_cause_hypothesis": "Outer-race bearing defect on drive end.",
        "repair_steps": [
            {
                "step": "Lock out and tag out the pump.",
                "manual_ref": {"doc_id": "man-p100", "section": "4.2"},
            }
        ],
        "parts": [{"part_no": "SKF-6205", "quantity": 2}],
        "telemetry_window": {"asset_id": "P-101", "start_hour": 0.0, "end_hour": 72.0},
        "confidence": 0.85,
    }


def test_valid_dict_payload_returns_draft() -> None:
    draft = validate_output(_valid_payload(), WorkOrderDraft)
    assert draft.asset_id == "P-101"
    assert draft.repair_steps[0].manual_ref.section == "4.2"


def test_valid_json_string_payload_returns_draft() -> None:
    draft = validate_output(json.dumps(_valid_payload()), WorkOrderDraft)
    assert draft.confidence == 0.85


def test_invalid_json_string_raises() -> None:
    with pytest.raises(MalformedAgentOutput):
        validate_output("{not json", WorkOrderDraft)


def test_repair_step_without_manual_ref_raises() -> None:
    payload = _valid_payload()
    payload["repair_steps"] = [{"step": "Replace bearing."}]
    with pytest.raises(MalformedAgentOutput):
        validate_output(payload, WorkOrderDraft)


def test_empty_repair_steps_raises() -> None:
    payload = _valid_payload()
    payload["repair_steps"] = []
    with pytest.raises(MalformedAgentOutput):
        validate_output(payload, WorkOrderDraft)


def test_confidence_out_of_range_raises() -> None:
    payload = _valid_payload()
    payload["confidence"] = 1.5
    with pytest.raises(MalformedAgentOutput):
        validate_output(payload, WorkOrderDraft)


def test_unexpected_extra_field_raises() -> None:
    payload = _valid_payload()
    payload["approved"] = True  # the model must not be able to self-approve
    with pytest.raises(MalformedAgentOutput):
        validate_output(payload, WorkOrderDraft)
