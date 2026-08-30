# Positioning — five demos, one chassis, one offer ladder

2026-08-30. Source material: `five-apps.md` (chatbot conversation export). This records what was
kept, what was challenged, and why. The sprint specs in `specs/` are the plan of record.

## The premise, verified

Stripe agreed to acquire OpenRouter for ~$7–8B, announced 2026-08-19 — verified (Bloomberg
2026-08-16, stripe.com/newsroom, Axios 2026-08-17). Use it as a talking point, not the anchor: it
signals AI *infrastructure* consolidation (payments rails meeting token routing), not incumbent
*process* disruption. A Nordic plant director will not buy a pilot because Stripe bought a model
router. The demos are the anchor; the acquisition is the opening slide that dates the moment.

## What was challenged in the source notes

1. **Five parallel builds → five sequential sprints on one chassis.** A one-person consultancy
   cannot build or maintain five products at once, and doesn't need to: each shipped demo starts
   generating meetings while the next is built. The meta-story — one person, five working agentic
   apps, one chassis, N weeks — is itself the strongest exhibit for "what agentic tooling does to
   delivery economics."
2. **Stack buffet → one stack.** The notes propose React, Next.js, Vue, Svelte and React Native
   frontends; Pinecone, Qdrant, Neo4j and Redis stores; LangGraph, CrewAI and AutoGen orchestrators
   — across five apps. That is chatbot output, not an architecture. One stack (FastAPI, Postgres +
   pgvector, Vue 3/TS, direct Claude API with Pydantic-validated steps) — see repo `CLAUDE.md`.
3. **No data plan → synthetic data as first-class work.** The notes assume SCADA feeds, ERPs and
   contract archives exist. A demo suite has none. Plausible synthetic Nordic data (physically
   sensible telemetry, a supplier registry, transcripts with planted knowledge) is roughly half
   the effort per app and is where a process-engineering background is visible to the buyer.
4. **App 4 repositioned: contract remediation → Åpenhetsloven due-diligence.** Autonomous contract
   rewriting is unauthorized-practice-of-law exposure a solo engineering consultancy cannot carry.
   Due-diligence exposure mapping and statement drafting is work-product the client's compliance
   team signs, and it recurs annually for every larger Norwegian company.
5. **App 5 repositioned: L&D platform → retiring-operator knowledge capture.** Crowded market,
   off-credibility, and works-council-sensitive. Knowledge walking out the door with retiring
   operators is an acute Nordic-industry pain and reuses app 1's asset model.
6. **Demos alone generate compliments, not contracts.** Every sprint ships the demo *and* the
   mapped paid engagement, so each meeting ends with a priced next step.

Kept from the notes: the human-in-the-loop-first trust posture, provenance/audit trail as a
front-end feature, the Trust Horizon phasing (shadow → recommend → guardrailed autonomy) as the
pilot narrative, and the deterministic-gate/imperative-shell pattern — which the specs harden from
prose into tested code invariants.

## Offer ladder (one per demo)

| Demo | Engagement | Shape |
| --- | --- | --- |
| 001 Shadow maintenance | Process Suitability Assessment → shadow-agent pilot | 2 wks fixed → 6 wks |
| 002 Procurement gate | Procurement shadow pilot, one commodity class | 4–6 wks |
| 003 Strategy simulator | Strategy stress-test workshop on client's own cost model | half-day + follow-on |
| 004 Transparency auditor | Åpenhetsloven readiness review | 2 wks fixed |
| 005 Knowledge capture | Interview program + assistant for one crew | 4–6 wks |

Every pilot follows the Trust Horizon: the agent shadows, then recommends, and earns bounded
autonomy only against a measured accuracy record — the posture Nordic buyers, unions and the EU AI
Act all reward.

## Sequencing

001 first (chassis + strongest credibility match), then 002, 003, 004, 005. Promote exactly one
sprint to `active` at a time (`/sprint status` is the source of truth). Ship each demo with its
script and offer before starting the next; take 001 to real prospects before 003 is built — their
reactions should reshape 004 and 005, and the specs' logs are where that lands.
