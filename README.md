# agent-value

Five agentic demo apps for the Nordic consultancy pitch, built sequentially on one shared
chassis — all five complete and live-proven. Plan of record: `specs/` (sprint specs, all
`done`) and `docs/positioning.md` (why these five, offer ladder). Each demo has a 10-minute
script in `docs/demos/` ending on a priced engagement offer.

| Demo | App | Port | Pattern it proves |
| --- | --- | --- | --- |
| 001 | Shadow Maintenance Planner | 8001 | cited drafts + HITL approval gate |
| 002 | Procurement Negotiator | 8002 | deterministic gate over agent proposals |
| 003 | Strategy Simulator | 8003 | LLM as parameterizer, never calculator |
| 004 | Transparency Auditor | 8004 | claim-with-source statements, per-section sign-off |
| 005 | Knowledge Capture | 8005 | cited Q&A with a structural refusal path |

## Layout

```text
chassis/                shared components every app reuses (cost meter, agent loop, audit/HITL, …)
apps/m001_maintenance/  sprint 001 — Shadow Maintenance Planner
apps/m002_procurement/  sprint 002 — Procurement Negotiator
apps/m003_simulator/    sprint 003 — Strategy Simulator
apps/m004_transparency/ sprint 004 — Åpenhetsloven Transparency Auditor
apps/m005_knowledge/    sprint 005 — Retiring-Operator Knowledge Capture
frontend/               one Vue 3 + TypeScript project, one shell per app (VITE_APP selects)
tests/                  pytest suite (shares the demo database — see below)
specs/                  living sprint specs (SDD)
docs/                   positioning, demo scripts
```

## User Readiness — setup, configure, run

### Prerequisites

- **uv** (manages Python 3.13 and all Python deps)
- **Node.js 20+** with npm (for the Vue frontend)
- **Docker** with the compose plugin (for Postgres)
- An **Anthropic API key** with access to Claude Sonnet

### 1. Install

```bash
uv sync --frozen               # Python env
cd frontend && npm install     # frontend deps
```

### 2. Configure

Create `.env` in the repo root (gitignored — never commit it):

```bash
ANTHROPIC_API_KEY=sk-ant-...
# Only for identity-linked keys — the API returns 400 without it:
ANTHROPIC_WORKSPACE_ID=wrkspc_...
# Required: today's USD→NOK rate — the cost meter never defaults an FX rate,
# and the backend refuses to start without it. Update it when the rate moves.
AGENT_VALUE_USD_NOK=10.4
```

One optional knob: `AGENT_VALUE_MODEL` (defaults to `claude-sonnet-5`).

Postgres runs in Docker on **127.0.0.1:5436** (`agent/agent/agent_value`), deliberately off
5432 to avoid colliding with anything else on the host. `AGENT_VALUE_DSN` overrides it if
needed.

### 3. Run a demo

```bash
make demo      # 001 maintenance   → backend :8001
make demo002   # 002 procurement   → backend :8002
make demo003   # 003 simulator     → backend :8003
make demo004   # 004 transparency  → backend :8004
make demo005   # 005 knowledge     → backend :8005
make status    # what is running
make stop      # stop everything, verify all ports free
make reset     # wipe + recreate the demo database
```

Each `demo*` target is **detached and idempotent**: it first stops any stray demo processes
(a leftover session can never block a start), starts Postgres (waits for healthy), seeds the
synthetic data on first start (deterministic — every seeder is reproducible), launches the
backend and the UI, health-checks both, and prints `READY` with the URLs — local and LAN
(`http://<this-host>:5173`; the backends stay loopback-only and are proxied by the UI).
Switching demos is just running the next `make demo*`. Nothing depends on the terminal
staying open or on Ctrl-C. Logs land in `.demo/`.
Model calls cost real money: roughly 0.1–0.5 NOK per agent action, with a live cost meter in
every UI header.

### 4. Presentation procedure

Before an audience:

```bash
make stop && make reset   # clean slate: no strays, fresh deterministic data
make demo003              # (whichever demo) wait for READY, note the LAN URL
```

Open the LAN URL on the presentation machine, run one rehearsal action, and present.
Afterwards: `make stop`. To switch demos mid-presentation, just run the next `make demo*` —
it swaps cleanly in a few seconds.

The pytest suite runs against its **own database** (`agent_value_test` on the same container)
and cannot touch demo data. After first pulling this change, run `make reset` once so the
test database is created on the Docker volume.

### Verify the installation

```bash
make gate   # pytest (needs the DB up) + ruff + pyright + frontend type-check/lint/vitest
```

Green gate = ready to demo. Tests fail loudly (not skip) if Postgres is unreachable — start
it with `make db`.

## Development

```bash
uv run --frozen pytest
uv run --frozen ruff format . && uv run --frozen ruff check .
uv run --frozen pyright
cd frontend && npm run type-check && npm run lint && npx vitest run
```

uv-managed Python 3.13; stack per `CLAUDE.md`: FastAPI + Postgres, Vue 3 + TypeScript,
direct `anthropic` SDK with Pydantic-validated agent steps.
