# Sprint 004 — Åpenhetsloven Supply-Chain Transparency Auditor

Status: draft   Updated: 2026-08-30

## Outcome

A compliance lead loads a synthetic supplier portfolio and watches the agent build a risk-ranked
due-diligence exposure map (sector, geography, tier-2 links) and draft the annual Åpenhetsloven
due-diligence statement — with every sentence in the draft traceable to a specific source row or
document in the provenance panel, and human sign-off required per section.

## Acceptance criteria

- [ ] Synthetic portfolio: ~80 suppliers with country, sector, certifications, tier-2 relations, plus a handful of planted red flags
- [ ] Agent produces a risk ranking with stated reasons; every planted red flag is surfaced (recall test) and no clean supplier is flagged high-risk without a cited reason
- [ ] Drafted due-diligence statement in which each claim carries a source reference resolvable in the provenance panel; a claim without a source fails validation and is not rendered
- [ ] Section-by-section HITL sign-off using the chassis gate; unsigned sections are watermarked DRAFT
- [ ] pytest green; `docs/demos/004-transparency-auditor.md` demo script ending on the mapped offer — Åpenhetsloven readiness review (fixed-price, 2 weeks)
- [ ] Demo script includes the explicit disclaimer framing: work-product support for the client's own compliance process, not legal advice

## Scope / non-goals

- In: risk mapping, statement drafting, provenance-per-claim
- Out: contract clause rewriting (dropped — see log), regulatory feed monitoring, real registry/ESG API integration (upsell), any legal-opinion output

## Approach

`apps/004_transparency/` on the chassis. Claim-with-source is the engineering novelty: the output
schema requires `(claim, source_ref)` pairs and the validator rejects orphans — hallucination
handled structurally, not by prompt begging.

## Tasks

- [ ] Portfolio schema + seeder with planted red flags
- [ ] Risk-ranking agent + recall/precision tests against the plants
- [ ] Statement drafter with claim-source schema + orphan-rejection tests
- [ ] Vue: exposure map, statement view with per-claim source popovers, section sign-off
- [ ] Demo script + offer one-pager

## Verification

Demo script; pytest; click three random claims live and resolve each to its source row.

## Decisions & learnings (living log)

- 2026-08-30: Repositioned from the source notes' "contract remediation engine" (rewrite 5,000
  contracts, email amendments) to Åpenhetsloven due-diligence support. Rewriting contracts is
  unauthorized-practice-of-law exposure a solo engineering consultancy cannot carry, and no Nordic
  legal counsel would accept it from one; due-diligence statement drafting is squarely work-product
  the client's own team signs, and the law applies to every larger Norwegian company annually —
  a recurring, dated, budgeted pain.
