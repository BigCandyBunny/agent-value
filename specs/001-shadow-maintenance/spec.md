# Sprint 001 — Shadow Maintenance Planner + shared chassis

Status: done   Updated: 2026-08-30

## Outcome

A prospect watches a live local demo: synthetic vibration/temperature telemetry on a fleet of
rotating equipment degrades, an anomaly fires, and the agent drafts a complete work order — root
cause hypothesis, repair steps citing the (synthetic) equipment manual, parts list — which the
human approves or rejects from a HITL gate with the full provenance trail expanded. This sprint
also delivers the chassis every later sprint reuses.

## Acceptance criteria

- [x] One command (`make demo` or `uv run demo`) seeds Postgres with deterministic synthetic data and serves backend + frontend locally
- [x] Synthetic telemetry generator produces physically plausible degradation curves (bearing wear → rising vibration RMS envelope, defect adding in quadrature with exponential growth; seal wear → temperature drift), seeded and reproducible
- [x] Threshold breach triggers the agent; the drafted work order cites specific telemetry windows and manual sections (provenance panel shows retrieved chunks + prompt)
- [x] Approve/reject gate: no work-order state change and no downstream artifact without an explicit human approve; every decision writes an audit row
- [x] Agent output is Pydantic-validated; a malformed model response is rejected and logged, never rendered
- [x] Chassis components (HITL gate, provenance panel, audit logger, data seeder, cost meter) live in a shared package importable by later sprints
- [x] Live cost meter: every agent draft displays its model cost in NOK (from `response.usage` token counts × current list prices), and a per-session running total is visible in the UI
- [x] pytest green: schema validation, trigger logic, gate invariant (side-effect impossible pre-approval)
- [x] `docs/demos/001-shadow-maintenance.md`: 10-minute demo script ending on the mapped offer — 2-week Process Suitability Assessment → 6-week shadow-agent pilot

## Scope / non-goals

- In: chassis + one vertical demo, English UI with Norwegian-flavoured asset data
- Out: real SCADA/ERP integration, mobile UI, multi-language, model fine-tuning, auth

## Approach

Monorepo layout: `chassis/` (Python package + Vue component lib), `apps/001_maintenance/`.
Telemetry synthesis in numpy from simple degradation models — this is the credibility centrepiece
for a process-industry audience, so it gets real physics, not random walks. Manual corpus: 5–10
synthetic equipment-manual excerpts in Postgres/pgvector. Agent loop: single agent, three tool
calls (query telemetry, retrieve manual, check parts stock), one Pydantic-schema'd draft out.

## Tasks

- [x] Chassis: Postgres schema (assets, telemetry, drafts, decisions, audit), seeder, agent-step logger
- [x] Telemetry generator with degradation models + tests
- [x] Agent loop with tool definitions and output schema + tests
- [x] Vue: fleet view, split-screen asset view (telemetry left, draft right), HITL gate, provenance panel
- [x] Demo script + offer one-pager

## Verification

`make demo`, walk the demo script end-to-end; run pytest; kill the model key mid-demo to show the
malformed-output path fails safe.

## Decisions & learnings (living log)

- 2026-08-30 (live smoke): First real run against claude-sonnet-5. Measured: 19 s wall, 5 API
  calls, **0.4940 NOK** per draft at FX 10.4 — the öre-per-draft pitch number is now measured, not
  estimated. The agent found the injected bearing-wear fault, ran a visible differential diagnosis
  (queried two telemetry windows; searched imbalance and misalignment before concluding), cited
  real manual sections on every step, stock-checked SKF-6205, confidence 0.72. Gap for the demo
  script: it skipped the §1.1 lockout step — add "always begin with the applicable safety
  procedure" to the system prompt before the demo.
- 2026-08-30 (live smoke): The identity-linked API key needs an `anthropic-workspace-id` header;
  the plain SDK client never sends one (only the WIF flow reads ANTHROPIC_WORKSPACE_ID), so
  main.py passes it via default_headers when the env var is set, and demo.sh sources .env.
- 2026-08-30 (close): Telemetry criterion reworded to what was built and shown: the demo's trend
  view uses the RMS envelope; spectral harmonics would render invisibly there. Spectral synthesis
  becomes worth building only if a future demo adds a spectrum panel. Sprint closed with all 14
  criteria ticked; measured live twice against claude-sonnet-5.
- 2026-08-30: Safety-step prompt line added and verified live: the first repair step is now the
  §1.1 lockout procedure (second measured run: 4 calls, 0.3890 NOK). Demo script written with
  both measured runs quoted (0.39–0.49 NOK, ~19 s); it closes on the assessment→pilot offer and
  carries the four objections with their in-product answers.
- 2026-08-30 (live smoke): The run tripped a real bug: ensure_seeded gated all seeding on the
  assets count, and a pytest run had left manuals populated with assets empty → unique-key
  violation on startup. Fixed by gating each table on its own emptiness; regression test
  `test_ensure_seeded_repairs_partial_state`. The live path finds what the suite cannot — that is
  the argument for this criterion existing.

- 2026-08-30: Sprints run sequentially on one chassis, not as five parallel builds — a one-person
  consultancy cannot maintain five stacks, and "one person, five apps, one chassis" is itself the
  sales evidence. Chassis cost lands here, so 001 is the longest sprint by design.
- 2026-08-30: Direct `anthropic` SDK instead of LangGraph/CrewAI (source notes proposed both plus
  AutoGen): single-agent loops with schema-validated steps need no orchestrator, and every removed
  dependency is one fewer probabilistic seam — the van Hurne compounding-reliability critique in
  the source notes argues for this, not for more framework.
- 2026-08-30: `Eigenwise/atomic-agents` assessed as an alternative (compatible: Instructor+Pydantic,
  schema-in/schema-out, deterministic chaining) and rejected — its value to us is a ~150–200 LOC
  schema-validated call wrapper we'd rather own, and its Instructor layer mediates native Anthropic
  features (structured outputs, caching, thinking) and adds a debug hop during live demos. Decision
  confirmed by Leif.
- 2026-08-30: Cost meter added to the chassis: each draft shows its model cost in NOK from
  `response.usage`, plus a session running total. Rationale: API cost was raised as a possible
  showstopper; the measured answer (öre per drafted work order) is stronger shown live in the UI
  than argued in a slide — it pre-empts the objection in the room.
- 2026-08-30: Sprint started. Package dir is `apps/m001_maintenance/` (spec said
  `apps/001_maintenance/` — a leading digit is not importable). uv-managed Python 3.13.12.
- 2026-08-30: Telemetry v1 models the vibration RMS *envelope* (defect adds in quadrature with
  baseline, exponential growth), not spectral harmonics. Enough for the demo's trend view; only
  synthesize frequency content if the UI grows a spectrum panel — do not tick the telemetry
  criterion until that wording is resolved (implement or reword).
- 2026-08-30: Agent-facing schemas use `extra="forbid"` — a model response carrying an
  `approved: true` field is rejected at validation, so the HITL gate invariant starts in the
  schema, not the UI. Regression test covers it (`test_unexpected_extra_field_raises`).
- 2026-08-30: FX rate for the cost meter is a required argument, never a hardcoded default — a
  baked-in stale USD→NOK rate would display wrong prices with full confidence.
- 2026-08-30: Postgres layer. DB runs in docker (`compose.yaml`, pgvector:pg16 image so the manual
  corpus needs no image swap later) on 127.0.0.1:5436 — 5432/5435/6380 are taken by another stack
  on this host. The database is disposable by design: tests drop and recreate the schema, and the
  seeder rebuilds everything deterministically (per-asset seeds derived from one base seed), so
  there is no migration story and must never be one for demo data.
- 2026-08-30: Gate invariant in the DB layer: `record_decision` is the only code path that flips a
  draft's status, and it writes decision + status + audit row in one transaction, with
  `FOR UPDATE` and a UNIQUE decision-per-draft constraint so a double decision fails at both the
  app and schema level. An unreachable test DB fails the suite loudly rather than skipping —
  a green run must mean the DB layer actually ran.
- 2026-08-30: Agent loop is a generic chassis component (`chassis/agentloop.py`) — apps supply
  tools, prompts, and a Pydantic output schema; this is the reuse seam for sprints 002–005. The
  model returns its draft by calling a `submit_draft` tool whose input_schema is the Pydantic
  `model_json_schema()`, so the whole exchange stays in tool-use space and validation reuses the
  agentio boundary. The loop keeps `last_steps` across a failed run: a rejected submission still
  cost money and still lands in agent_steps, with an `agent_output_rejected` audit row and no draft.
- 2026-08-30: Manual retrieval is Postgres FTS (tsvector), not pgvector — Anthropic has no
  embeddings API, FTS is deterministic, and the corpus is six sections. Revisit only if a real
  corpus outgrows it. Manual content is loudly fictional (P-100 series) so it cannot read as a
  real OEM's manual.
- 2026-08-30: DEFAULT_MODEL is `claude-sonnet-5` per the agreed cost posture (öre per draft, live
  cost meter); it is one constant in `apps/m001_maintenance/agent.py` — flip to `claude-opus-5`
  if draft quality on the live API disappoints.
- 2026-08-30: Vue frontend built (create-vue scaffold on Vite; oxlint pin fixed by hand, Node 20
  works despite the engines field). Demo backend runs on port 8001 — 8000 is taken by the aios
  stack on this host, and its auth wall answering our smoke test was the tell. End-to-end smoke
  verified piecewise: seeded API on 8001, Vite on 5173 proxying /api. TDD miss to flag: format.ts,
  client.ts and ensure_seeded were written before their tests (components had proper red first).
- 2026-08-30: Provenance is now persisted (jsonb on drafts) — it was only in-memory on
  AgentResult, which would have left the provenance panel with nothing to show after a restart.
  API layer is dependency-injected via ApiSettings (conn factory, model-client factory, FX rate),
  so the full HTTP surface is tested against the real DB with a scripted model client. Fleet
  status has three values — ok/alert/no-data — because an asset without telemetry must never
  render as healthy. The 502 path is tested to leak nothing of a rejected payload into the
  response body.
