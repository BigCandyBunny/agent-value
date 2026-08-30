# Sprint 005 — Retiring-Operator Knowledge Capture

Status: draft   Updated: 2026-08-30

## Outcome

A plant manager sees the agent ingest interview transcripts from a (synthetic) senior operator
nearing retirement, structure them into searchable operational knowledge linked to specific assets,
and then answer a junior technician's free-text troubleshooting question with an answer citing the
exact transcript passages — plus a gap report listing questions the captured knowledge cannot yet
answer, which becomes the agenda for the next interview.

## Acceptance criteria

- [ ] 3+ synthetic operator-interview transcripts (Norwegian-flavoured, tied to sprint 001's asset fleet) with planted unique tacit knowledge ("valve 3 sticks below -15°C, tap the actuator")
- [ ] Ingestion structures transcripts into knowledge entries linked to assets; entries carry transcript spans as sources
- [ ] Junior-tech question → answer citing transcript passages; every planted knowledge item is retrievable by a natural question (recall test)
- [ ] A question outside the captured knowledge yields "not captured" + an entry in the gap report — never an invented procedure (test with out-of-corpus questions)
- [ ] Gap report renders as a proposed interview agenda
- [ ] pytest green; `docs/demos/005-knowledge-capture.md` demo script ending on the mapped offer — knowledge-capture pilot: interview program + deployed assistant for one crew
- [ ] Demo script addresses the works-council/GDPR question head-on: knowledge about assets, not surveillance of people; no performance metrics on individuals

## Scope / non-goals

- In: transcript ingestion, cited Q&A, gap reporting, reuse of 001's asset model
- Out: voice capture, mobile app, LMS/quiz features, org-wide skill mapping (the source notes' L&D platform ambitions — see log)

## Approach

`apps/005_knowledge/` on the chassis. pgvector retrieval over transcript spans; answer schema is
`(answer, [span_refs])` with orphan rejection as in 004. The refusal path is the demo's trust
moment: ask it something nobody taught it, watch it decline and queue the question.

## Tasks

- [ ] Transcript corpus authored with planted knowledge + answer key
- [ ] Ingestion + entry schema + tests
- [ ] Q&A loop with citation schema, refusal path + recall/refusal tests
- [ ] Gap report generator
- [ ] Vue: knowledge browser per asset, Q&A view with span popovers, gap agenda
- [ ] Demo script + offer one-pager

## Verification

Demo script; pytest; live out-of-corpus question to show the refusal path.

## Decisions & learnings (living log)

- 2026-08-30: Repositioned from the source notes' "workforce upskilling mentorship engine" (L&D
  platform, adaptive quizzes, skill mapping) to retiring-operator knowledge capture. The L&D
  platform market is crowded, outside a process-engineering consultancy's credibility, and trips
  Nordic works-council sensitivities about employee measurement; knowledge loss from retiring
  operators is an acute, named pain in Nordic industry demographics and reuses 001's asset model.
