# Sprint 003 — Strategy Simulator (NL in, deterministic Monte Carlo out)

Status: draft   Updated: 2026-08-30

## Outcome

An executive types "simulate a 40% Nord Pool spot price increase on our two plants next quarter"
and gets back a margin distribution, sensitivity chart, and plain-language summary — where the LLM
only extracts structured scenario parameters and narrates results, and all arithmetic runs in a
seeded numpy Monte Carlo engine. Re-running the same query reproduces the same numbers exactly.

## Acceptance criteria

- [ ] Synthetic company model: two plants with energy contracts, cost structure, and P&L, seeded
- [ ] NL query → Pydantic scenario object (shock variable, magnitude, horizon, scope); ambiguous queries produce a clarifying question, not a guess
- [ ] Monte Carlo engine (numpy, ≥5,000 paths, fixed seed) computes distributions; a repeated identical query yields bit-identical statistics
- [ ] Test proving no numeric in the UI originates from LLM text — narration is generated *from* the engine output and every figure in it is cross-checked against engine values
- [ ] Side-by-side view: baseline vs simulated margins, sensitivity tornado, downloadable summary
- [ ] pytest green; `docs/demos/003-strategy-simulator.md` demo script ending on the mapped offer — half-day strategy stress-test workshop on the client's own cost model

## Scope / non-goals

- In: energy-price and tariff shock scenarios against the synthetic model
- Out: live Nord Pool feed (upsell), multi-company data, optimisation/prescription, macro forecasting

## Approach

`apps/003_simulator/` on the chassis. This is the demo where the consultancy's numerical-analysis
pedigree shows: the pitch line is "the model never does arithmetic — it fills in a schema and a
solver does the math." Engine first (pure, tested), extraction second, narration last.

## Tasks

- [ ] Company/cost model schema + seeder
- [ ] Monte Carlo engine + property tests (seed reproducibility, moment sanity)
- [ ] NL → scenario extraction with clarification path + tests
- [ ] Narration generator with figure cross-check + tests
- [ ] Vue: query box, distribution/sensitivity charts, baseline comparison
- [ ] Demo script + offer one-pager

## Verification

Demo script; pytest; run the same query twice live to show identical output; feed a vague query to
show the clarification path.

## Decisions & learnings (living log)

- 2026-08-30: LLM-as-parameterizer, never LLM-as-calculator, elevated to the sprint's headline —
  it is the strongest trust argument in the whole suite for a technical Nordic buyer and matches
  the source notes' own "don't let the LLM guess the math" aside, which they then bury.
