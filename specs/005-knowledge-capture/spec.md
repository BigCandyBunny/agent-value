# Sprint 005 — Retiring-Operator Knowledge Capture

Status: done   Updated: 2026-08-30

## Outcome

A plant manager sees the agent ingest interview transcripts from a (synthetic) senior operator
nearing retirement, structure them into searchable operational knowledge linked to specific assets,
and then answer a junior technician's free-text troubleshooting question with an answer citing the
exact transcript passages — plus a gap report listing questions the captured knowledge cannot yet
answer, which becomes the agenda for the next interview.

## Acceptance criteria

- [x] 3+ synthetic operator-interview transcripts (Norwegian-flavoured, tied to sprint 001's asset fleet) with planted unique tacit knowledge ("valve 3 sticks below -15°C, tap the actuator")
- [x] Ingestion structures transcripts into knowledge entries linked to assets; entries carry transcript spans as sources
- [x] Junior-tech question → answer citing transcript passages; every planted knowledge item is retrievable by a natural question (recall test)
- [x] A question outside the captured knowledge yields "not captured" + an entry in the gap report — never an invented procedure (test with out-of-corpus questions)
- [x] Gap report renders as a proposed interview agenda
- [x] pytest green; `docs/demos/005-knowledge-capture.md` demo script ending on the mapped offer — knowledge-capture pilot: interview program + deployed assistant for one crew
- [x] Demo script addresses the works-council/GDPR question head-on: knowledge about assets, not surveillance of people; no performance metrics on individuals

## Scope / non-goals

- In: transcript ingestion, cited Q&A, gap reporting, reuse of 001's asset model
- Out: voice capture, mobile app, LMS/quiz features, org-wide skill mapping (the source notes' L&D platform ambitions — see log)

## Approach

`apps/m005_knowledge/` on the chassis. Postgres FTS retrieval over transcript spans (overrides
the draft's pgvector idea — see log); answer schema is `(answer, [span_refs])` with orphan
rejection as in 004. The refusal path is the demo's trust moment: ask it something nobody taught
it, watch it decline and queue the question.

## Tasks

- [x] Transcript corpus authored with planted knowledge + answer key
- [x] Ingestion + entry schema + tests
- [x] Q&A loop with citation schema, refusal path + recall/refusal tests
- [x] Gap report generator
- [x] Vue: knowledge browser per asset, Q&A view with span popovers, gap agenda
- [x] Demo script + offer one-pager

## Verification

Demo script; pytest; live out-of-corpus question to show the refusal path.

## Decisions & learnings (living log)

- 2026-08-30 (close): Sprint closed, all criteria ticked — and with it the five-demo suite. The
  demo script answers the works-council/GDPR question **before** it is asked (assets not people,
  no individual metrics, council in the pilot design meeting by default) because that answer,
  not the AI, decides deployability in a Nordic plant; the refusal is staged as the trust moment
  and the gap agenda as the product; the close is the one-crew knowledge-capture pilot. Fifth
  app on the chassis, one day of sessions, zero live findings.

- 2026-08-30 (live): The first sprint with **zero live findings** — every guard built from
  001–004's lessons held and none fired. All three transcripts ingested first try (14.5/13.3/9.0
  s; 0.199/0.194/0.131 NOK), every span ref correct, the model sensibly skipped the intro
  war-story span; 12 entries materialized on approval across P-100/101/102. Q&A: the planted
  cold-valve question answered in 6.2 s / **0.0895 NOK** citing exactly tr-001-s03; the greasing
  question cited the over-greasing span plus the listening-check span — both seen, both relevant;
  the out-of-corpus flow-transmitter question refused with no invented procedure and landed on
  the agenda as an open P-100 item (0.14 NOK). Full live session: 13 calls, 0.87 NOK. One
  operational note: test residue (q1/q2 exchange rows) survives in the shared demo DB —
  the demo-prep step is a schema reset when tests ran since the last demo.
- 2026-08-30: Vue (`make demo005`, fifth shell; tests first, 8 new). One page, four sections in
  the demo's narrative order: ask → interviews (ingest button becomes the chassis HitlGate once a
  draft exists; latest draft per transcript via the common drafts endpoint) → knowledge browser
  grouped by asset → gap agenda. `AnswerCard` renders a gap outcome as an explicit "Not
  captured" notice that names the agenda — the refusal is designed as the hero moment, not an
  error state. `GapAgenda` renders open questions grouped by asset with asked-dates: literally
  the printout to bring to the next interview. `SourcePopover` reused from 004 unchanged
  (frozen text + live re-check) — the chassis component story holds across apps. No new colors,
  no charts; this shell is text-first by design.
- 2026-08-30: API layer, tests first (`/api/knowledge/transcripts` + `/{id}/ingest`,
  `/api/knowledge/entries`, `/api/qa` POST+history, `/api/gaps`, `/api/resolve`, per-draft
  decision + common router; `make demo005` on port 8005, fleet seeding reused from app-001 so the
  transcripts talk about the same P-100/P-101/P-102). Approval is the materialization point:
  entries reach the browser only when the plant manager approves the transcript draft, and the
  409 on a repeat decision doubles as the double-materialization guard (tested). The Q&A 502 path
  is proven leak-free and leaves no exchange row.
- 2026-08-30: Domain core built TDD (`apps/m005_knowledge/`: store, schemas, validate, agent —
  19 tests). Retrieval is Postgres FTS, not pgvector: the 001 decision stands (no embeddings API
  on the direct Anthropic SDK; one stack means no second vendor), and the draft spec's pgvector
  line is overridden. Natural-question recall comes from OR-ing the query terms (websearch 'or'
  syntax) and letting ts_rank do precision — all five planted items are found top-5 by their
  natural questions, as a test. The corpus is authored, not generated: the text IS the seed.
- 2026-08-30: The Q&A citation rule is deliberately stricter than 004's resolvability check —
  an answer may only cite spans **this run's search actually returned** (`UnseenSpanError`).
  Ref-relevance was 004's live finding; here the tool traffic defines the admissible evidence
  set, closing that hole by construction. The refusal path is a run-ending `report_gap` tool
  (003's ask_clarification pattern — no XOR schema), which writes the gap row and the exchange
  log; the model never renders an uncited procedure. Both retry layers (malformed + rejected)
  built in from the start — the 004 live lesson applied preemptively.
- 2026-08-30: Ingestion lands as one chassis draft per transcript (subject = transcript_id) with
  frozen span sources; approval will materialize entries into the browser (API slice). Entries
  must cite only their own transcript (`ForeignSpanError`) and known assets (`UnknownAssetError`)
  — provenance stays honest per interview session.

- 2026-08-30: Repositioned from the source notes' "workforce upskilling mentorship engine" (L&D
  platform, adaptive quizzes, skill mapping) to retiring-operator knowledge capture. The L&D
  platform market is crowded, outside a process-engineering consultancy's credibility, and trips
  Nordic works-council sensitivities about employee measurement; knowledge loss from retiring
  operators is an acute, named pain in Nordic industry demographics and reuses 001's asset model.
