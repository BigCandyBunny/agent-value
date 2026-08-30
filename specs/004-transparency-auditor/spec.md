# Sprint 004 — Åpenhetsloven Supply-Chain Transparency Auditor

Status: done   Updated: 2026-08-30

## Outcome

A compliance lead loads a synthetic supplier portfolio and watches the agent build a risk-ranked
due-diligence exposure map (sector, geography, tier-2 links) and draft the annual Åpenhetsloven
due-diligence statement — with every sentence in the draft traceable to a specific source row or
document in the provenance panel, and human sign-off required per section.

## Acceptance criteria

- [x] Synthetic portfolio: ~80 suppliers with country, sector, certifications, tier-2 relations, plus a handful of planted red flags
- [x] Agent produces a risk ranking with stated reasons; every planted red flag is surfaced (recall test) and no clean supplier is flagged high-risk without a cited reason
- [x] Drafted due-diligence statement in which each claim carries a source reference resolvable in the provenance panel; a claim without a source fails validation and is not rendered
- [x] Section-by-section HITL sign-off using the chassis gate; unsigned sections are watermarked DRAFT
- [x] pytest green; `docs/demos/004-transparency-auditor.md` demo script ending on the mapped offer — Åpenhetsloven readiness review (fixed-price, 2 weeks)
- [x] Demo script includes the explicit disclaimer framing: work-product support for the client's own compliance process, not legal advice

## Scope / non-goals

- In: risk mapping, statement drafting, provenance-per-claim
- Out: contract clause rewriting (dropped — see log), regulatory feed monitoring, real registry/ESG API integration (upsell), any legal-opinion output

## Approach

`apps/004_transparency/` on the chassis. Claim-with-source is the engineering novelty: the output
schema requires `(claim, source_ref)` pairs and the validator rejects orphans — hallucination
handled structurally, not by prompt begging.

## Tasks

- [x] Portfolio schema + seeder with planted red flags
- [x] Risk-ranking agent + recall/precision tests against the plants
- [x] Statement drafter with claim-source schema + orphan-rejection tests
- [x] Vue: exposure map, statement view with per-claim source popovers, section sign-off
- [x] Demo script + offer one-pager

## Verification

Demo script; pytest; click three random claims live and resolve each to its source row.

## Decisions & learnings (living log)

- 2026-08-30 (close): Sprint closed, all criteria ticked. Demo script leads with the
  no-source-no-render contract, makes the disclaimer a verbatim opening line (it is the
  positioning, not a hedge), uses both live validator catches as the trust proof — including
  saying to the prospect's face that ref-relevance checking is the next maturity step — and
  closes on the fixed-price two-week readiness review with a keep-the-results exit. Fourth app
  on the chassis, one day of sessions.

- 2026-08-30 (rehearsal, part 2): Leif's suggestion — enforce JSON at the API instead of
  patching downstream — became the real fix: `strict: true` on the chassis submit tool
  (structured outputs, GA, supported on claude-sonnet-5). Strict mode rejects numeric bounds /
  minLength / minItems>1, so the schema sent to the API goes through the SDK's
  `transform_schema` (constraints become description hints; every bound stays enforced app-side
  by validate_output — 004's `sections` min/max 3 moved fully into its model_validator). The
  double-encoded shape is now impossible at the source; the agentio unwrap remains as
  defense-in-depth. Verified live on all five apps (001 0.996, 002 0.398, 003 0.077, 004 0.505,
  005 0.192+0.107 NOK). Same session: tests moved to their own database (`agent_value_test`,
  created by an initdb script — one `make reset` applies it) after the shared-DB partial-state
  class caused three demo incidents in one day; the "never run tests mid-demo" caveat is gone.
- 2026-08-30 (rehearsal): The double-encoded submission recurred in Leif's rehearsal — and this
  time on BOTH attempts, so the retry-with-feedback fix was not enough: prompt feedback is a
  mitigation, not a guarantee. Escalated to a structural fix in the chassis
  (`chassis/agentio.py`): before rejecting, `validate_output` attempts one deterministic,
  lossless unwrap of a JSON-string-encoded field (or the whole object stuffed into one field),
  logged as a repair, result still schema-checked. Every app inherits it; the 004 retry tests
  were rewritten to the new contract (repairable → fixed first try; unrepairable prose → still
  retried, then rejected). Verified live: statement drafted 20.7 s / 0.405 NOK.
- 2026-08-30 (live): Two model-facing findings, each now a regression test — the live run earns
  its keep for the fourth sprint running. (1) The first draft passed validation with all five
  flagged suppliers correctly cited, but the organisation section's aggregate claims ("80
  suppliers", "Poland (16)") cited real-but-*irrelevant* supplier rows — the validator proves a
  ref exists, not that it supports the sentence, and the model had no citable ref for
  portfolio-level facts. Fix: a `portfolio:summary` ref resolving to the computed aggregates,
  surfaced in the summary tool output and named in the prompt; the second run cited it for every
  aggregate claim unprompted-beyond-that. Ref-resolvability ≠ ref-relevance is now a stated demo
  point (and claim-support checking is honest upsell territory). (2) The second run's model
  submitted the whole statement as a JSON-encoded *string* under "sections" — a schema failure,
  and the retry only covered claim-validation rejections, so it 502'd. Fix: malformed submissions
  share the same single-retry-with-feedback path. Also learned: the pytest suite drops the shared
  demo schema — don't run tests mid-demo.
- 2026-08-30 (live, final): 21.1 s, 3 calls, **0.4152 NOK** per statement (first run 23.5 s,
  0.4245 NOK; FX 10.4). Verified over live HTTP: section sign-off flips only its own section,
  a second decision 409s, a re-draft supersedes all three sections while keeping the old
  decision history, `/api/resolve` resolves all four ref kinds, the rejected run's cost landed
  in the audit trail, and the 502 leaked nothing of the rejected draft.
- 2026-08-30: Vue (`make demo004`, fourth shell in the shared Vite project; tests first, 11 new).
  The exposure map is HTML bars, not SVG — single measure, single validated hue (#2a78d6, no new
  palette pairs, so no new validator run), score labels in ink, signal reasons + ref chips inline
  per supplier, explicit empty state. `SourcePopover` shows the payload-frozen source text and
  auto-verifies the ref live against `/api/resolve` on first open — a failed live check renders
  loudly (`live check failed: …`), never a silent fall-back to frozen text (the silent-success
  class at the network boundary). Unsigned sections get a rotated DRAFT watermark + dashed border
  that drops only on `approved`; sign-off reuses the chassis `HitlGate` unchanged. One
  `ProvenancePanel` for the whole statement (all three section drafts carry the same run's
  provenance; the head draft supplies it). Eyeball the popover layering in the first rehearsal.
- 2026-08-30: API layer (`/api/portfolio`, `/api/risk`, `POST /api/statement/draft`,
  `GET /api/statement`, per-section `POST /api/drafts/{id}/decision`, `GET /api/resolve?ref=` +
  common router; `make demo004` on port 8004). Tests first this time — 003's TDD miss not
  repeated. `GET /api/statement` returns the newest draft per section (`DISTINCT ON`), so a
  re-draft supersedes prior sections without touching their decision history (tested). The
  rejected-statement path is proven leak-free: 502, the bad ref never in the response, and the
  statement endpoint still empty — "a claim without a source is not rendered" is now an API test,
  not a UI promise. `/api/resolve` re-resolves a ref live against the tables, so the provenance
  panel can prove a citation is a real row, not just frozen text.
- 2026-08-30: Domain core built TDD (`apps/m004_transparency/`: store, risk, schemas, claims,
  agent — 24 tests). The 002 move repeated deliberately: **risk is computed, not opined** — a rule
  engine (`risk.py`, fixed AS_OF so signals never depend on the demo date) fires five signal types
  over the seeded rows, each carrying the source refs that prove it, so "every planted flag
  surfaced" is a recall *test*, not a prompt hope, and precision holds because the 74 generated
  background suppliers are deliberately clean. The agent's job is narrowed to drafting the sourced
  statement; the ranking in the UI will be engine output.
- 2026-08-30: Claim-with-source enforced at two layers: the schema makes an orphan claim malformed
  (`source_refs` min 1, extra=forbid, exactly three sections in order), and `validate_statement`
  rejects any ref that does not resolve against the portfolio tables plus any flagged supplier
  whose evidence goes uncited in risk_findings. One retry with the rejection as feedback — unlike
  003's narration guard, the feedback *names* the bad refs (they are identifiers the model must
  correct, not figures it would parrot). Resolved source text is frozen into each draft payload at
  creation, so the provenance panel shows the evidence as it stood.
- 2026-08-30: Section-by-section HITL maps onto the chassis unchanged: one draft per section
  (subject `stmt-organisation|risk_findings|measures`), so `record_decision`'s one-decision-per-
  draft invariant *is* the per-section sign-off. Agent steps attach to the first section's draft.

- 2026-08-30: Repositioned from the source notes' "contract remediation engine" (rewrite 5,000
  contracts, email amendments) to Åpenhetsloven due-diligence support. Rewriting contracts is
  unauthorized-practice-of-law exposure a solo engineering consultancy cannot carry, and no Nordic
  legal counsel would accept it from one; due-diligence statement drafting is squarely work-product
  the client's own team signs, and the law applies to every larger Norwegian company annually —
  a recurring, dated, budgeted pain.
