# agent-value

Five agentic demo apps for the Nordic consultancy pitch, built sequentially on one shared
chassis. Plan of record: `specs/` (sprint specs) and `docs/positioning.md` (why these five,
offer ladder). Current sprint: `specs/001-shadow-maintenance/`.

## Layout

```text
chassis/               shared components every app reuses (cost meter, agent IO boundary, …)
apps/m001_maintenance/ sprint 001 — Shadow Maintenance Planner
tests/                 pytest suite
specs/                 living sprint specs (SDD)
docs/                  positioning, demo scripts
```

## Development

```bash
uv run --frozen pytest
uv run --frozen ruff format . && uv run --frozen ruff check .
uv run --frozen pyright
```

uv-managed Python 3.13; stack per `CLAUDE.md`: FastAPI + Postgres, Vue 3 + TypeScript,
direct `anthropic` SDK with Pydantic-validated agent steps.
