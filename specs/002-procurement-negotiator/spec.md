# Sprint 002 — Imperative-Shell Procurement Negotiator

Status: draft   Updated: 2026-08-30

## Outcome

A prospect triggers a synthetic material shortage and watches the agent source alternatives from a
synthetic supplier registry, draft (never send) negotiation emails to several vendors in parallel,
and assemble bids — while a code-level gate provably blocks any bid that violates hard-coded price,
delivery, certification, or ESG constraints stored in Postgres. The procurement manager approves
the winning bid; the audit trail shows every draft and every gate decision.

## Acceptance criteria

- [ ] Synthetic supplier registry (~50 vendors) with price, lead time, certifications, and an ESG/transparency flag modelled on Åpenhetsloven due-diligence status
- [ ] Shortage trigger → agent produces a ranked bid set with drafted outreach emails per vendor (drafts rendered, nothing sent)
- [ ] Gate invariant proven by test: no code path lets the agent mark a bid acceptable when the Postgres constraint check fails — including a test that feeds the agent a "great price, failed ESG" bid and asserts rejection
- [ ] Negotiation-tree view shows parallel vendor threads with per-thread provenance
- [ ] Reuses chassis HITL gate, audit logger, and seeder unchanged (any chassis change is logged here and back-ported)
- [ ] pytest green; `docs/demos/002-procurement-negotiator.md` demo script ending on the mapped offer — procurement shadow pilot for one commodity class

## Scope / non-goals

- In: one shortage scenario, email drafting, constraint gate, ESG screen
- Out: real vendor contact, real registry lookups (Brønnøysundregistrene API is a later upsell), contract generation, payment

## Approach

`apps/002_procurement/` on the chassis. The gate is plain Python against Postgres — the LLM
composes and ranks; deterministic code decides admissibility. ESG flag is the Nordic hook: the
demo line is "the agent cannot buy from a supplier you couldn't defend under Åpenhetsloven."

## Tasks

- [ ] Supplier registry schema + seeder
- [ ] Constraint gate + adversarial tests (bypass attempts)
- [ ] Agent loop: sourcing, drafting, ranking with output schemas
- [ ] Vue: shortage board, negotiation tree, bid comparison with gate verdicts
- [ ] Demo script + offer one-pager

## Verification

Demo script end-to-end; pytest including the gate-bypass tests; show a failed-ESG bid dying at the
gate live.

## Decisions & learnings (living log)

- 2026-08-30: ESG/transparency screening promoted from decoration to the demo's centrepiece —
  Åpenhetsloven accountability is a Norwegian buying trigger the generic source notes undersell.
