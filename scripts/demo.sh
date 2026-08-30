#!/usr/bin/env bash
# Start a demo: Postgres (docker), FastAPI backend, Vite frontend.
#   ./scripts/demo.sh              -> app 001 (maintenance) on :8001
#   ./scripts/demo.sh procurement  -> app 002 (procurement) on :8002
# Config comes from .env: ANTHROPIC_API_KEY [+ ANTHROPIC_WORKSPACE_ID] and
# AGENT_VALUE_USD_NOK (today's USD->NOK rate).
set -euo pipefail
cd "$(dirname "$0")/.."

APP="${1:-maintenance}"
case "$APP" in
  maintenance)
    FACTORY="apps.m001_maintenance.main:create_demo_app"; PORT=8001 ;;
  procurement)
    FACTORY="apps.m002_procurement.main:create_demo_app"; PORT=8002 ;;
  simulator)
    FACTORY="apps.m003_simulator.main:create_demo_app"; PORT=8003 ;;
  transparency)
    FACTORY="apps.m004_transparency.main:create_demo_app"; PORT=8004 ;;
  knowledge)
    FACTORY="apps.m005_knowledge.main:create_demo_app"; PORT=8005 ;;
  *)
    echo "unknown app '$APP' (maintenance|procurement|simulator|transparency|knowledge)" >&2; exit 1 ;;
esac

# Pick up local secrets/config (.env is gitignored): ANTHROPIC_API_KEY,
# ANTHROPIC_WORKSPACE_ID (identity-linked keys), AGENT_VALUE_USD_NOK.
if [[ -f .env ]]; then
  set -a
  # shellcheck disable=SC1091
  . ./.env
  set +a
fi

if [[ -z "${AGENT_VALUE_USD_NOK:-}" ]]; then
  echo "AGENT_VALUE_USD_NOK is not set — add today's USD->NOK rate to .env," >&2
  echo "e.g.  AGENT_VALUE_USD_NOK=10.4" >&2
  exit 1
fi

docker compose up -d --wait

# 8000 is taken by another stack on this host; demo apps use 8001/8002.
trap 'kill 0' EXIT
uv run --frozen uvicorn --factory "$FACTORY" --port "$PORT" &
# --host binds Vite to all interfaces so the UI is reachable over the LAN
# (e.g. from bb at 192.168.1.15 → http://192.168.1.28:5173). The backend
# stays on 127.0.0.1: only the UI is exposed; it proxies API calls locally.
cd frontend && VITE_APP="$APP" VITE_API_TARGET="http://127.0.0.1:$PORT" npm run dev -- --host
