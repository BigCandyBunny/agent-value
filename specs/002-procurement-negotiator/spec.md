# Sprint 002 — Imperative-Shell Procurement Negotiator

Status: done   Updated: 2026-08-30

## Outcome

A prospect triggers a synthetic material shortage and watches the agent source alternatives from a
synthetic supplier registry, draft (never send) negotiation emails to several vendors in parallel,
and assemble bids — while a code-level gate provably blocks any bid that violates hard-coded price,
delivery, certification, or ESG constraints stored in Postgres. The procurement manager approves
the winning bid; the audit trail shows every draft and every gate decision.

## Acceptance criteria

- [x] Synthetic supplier registry (~50 vendors) with price, lead time, certifications, and an ESG/transparency flag modelled on Åpenhetsloven due-diligence status
- [x] Shortage trigger → agent produces a ranked bid set with drafted outreach emails per vendor (drafts rendered, nothing sent)
- [x] Gate invariant proven by test: no code path lets the agent mark a bid acceptable when the Postgres constraint check fails — including a test that feeds the agent a "great price, failed ESG" bid and asserts rejection
- [x] Negotiation-tree view shows parallel vendor threads with per-thread provenance
- [x] Reuses chassis HITL gate, audit logger, and seeder unchanged (any chassis change is logged here and back-ported)
- [x] pytest green; `docs/demos/002-procurement-negotiator.md` demo script ending on the mapped offer — procurement shadow pilot for one commodity class

## Scope / non-goals

- In: one shortage scenario, email drafting, constraint gate, ESG screen
- Out: real vendor contact, real registry lookups (Brønnøysundregistrene API is a later upsell), contract generation, payment

## Approach

`apps/002_procurement/` on the chassis. The gate is plain Python against Postgres — the LLM
composes and ranks; deterministic code decides admissibility. ESG flag is the Nordic hook: the
demo line is "the agent cannot buy from a supplier you couldn't defend under Åpenhetsloven."

## Tasks

- [x] Supplier registry schema + seeder
- [x] Constraint gate + adversarial tests (bypass attempts)
- [x] Agent loop: sourcing, drafting, ranking with output schemas
- [x] Vue: shortage board, negotiation tree, bid comparison with gate verdicts
- [x] Demo script + offer one-pager

## Verification

Demo script end-to-end; pytest including the gate-bypass tests; show a failed-ESG bid dying at the
gate live.

## Decisions & learnings (living log)

- 2026-08-30: ESG/transparency screening promoted from decoration to the demo's centrepiece —
  Åpenhetsloven accountability is a Norwegian buying trigger the generic source notes undersell.
- 2026-08-30: Sprint started. Chassis changed and back-ported (the spec anticipated this):
  `drafts.asset_id` → generic `subject_id` (001's drafts were asset-bound; 002's subjects are
  commodities), and the rejected-run bookkeeping (audit row + step costs, payload never stored)
  extracted to `chassis.audit.record_rejected_run` — 001 refactored onto it, full suite green
  (99). 001's API JSON kept `asset_id` as a key, so its frontend is untouched.
- 2026-08-30: Gate design decisions, each with an adversarial test: verdicts are computed from
  the registry row and constraints table, never from agent claims — the proposal schema forbids
  a `gate_verdict` field, so a forged verdict is rejected at validation; code (not the agent)
  selects the winner as the first gate-passing bid in the agent's ranking — the test plants the
  ESG-flagged cheapest bid at rank 1 and asserts it is not selected; a missing constraints row
  raises (absence is not permission); ESG status 'unknown' fails a verified-required commodity
  (absence is not verification); price exactly at max passes, one øre over fails.
- 2026-08-30: API layer. The drafts/costs HTTP surface is now a chassis router
  (`chassis/webapi.py`) mounted by both apps — 001 refactored onto it, and its list/detail JSON
  key became `subject_id` (frontend updated, one line). The 002 decision endpoint re-checks
  `assert_acceptable` at approval time — constraints can change between draft and decision, and
  the test tightens max price after sourcing and asserts the approval 409s with the draft still
  pending. Approving a draft with no gate-passing bid is 409; rejection reopens the shortage.
- 2026-08-30 (close): Sprint closed, all criteria ticked. Demo script written around the
  blocked-bid moment and the decision-time re-check; it closes on the 4–6-week procurement
  shadow pilot and carries the "model behaviour is not a control; a database constraint is"
  line as the anchor answer. Elapsed sprint time: one day of sessions on the 001 chassis —
  itself a pitch data point (second app materially cheaper than the first).
- 2026-08-30 (live): Two measured runs on claude-sonnet-5. First run (~25 s, 2 calls,
  0.3503 NOK): the model read constraints first and proposed only compliant bids — correct
  procurement behaviour, but the gate's blocked-bid demo moment never fired. Prompt line added:
  always include the cheapest offer even when a gate block is expected, so the buyer sees the
  exclusion. Second run (0.4066 NOK): four bids, qingdao's 310 NOK ranked and BLOCKED with the
  transparency reason attached, nordisk selected by code, approve resolved the shortage with a
  clean audit trail. Lesson worth keeping: a well-prompted model makes the gate look redundant —
  the gate is there for the day it isn't, and the demo must show both.
- 2026-08-30: Vue. One Vite project carries both demos: `VITE_APP` selects the shell
  (AppMaintenance/AppProcurement), `VITE_API_TARGET` the proxy (8001/8002), so
  `./scripts/demo.sh procurement` / `make demo002` runs app 002 with the same toolchain and the
  shared component library (StatusPill, CostMeter, HitlGate, ProvenancePanel reused unchanged).
  New components mounted-tested: BidTable (gate verdict chips, code-selected winner marked, and
  an explicit "no bid passed the gate" notice) and NegotiationTree (thread per vendor, email
  drafts flagged "draft — not sent", per-thread rationale + gate reasons, selected-by-gate
  badge). Smoke: 002 backend seeds and serves the board; Vite proxies it in procurement mode.
  cheapest-but-flagged, slow, uncertified, fast-premium, unknown-ESG) + 45 deterministic
  generated rows; constraints per commodity in Postgres (SKF-6205: ≤800 NOK, ≤14 d, ISO9001,
  ESG verified).
