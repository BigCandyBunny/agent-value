"""App-003 agent wiring: NL → scenario extraction, engine run, guarded narration.

The model does two jobs and neither involves arithmetic: it fills the
scenario schema (or asks a clarifying question), and it narrates figures the
engine produced — narration with any other number is rejected.

Author: Leif Naess
"""

import json
import logging
from dataclasses import asdict, dataclass

import psycopg

from apps.m003_simulator.engine import ScenarioSpec, SimulationResult, simulate
from apps.m003_simulator.narration import (
    NarrationRejected,
    allowed_figures,
    validate_narration,
)
from apps.m003_simulator.schemas import ExtractionResponse
from apps.m003_simulator.store import load_plants, record_simulation
from chassis.agentio import MalformedAgentOutput
from chassis.agentloop import (
    AgentLoop,
    AgentProtocolError,
    AgentRefusedError,
    LLMClient,
    StepCost,
)
from chassis.audit import record_agent_step, record_rejected_run
from chassis.costs import CostMeter, TokenUsage

logger = logging.getLogger(__name__)

DEFAULT_MODEL = "claude-sonnet-5"

EXTRACTION_PROMPT = (
    "You translate an executive's strategy question into a structured "
    "simulation scenario for a deterministic Monte Carlo engine. You never "
    "estimate outcomes yourself. If the query names a shock you can map to "
    "the schema, submit the scenario. If it is ambiguous (no magnitude, an "
    "unknown plant, an unsupported variable), submit a clarification_question "
    "instead — never guess. Company plants: {plants}."
)

NARRATION_PROMPT = (
    "Write a 3-5 sentence executive summary of this simulation in plain "
    "business language. Use ONLY the figures listed below, verbatim (you may "
    "round to the same precision shown, use MNOK, or express the probability "
    "in percent). Do not compute or introduce any other number.\n\n"
    "Scenario: {scenario}\nFigures:\n{figures}"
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
    loop: AgentLoop[ExtractionResponse] = AgentLoop(
        client=client,
        model=model,
        meter=meter,
        tools=[],
        output_schema=ExtractionResponse,
        system_prompt=EXTRACTION_PROMPT.format(plants=plants_desc),
    )
    try:
        extraction = loop.run(query)
    except MalformedAgentOutput as exc:
        logger.exception("scenario extraction rejected")
        record_rejected_run(conn, "simulation", str(exc), model, loop.last_steps)
        raise
    steps = list(extraction.steps)

    if extraction.draft.clarification_question is not None:
        _record_steps(conn, model, steps)
        return RunOutcome(
            kind="clarification",
            simulation_id=None,
            result=None,
            narration=None,
            clarification_question=extraction.draft.clarification_question,
            steps=steps,
        )

    scenario = extraction.draft.scenario
    if scenario is None:  # unreachable per schema validator; belt and braces
        raise MalformedAgentOutput("extraction carried neither scenario nor question")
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
    except NarrationRejected as exc:
        logger.exception("narration rejected")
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
