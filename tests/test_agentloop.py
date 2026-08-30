"""Tests for the generic agent loop against a scripted fake client.

Author: Leif Naess
"""

from decimal import Decimal
from typing import Any

import pytest

from apps.m001_maintenance.schemas import WorkOrderDraft
from chassis.agentio import MalformedAgentOutput
from chassis.agentloop import (
    SUBMIT_TOOL,
    AgentIterationLimitError,
    AgentLoop,
    AgentProtocolError,
    AgentRefusedError,
    ToolDef,
    UnknownToolError,
)
from chassis.costs import CostMeter
from tests.fakes import FakeClient, response, text_block, tool_use

FX = Decimal(10)

VALID_DRAFT: dict[str, Any] = {
    "asset_id": "P-101",
    "root_cause_hypothesis": "Outer-race bearing defect on drive end.",
    "repair_steps": [
        {
            "step": "Lock out and tag out the pump.",
            "manual_ref": {"doc_id": "man-p100", "section": "1.1"},
        }
    ],
    "parts": [{"part_no": "SKF-6205", "quantity": 2}],
    "telemetry_window": {"asset_id": "P-101", "start_hour": 0.0, "end_hour": 72.0},
    "confidence": 0.8,
}


def _echo_tool(calls: list[dict[str, Any]]) -> ToolDef:
    def fn(tool_input: dict[str, Any]) -> str:
        calls.append(tool_input)
        return "vib_rms mean 2.8 mm/s, max 3.1 mm/s over window"

    return ToolDef(
        name="query_telemetry",
        description="Telemetry statistics for an asset and window.",
        input_schema={"type": "object", "properties": {}, "additionalProperties": True},
        fn=fn,
    )


def _loop(client: FakeClient, tools: list[ToolDef]) -> AgentLoop[WorkOrderDraft]:
    return AgentLoop(
        client=client,
        model="claude-sonnet-5",
        meter=CostMeter(usd_to_nok=FX),
        tools=tools,
        output_schema=WorkOrderDraft,
        system_prompt="system",
        max_iterations=5,
    )


def test_tool_call_then_submit_returns_validated_draft() -> None:
    calls: list[dict[str, Any]] = []
    client = FakeClient(
        [
            response("tool_use", [tool_use("query_telemetry", {"asset_id": "P-101"})]),
            response("tool_use", [tool_use(SUBMIT_TOOL, VALID_DRAFT, "tu_2")]),
        ]
    )
    result = _loop(client, [_echo_tool(calls)]).run("investigate breach on P-101")
    assert result.draft.asset_id == "P-101"
    assert calls == [{"asset_id": "P-101"}]
    assert len(result.steps) == 2
    # Second request must carry the tool result back under the same id.
    second = client.requests[1]["messages"]
    tool_results = [
        block
        for message in second
        if isinstance(message.get("content"), list)
        for block in message["content"]
        if isinstance(block, dict) and block.get("type") == "tool_result"
    ]
    assert len(tool_results) == 1
    assert tool_results[0]["tool_use_id"] == "tu_1"


def test_provenance_captures_prompts_and_tool_traffic() -> None:
    calls: list[dict[str, Any]] = []
    client = FakeClient(
        [
            response("tool_use", [tool_use("query_telemetry", {"asset_id": "P-101"})]),
            response("tool_use", [tool_use(SUBMIT_TOOL, VALID_DRAFT, "tu_2")]),
        ]
    )
    result = _loop(client, [_echo_tool(calls)]).run("prompt-x")
    assert result.provenance.system_prompt == "system"
    assert result.provenance.user_prompt == "prompt-x"
    assert len(result.provenance.tool_events) == 1
    assert result.provenance.tool_events[0].name == "query_telemetry"
    assert "vib_rms" in result.provenance.tool_events[0].output


def test_costs_metered_per_call() -> None:
    client = FakeClient([response("tool_use", [tool_use(SUBMIT_TOOL, VALID_DRAFT)])])
    meter = CostMeter(usd_to_nok=FX)
    loop: AgentLoop[WorkOrderDraft] = AgentLoop(
        client=client,
        model="claude-sonnet-5",
        meter=meter,
        tools=[],
        output_schema=WorkOrderDraft,
        system_prompt="system",
    )
    result = loop.run("go")
    # 1000 in + 100 out on Sonnet 5 at FX 10: (0.002 + 0.001) USD → 0.03 NOK.
    assert result.total_cost_nok == Decimal("0.0300")
    assert meter.calls == 1


def test_malformed_submission_raises() -> None:
    bad = dict(VALID_DRAFT, confidence=7.0)
    client = FakeClient([response("tool_use", [tool_use(SUBMIT_TOOL, bad)])])
    with pytest.raises(MalformedAgentOutput):
        _loop(client, []).run("go")


def test_end_turn_without_submit_raises_protocol_error() -> None:
    client = FakeClient([response("end_turn", [text_block("here is my analysis…")])])
    with pytest.raises(AgentProtocolError):
        _loop(client, []).run("go")


def test_refusal_raises() -> None:
    client = FakeClient([response("refusal", [])])
    with pytest.raises(AgentRefusedError):
        _loop(client, []).run("go")


def test_iteration_limit_raises() -> None:
    calls: list[dict[str, Any]] = []
    client = FakeClient([response("tool_use", [tool_use("query_telemetry", {})])])
    with pytest.raises(AgentIterationLimitError):
        _loop(client, [_echo_tool(calls)]).run("go")
    assert len(client.requests) == 5


def test_unknown_tool_raises() -> None:
    client = FakeClient([response("tool_use", [tool_use("rm_rf_slash", {})])])
    with pytest.raises(UnknownToolError):
        _loop(client, []).run("go")


def test_submit_tool_is_offered_to_model_with_output_schema() -> None:
    client = FakeClient([response("tool_use", [tool_use(SUBMIT_TOOL, VALID_DRAFT)])])
    _loop(client, []).run("go")
    offered = {t["name"] for t in client.requests[0]["tools"]}
    assert SUBMIT_TOOL in offered


def test_submit_tool_is_strict() -> None:
    # The model-facing schema contract is enforced by the API itself
    # (strict tool use), not only by post-hoc validation — the systematic
    # fix for the double-encoded-submission class.
    client = FakeClient([response("tool_use", [tool_use(SUBMIT_TOOL, VALID_DRAFT)])])
    _loop(client, []).run("diagnose it")
    submit_def = client.requests[0]["tools"][-1]
    assert submit_def["name"] == SUBMIT_TOOL
    assert submit_def["strict"] is True
    # The schema sent to the API is the strict-compatible transform: keywords
    # strict mode rejects are gone (still enforced app-side by validate_output).
    quantity = submit_def["input_schema"]["$defs"]["Part"]["properties"]["quantity"]
    assert "exclusiveMinimum" not in quantity
