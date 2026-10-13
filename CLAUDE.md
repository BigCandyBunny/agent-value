@~/.claude/house/sdd.md
@~/.claude/house/git.md
@~/.claude/house/python.md
@~/.claude/house/enforcement.md   the hooks behind .claude/guard.toml

# agent-value — five agentic demo apps for the Nordic consultancy pitch

Five thin, prospect-facing demo apps on **one shared chassis**, built **sequentially** (001 → 005),
each proving one agentic pattern to Nordic SME/enterprise decision makers and mapping to one paid
engagement. The meta-story is part of the pitch: one person, five working apps, one chassis.

## One stack, no buffet

The source chatbot notes proposed five frontends, four vector DBs and three orchestrators. One
person maintains one stack:

- **Backend**: Python 3.12+, uv, FastAPI, Postgres (pgvector only when a demo needs retrieval)
- **Agent loop**: direct `anthropic` SDK, every agent step in/out validated by Pydantic schemas —
  no LangGraph/CrewAI/AutoGen
- **Frontend**: Vue 3 + TypeScript (see `~/.claude/house/typescript.md`; `vue-adversary` reviews)
- **Shared chassis components** (built in sprint 001, reused after): HITL approval gate,
  provenance/audit-trail panel, synthetic-data seeder, agent-step logger

## Hard constraints for every demo

- Synthetic data only; deterministic seed; no real ERP/SCADA/email integration — drafts, never sends
- The agent proposes, a human dispatches: no external side-effect without an approve action
- Provenance visible in the UI: which data, which retrieved chunks, which prompt produced the draft
- Each sprint ships a 10-minute demo script + the mapped engagement offer in `docs/`

Positioning and offer ladder: `docs/positioning.md`.
