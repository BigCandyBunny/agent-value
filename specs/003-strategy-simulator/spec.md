# Sprint 003 — Strategy Simulator (NL in, deterministic Monte Carlo out)

Status: done   Updated: 2026-08-30

## Outcome

An executive types "simulate a 40% Nord Pool spot price increase on our two plants next quarter"
and gets back a margin distribution, sensitivity chart, and plain-language summary — where the LLM
only extracts structured scenario parameters and narrates results, and all arithmetic runs in a
seeded numpy Monte Carlo engine. Re-running the same query reproduces the same numbers exactly.

## Acceptance criteria

- [x] Synthetic company model: two plants with energy contracts, cost structure, and P&L, seeded
- [x] NL query → Pydantic scenario object (shock variable, magnitude, horizon, scope); ambiguous queries produce a clarifying question, not a guess
- [x] Monte Carlo engine (numpy, ≥5,000 paths, fixed seed) computes distributions; a repeated identical query yields bit-identical statistics
- [x] Test proving no numeric in the UI originates from LLM text — narration is generated *from* the engine output and every figure in it is cross-checked against engine values
- [x] Side-by-side view: baseline vs simulated margins, sensitivity tornado, downloadable summary
- [x] pytest green; `docs/demos/003-strategy-simulator.md` demo script ending on the mapped offer — half-day strategy stress-test workshop on the client's own cost model

## Scope / non-goals

- In: energy-price and tariff shock scenarios against the synthetic model
- Out: live Nord Pool feed (upsell), multi-company data, optimisation/prescription, macro forecasting

## Approach

`apps/003_simulator/` on the chassis. This is the demo where the consultancy's numerical-analysis
pedigree shows: the pitch line is "the model never does arithmetic — it fills in a schema and a
solver does the math." Engine first (pure, tested), extraction second, narration last.

## Tasks

- [x] Company/cost model schema + seeder
- [x] Monte Carlo engine + property tests (seed reproducibility, moment sanity)
- [x] NL → scenario extraction with clarification path + tests
- [x] Narration generator with figure cross-check + tests
- [x] Vue: query box, distribution/sensitivity charts, baseline comparison
- [x] Demo script + offer one-pager

## Verification

Demo script; pytest; run the same query twice live to show identical output; feed a vague query to
show the clarification path.

## Decisions & learnings (living log)

- 2026-08-30 (close): Sprint closed, all criteria ticked. Demo script leads with the
  no-LLM-arithmetic contract, uses the validator-vs-model war story as the trust proof, and
  closes on the half-day stress-test workshop with a keep-the-results-either-way exit. Third app
  on the chassis, one day of sessions.
- 2026-08-30 (live): The live model broke the design four ways before succeeding, each fixed with
  a regression test — this log entry is demo material. (1) The XOR extraction schema (scenario |
  clarification in one object) made Sonnet nest the payload; replaced with a flat Scenario submit
  plus a run-ending ask_clarification tool. (2) The seeded company lost money at baseline
  (-2.3 MNOK/q) — economics reworked to +3.6 MNOK/q baseline that a 40% shock cuts to +0.7 with
  P(negative)=25%. (3) The narration guard's parser could not read "3,589,143 NOK" (US grouping)
  and rejected the model for quoting the exact engine figure; parser now handles comma/dot/space
  grouping with dual readings for ambiguous "1,234", magnitude-only matching (prose carries
  direction in words), and half-printed-decimal tolerance so a rounded "2.9 MNOK" passes.
  (4) "95th percentile" was rejected as an invented figure — percentile labels (5/50/95/90) are
  structure, now allowed. Also: narration retry feedback must NOT quote the rejected number — the
  model echoes it back; and rejected drafts are logged truncated for diagnosis.
- 2026-08-30 (live, final): 5.9 s, 2 calls, **0.0777 NOK** per simulation — the cheapest demo of
  the suite. Narration passed the guard first try with six engine figures quoted verbatim; the
  vague query drew a model-authored clarifying question (0.0413 NOK); two live runs returned
  bit-identical statistics through the full HTTP stack.

- 2026-08-30: Sprint started; engine + extraction + narration guard built TDD (14 engine property
  tests: bit-identical seeds, zero-magnitude == baseline exactly via shared normal draws with the
  mean pinned to 1+magnitude, hedging dampens the shock, scope isolates plants, tornado is the
  isolated per-variable effect with others deterministic). Extraction submits either a Scenario
  or a clarification_question — a Pydantic XOR validator makes "both" malformed. Narration guard:
  numeric tokens parsed (Norwegian/English formats, MNOK/kNOK/percent scales) and each must
  match an engine figure within 0.5% or be a structural integer ≤ 12. Wiring test immediately
  caught a real gap: the exec's own scenario inputs ("40%") must be quotable — allowed set now
  includes scenario parameters, not just engine outputs. The stored result is asserted equal to
  a direct engine run: the model contributed parameters only.
- 2026-08-30: API layer (`/api/plants`, `/api/simulate`, `/api/simulations` history + common
  router; `make demo003` on port 8003). The 502 path is tested to leak nothing of a rejected
  narration; repeated identical queries return identical statistics through the full HTTP stack.
  TDD miss to flag: api.py was written before test_api003.py (tests followed in the same slice
  and caught two test-side bugs). The clarification flow surfaces as kind=clarification with the
  question — no engine run, no simulation row.
- 2026-08-30: Vue (`make demo003`, third shell in the shared Vite project). Chart forms chosen
  per the dataviz method: the p5/mean/p95 comparison is an interval plot (two bands + mean
  ticks), not histograms — the job is comparing two summaries; the tornado is diverging bars
  around a zero line sorted by |impact|. Palette validated with the six-checks script: blue/orange
  categorical pair (ΔE 24.7 worst-case CVD) and blue/red diverging pair, both PASS on the light
  surface; values labeled in ink tokens, never series color. Download-summary produces a client-
  side Markdown file quoting engine figures only. Visual pass done via mounted tests + local
  smoke; eyeball the rendered charts in the first `make demo003` rehearsal.
- 2026-08-30: LLM-as-parameterizer, never LLM-as-calculator, elevated to the sprint's headline —
  it is the strongest trust argument in the whole suite for a technical Nordic buyer and matches
  the source notes' own "don't let the LLM guess the math" aside, which they then bury.
