#!/usr/bin/env bash
# Start the sprint-001 demo: Postgres (docker), FastAPI backend, Vite frontend.
# Requires AGENT_VALUE_USD_NOK (today's USD->NOK rate) and Anthropic credentials
# (ANTHROPIC_API_KEY or an `ant auth` profile) for live diagnosis.
set -euo pipefail
cd "$(dirname "$0")/.."

# Pick up local secrets/config (.env is gitignored): ANTHROPIC_API_KEY,
# ANTHROPIC_WORKSPACE_ID (identity-linked keys), AGENT_VALUE_USD_NOK.
if [[ -f .env ]]; then
  set -a
  # shellcheck disable=SC1091
  . ./.env
  set +a
fi

if [[ -z "${AGENT_VALUE_USD_NOK:-}" ]]; then
  echo "AGENT_VALUE_USD_NOK is not set — export today's USD->NOK rate first," >&2
  echo "e.g.  export AGENT_VALUE_USD_NOK=10.4" >&2
  exit 1
fi

docker compose up -d --wait

# 8000 is taken by another stack on this host; the vite proxy targets 8001.
trap 'kill 0' EXIT
uv run --frozen uvicorn --factory apps.m001_maintenance.main:create_demo_app \
  --port 8001 &
cd frontend && npm run dev
