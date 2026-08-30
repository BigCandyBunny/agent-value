"""Generic tool-use agent loop: schema-validated draft out, provenance captured.

The loop is DB-free and client-agnostic: the app supplies tools, prompts and
an output schema; the caller supplies any object with a `messages.create`
method (the real `anthropic.Anthropic` client, or a scripted fake in tests).
The model returns its draft by calling the `submit_draft` tool, whose input
passes through `chassis.agentio.validate_output` — malformed output raises,
it is never returned.

Author: Leif Naess
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Protocol

from anthropic import transform_schema
from pydantic import BaseModel

from chassis.agentio import validate_output
from chassis.costs import CostMeter, TokenUsage

SUBMIT_TOOL = "submit_draft"


class AgentLoopError(Exception):
    """Base class for loop failures."""


class AgentRefusedError(AgentLoopError):
    """The model refused the request (stop_reason 'refusal')."""


class AgentProtocolError(AgentLoopError):
    """The model ended its turn without submitting a draft."""


class AgentIterationLimitError(AgentLoopError):
    """The loop hit max_iterations without a submitted draft."""


class UnknownToolError(AgentLoopError):
    """The model called a tool the loop does not provide."""


class LLMClient(Protocol):
    """Structural type for the Anthropic client (and test fakes).

    `messages` is deliberately Any: the real SDK's `create` has a fully typed
    signature that a `(**kwargs)` protocol method would reject.
    """

    @property
    def messages(self) -> Any: ...


@dataclass(frozen=True)
class ToolDef:
    """One callable tool exposed to the model."""

    name: str
    description: str
    input_schema: dict[str, Any]
    fn: Callable[[dict[str, Any]], str]


@dataclass(frozen=True)
class ToolEvent:
    """One executed tool call, for the provenance panel."""

    name: str
    tool_input: dict[str, Any]
    output: str


@dataclass
class Provenance:
    """Everything that produced the draft: prompts and tool traffic."""

    system_prompt: str
    user_prompt: str
    tool_events: list[ToolEvent] = field(default_factory=list)


@dataclass(frozen=True)
class StepCost:
    """Token usage and cost of one API call."""

    usage: TokenUsage
    cost_nok: Decimal


@dataclass(frozen=True)
class AgentResult[T: BaseModel]:
    """A validated draft plus how it came to be."""

    draft: T
    provenance: Provenance
    steps: list[StepCost]

    @property
    def total_cost_nok(self) -> Decimal:
        """Sum of all step costs."""
        return sum((s.cost_nok for s in self.steps), Decimal(0))


class AgentLoop[T: BaseModel]:
    """Drives model ↔ tool traffic until a validated draft is submitted.

    Author: Leif Naess
    """

    def __init__(
        self,
        client: LLMClient,
        model: str,
        meter: CostMeter,
        tools: list[ToolDef],
        output_schema: type[T],
        system_prompt: str,
        max_iterations: int = 10,
        max_tokens: int = 4096,
    ) -> None:
        """Configure the loop.

        Args:
            client: Anthropic client or structural fake.
            model: Claude model ID.
            meter: Cost meter; every API call is recorded on it.
            tools: App-supplied tools (submit_draft is added internally).
            output_schema: Pydantic schema the submitted draft must satisfy.
            system_prompt: System prompt for the run.
            max_iterations: Hard cap on API calls per run.
            max_tokens: Per-response token cap.

        Author: Leif Naess
        """
        self._client = client
        self._model = model
        self._meter = meter
        self._tools = tools
        self._schema = output_schema
        self._system = system_prompt
        self._max_iterations = max_iterations
        self._max_tokens = max_tokens
        # Steps of the most recent run, kept even when run() raises — a
        # failed call still cost money and must still be loggable.
        self.last_steps: list[StepCost] = []

    def run(self, user_prompt: str) -> AgentResult[T]:
        """Run the loop until the model submits a valid draft.

        Args:
            user_prompt: The task, e.g. a breach description.

        Returns:
            The validated draft with provenance and per-step costs.

        Raises:
            AgentRefusedError: On a model refusal.
            AgentProtocolError: If the model ends without submitting.
            AgentIterationLimitError: If max_iterations is exhausted.
            UnknownToolError: If the model calls an unprovided tool.
            MalformedAgentOutput: If the submitted draft fails validation.

        Author: Leif Naess
        """
        tools_by_name = {t.name: t for t in self._tools}
        api_tools = [
            {
                "name": t.name,
                "description": t.description,
                "input_schema": t.input_schema,
            }
            for t in self._tools
        ]
        api_tools.append(
            {
                "name": SUBMIT_TOOL,
                "description": (
                    "Submit the finished draft. Call exactly once, when the "
                    "investigation is complete."
                ),
                # strict: the API guarantees the tool input conforms to the
                # schema — malformed shapes (e.g. a JSON-string-encoded field)
                # cannot reach the validation boundary in the first place.
                # transform_schema strips keywords strict mode rejects (numeric
                # bounds, minLength, minItems>1) into description hints; those
                # bounds remain fully enforced app-side by validate_output.
                "strict": True,
                "input_schema": transform_schema(self._schema.model_json_schema()),
            }
        )
        provenance = Provenance(system_prompt=self._system, user_prompt=user_prompt)
        self.last_steps = []
        steps = self.last_steps
        messages: list[dict[str, Any]] = [{"role": "user", "content": user_prompt}]

        for _ in range(self._max_iterations):
            resp = self._client.messages.create(
                model=self._model,
                max_tokens=self._max_tokens,
                system=self._system,
                tools=api_tools,
                messages=messages,
            )
            usage = TokenUsage(
                input_tokens=resp.usage.input_tokens,
                output_tokens=resp.usage.output_tokens,
                cache_read_input_tokens=getattr(
                    resp.usage, "cache_read_input_tokens", 0
                )
                or 0,
            )
            steps.append(
                StepCost(usage=usage, cost_nok=self._meter.add(usage, self._model))
            )

            if resp.stop_reason == "refusal":
                raise AgentRefusedError("model refused the request")
            if resp.stop_reason != "tool_use":
                raise AgentProtocolError(
                    f"turn ended with stop_reason {resp.stop_reason!r} "
                    "and no submitted draft"
                )

            tool_uses = [b for b in resp.content if b.type == "tool_use"]
            submit = next((b for b in tool_uses if b.name == SUBMIT_TOOL), None)
            if submit is not None:
                draft = validate_output(dict(submit.input), self._schema)
                return AgentResult(draft=draft, provenance=provenance, steps=steps)

            results: list[dict[str, Any]] = []
            for block in tool_uses:
                tool = tools_by_name.get(block.name)
                if tool is None:
                    raise UnknownToolError(f"model called unknown tool {block.name!r}")
                output = tool.fn(dict(block.input))
                provenance.tool_events.append(
                    ToolEvent(
                        name=block.name, tool_input=dict(block.input), output=output
                    )
                )
                results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": output,
                    }
                )
            messages.append({"role": "assistant", "content": resp.content})
            messages.append({"role": "user", "content": results})

        raise AgentIterationLimitError(
            f"no draft after {self._max_iterations} API calls"
        )
