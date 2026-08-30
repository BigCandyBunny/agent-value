"""App-003 agent wiring: NL → scenario extraction, engine run, guarded narration.

The model does two jobs and neither involves arithmetic: it fills the
scenario schema (or asks a clarifying question), and it narrates figures the
engine produced — narration with any other number is rejected.

Author: Leif Naess
"""

import json
import logging
from dataclasses import asdict, dataclass
from typing import Any

import psycopg

from apps.m003_simulator.engine import ScenarioSpec, SimulationResult, simulate
from apps.m003_simulator.narration import (
    NarrationRejected,
    allowed_figures,
    validate_narration,
)
from apps.m003_simulator.schemas import Scenario
from apps.m003_simulator.store import load_plants, record_simulation
from chassis.agentio import MalformedAgentOutput
from chassis.agentloop import (
    AgentLoop,
    AgentProtocolError,
    AgentRefusedError,
    LLMClient,
    StepCost,
    ToolDef,
)
from chassis.audit import record_agent_step, record_rejected_run
from chassis.costs import CostMeter, TokenUsage

logger = logging.getLogger(__name__)

DEFAULT_MODEL = "claude-sonnet-5"

EXTRACTION_PROMPT = (
    "You translate an executive's strategy question into a structured "
    "simulation scenario for a deterministic Monte Carlo engine. You never "
    "estimate outcomes yourself. If the query names a shock you can map to "
    "the submit_draft schema, call submit_draft with the scenario fields "
    "directly. If it is ambiguous (no magnitude, an unknown plant, an "
    "unsupported variable), call ask_clarification with one question "
    "instead — never guess. Company plants: {plants}."
)

NARRATION_PROMPT = (
    "Write a 3-5 sentence executive summary of this simulation in plain "
    "business language, as flowing prose only — no markdown, no headings, "
    "no bullet points. Use ONLY the figures listed below, verbatim (you may "
    "round to the same precision shown, use MNOK, or express the probability "
    "in percent). Do not derive any new number: no differences, ratios, "
    "averages, per-unit values, or percentage changes you compute yourself — "
    "every number in your text must appear in the figures list. A summary "
    "with fewer numbers is better than one with an unlisted number.\n\n"
    "Scenario: {scenario}\nFigures:\n{figures}"
)


class ClarificationRequested(Exception):
    """Control flow: the extraction agent asked instead of guessing."""

    def __init__(self, question: str) -> None:
        super().__init__(question)
        self.question = question


def _clarify_tool() -> ToolDef:
    """The run-ending clarification tool.

    Author: Leif Naess
    """

    def fn(tool_input: dict[str, Any]) -> str:
        raise ClarificationRequested(str(tool_input["question"]))

    return ToolDef(
        name="ask_clarification",
        description=(
            "Ask the executive one clarifying question when the query is "
            "ambiguous. Calling this ends the run — no simulation happens."
        ),
        input_schema={
            "type": "object",
            "properties": {"question": {"type": "string"}},
            "required": ["question"],
        },
        fn=fn,
    )


@dataclass(frozen=True)
class RunOutcome:
    """What a simulation request produced."""

    kind: str  # 'simulation' | 'clarification'
    simulation_id: int | None
    result: SimulationResult | None
    narration: str | None
    clarification_question: str | None
    steps: list[StepCost]


def run_simulation(
    conn: psycopg.Connection,
    client: LLMClient,
    meter: CostMeter,
    query: str,
    model: str = DEFAULT_MODEL,
    n_paths: int = 5000,
    seed: int = 2026,
) -> RunOutcome:
    """NL query → scenario (or clarification) → engine → guarded narration.

    Every model call is metered and recorded. A malformed extraction or a
    narration carrying invented figures is audited and re-raised — neither is
    ever stored or rendered.

    Raises:
        MalformedAgentOutput: If extraction fails validation.
        NarrationRejected: If narration carries a non-engine figure.
        AgentLoopError: On refusal or protocol breach.

    Author: Leif Naess
    """
    plants = load_plants(conn)
    plants_desc = ", ".join(f"{p.plant_id} ({p.name})" for p in plants)
    loop: AgentLoop[Scenario] = AgentLoop(
        client=client,
        model=model,
        meter=meter,
        tools=[_clarify_tool()],
        output_schema=Scenario,
        system_prompt=EXTRACTION_PROMPT.format(plants=plants_desc),
    )
    try:
        extraction = loop.run(query)
    except ClarificationRequested as exc:
        _record_steps(conn, model, loop.last_steps)
        return RunOutcome(
            kind="clarification",
            simulation_id=None,
            result=None,
            narration=None,
            clarification_question=exc.question,
            steps=loop.last_steps,
        )
    except MalformedAgentOutput as exc:
        logger.exception("scenario extraction rejected")
        record_rejected_run(conn, "simulation", str(exc), model, loop.last_steps)
        raise
    steps = list(extraction.steps)

    scenario = extraction.draft
    spec = ScenarioSpec(
        shock_variable=scenario.shock_variable,
        magnitude=scenario.magnitude,
        horizon_quarters=scenario.horizon_quarters,
        plant_ids=scenario.plant_ids,
    )
    result = simulate(plants, spec, n_paths=n_paths, seed=seed)

    # Scenario inputs are quotable too — the exec's own "40%" must not be
    # rejected as an invented figure.
    allowed = allowed_figures(result) + [
        spec.magnitude,
        spec.magnitude * 100.0,
    ]
    figures_text = "\n".join(f"- {name}" for name in _figure_lines(result))
    narration, narration_step = _call_text(
        client,
        model,
        meter,
        NARRATION_PROMPT.format(
            scenario=json.dumps(asdict(spec)), figures=figures_text
        ),
    )
    steps.append(narration_step)
    try:
        validate_narration(narration, allowed)
    except NarrationRejected as first_rejection:
        # One retry with the rejection fed back — the guard stays hard, the
        # narrator gets a second chance to comply. The feedback deliberately
        # does NOT quote the offending number: the first retry attempt echoed
        # it back ("...removed the X reference") and was rejected again.
        logger.warning(
            "narration rejected once (%s), draft was: %.300s",
            first_rejection,
            narration,
        )
        narration, retry_step = _call_text(
            client,
            model,
            meter,
            NARRATION_PROMPT.format(
                scenario=json.dumps(asdict(spec)), figures=figures_text
            )
            + (
                "\n\nYour previous draft was rejected because it contained a "
                "number that is not in the figures list (a derived or invented "
                "value). Rewrite the summary using only figures from the list, "
                "and do not refer to the rejected number in any way."
            ),
        )
        steps.append(retry_step)
        try:
            validate_narration(narration, allowed)
        except NarrationRejected as exc:
            logger.exception("narration rejected twice")
            record_rejected_run(conn, "simulation", str(exc), model, steps)
            raise

    simulation_id = record_simulation(
        conn, query, asdict(spec), asdict(result), narration
    )
    _record_steps(conn, model, steps)
    return RunOutcome(
        kind="simulation",
        simulation_id=simulation_id,
        result=result,
        narration=narration,
        clarification_question=None,
        steps=steps,
    )


def _figure_lines(result: SimulationResult) -> list[str]:
    """Named figures for the narration prompt.

    Author: Leif Naess
    """
    lines = [
        f"baseline mean margin: {result.baseline.mean:.0f} NOK",
        f"baseline p5/p95: {result.baseline.p5:.0f} / {result.baseline.p95:.0f} NOK",
        f"shocked mean margin: {result.shocked.mean:.0f} NOK",
        f"shocked p5/p95: {result.shocked.p5:.0f} / {result.shocked.p95:.0f} NOK",
        f"delta mean: {result.delta_mean:.0f} NOK",
        f"probability of negative margin: {result.prob_negative_shocked * 100:.1f} %",
        f"paths: {result.n_paths}, horizon: {result.horizon_quarters} quarters",
    ]
    lines += [
        f"per-plant delta {pid}: {delta:.0f} NOK"
        for pid, delta in result.per_plant_delta_mean.items()
    ]
    return lines


def _call_text(
    client: LLMClient, model: str, meter: CostMeter, prompt: str
) -> tuple[str, StepCost]:
    """One plain text model call (no tools), metered.

    Author: Leif Naess
    """
    resp = client.messages.create(
        model=model,
        max_tokens=1024,
        messages=[{"role": "user", "content": prompt}],
    )
    usage = TokenUsage(
        input_tokens=resp.usage.input_tokens,
        output_tokens=resp.usage.output_tokens,
        cache_read_input_tokens=getattr(resp.usage, "cache_read_input_tokens", 0) or 0,
    )
    step = StepCost(usage=usage, cost_nok=meter.add(usage, model))
    if resp.stop_reason == "refusal":
        raise AgentRefusedError("model refused the narration request")
    text = "".join(b.text for b in resp.content if b.type == "text")
    if not text.strip():
        raise AgentProtocolError("narration call produced no text")
    return text, step


def _record_steps(conn: psycopg.Connection, model: str, steps: list[StepCost]) -> None:
    """Persist metered steps (no draft linkage in app-003).

    Author: Leif Naess
    """
    for step in steps:
        record_agent_step(conn, model, step.usage, step.cost_nok, draft_id=None)
