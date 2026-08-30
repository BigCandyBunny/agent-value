#!/usr/bin/env bash
# Presentation-grade demo lifecycle: detached start with health checks, explicit stop.
#   ./scripts/demo.sh <app> up       start one demo (cleans any strays first)
#   ./scripts/demo.sh <app> status   show what is running
#   ./scripts/demo.sh down           stop everything demo-related, verify ports free
# Apps: maintenance|procurement|simulator|transparency|knowledge
# Config from .env: ANTHROPIC_API_KEY [+ ANTHROPIC_WORKSPACE_ID] and
# AGENT_VALUE_USD_NOK (today's USD->NOK rate).
set -euo pipefail
cd "$(dirname "$0")/.."

RUN_DIR=.demo
# Ports this script owns outright (aios owns 8000/5432/5435/6380 — never touched).
ALL_PORTS=(8001 8002 8003 8004 8005 5173)

stop_all() {
  local pids any=0
  for port in "${ALL_PORTS[@]}"; do
    pids=$(lsof -ti ":$port" 2>/dev/null || true)
    [[ -n "$pids" ]] && { kill $pids 2>/dev/null || true; any=1; }
  done
  [[ $any -eq 1 ]] && sleep 1
  for port in "${ALL_PORTS[@]}"; do
    pids=$(lsof -ti ":$port" 2>/dev/null || true)
    [[ -n "$pids" ]] && kill -9 $pids 2>/dev/null || true
  done
  for port in "${ALL_PORTS[@]}"; do
    if lsof -ti ":$port" >/dev/null 2>&1; then
      echo "FATAL: port $port is still busy after kill — investigate with: lsof -nP -i :$port" >&2
      exit 1
    fi
  done
  rm -rf "$RUN_DIR"
  if [[ $any -eq 1 ]]; then echo "demo processes stopped; all ports free"; else echo "nothing was running; all ports free"; fi
}

show_status() {
  local pids busy=0
  for port in "${ALL_PORTS[@]}"; do
    pids=$(lsof -ti ":$port" 2>/dev/null || true)
    [[ -n "$pids" ]] && { echo "port $port: pid $pids"; busy=1; }
  done
  if [[ $busy -eq 0 ]]; then echo "no demo processes running"; fi
  return 0
}

CMD="${1:-}"
if [[ "$CMD" == "down" || "$CMD" == "stop" ]]; then stop_all; exit 0; fi
if [[ "$CMD" == "status" ]]; then show_status; exit 0; fi

APP="${1:-maintenance}"
ACTION="${2:-up}"
case "$APP" in
  maintenance)  FACTORY="apps.m001_maintenance.main:create_demo_app";  PORT=8001 ;;
  procurement)  FACTORY="apps.m002_procurement.main:create_demo_app";  PORT=8002 ;;
  simulator)    FACTORY="apps.m003_simulator.main:create_demo_app";    PORT=8003 ;;
  transparency) FACTORY="apps.m004_transparency.main:create_demo_app"; PORT=8004 ;;
  knowledge)    FACTORY="apps.m005_knowledge.main:create_demo_app";    PORT=8005 ;;
  *)
    echo "unknown app '$APP' (maintenance|procurement|simulator|transparency|knowledge)" >&2
    exit 1 ;;
esac
if [[ "$ACTION" == "down" || "$ACTION" == "stop" ]]; then stop_all; exit 0; fi
if [[ "$ACTION" == "status" ]]; then show_status; exit 0; fi
if [[ "$ACTION" != "up" ]]; then
  echo "unknown action '$ACTION' (up|down|status)" >&2
  exit 1
fi

# --- up ---------------------------------------------------------------------
# Idempotent: a stale or still-running session never blocks a start.
stop_all >/dev/null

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
mkdir -p "$RUN_DIR"

nohup uv run --frozen uvicorn --factory "$FACTORY" --port "$PORT" \
  > "$RUN_DIR/backend.log" 2>&1 &
echo $! > "$RUN_DIR/backend.pid"

backend_ok=0
for _ in $(seq 1 40); do
  if curl -sf "http://127.0.0.1:$PORT/api/costs" >/dev/null 2>&1; then backend_ok=1; break; fi
  sleep 0.5
done
if [[ $backend_ok -ne 1 ]]; then
  echo "FATAL: backend did not become healthy on :$PORT. Last log lines:" >&2
  tail -15 "$RUN_DIR/backend.log" >&2
  stop_all >/dev/null
  exit 1
fi

(
  cd frontend
  nohup env VITE_APP="$APP" VITE_API_TARGET="http://127.0.0.1:$PORT" \
    npm run dev -- --host > "../$RUN_DIR/vite.log" 2>&1 &
  echo $! > "../$RUN_DIR/vite.pid"
)

vite_ok=0
for _ in $(seq 1 40); do
  if curl -sf "http://127.0.0.1:5173" >/dev/null 2>&1; then vite_ok=1; break; fi
  sleep 0.5
done
if [[ $vite_ok -ne 1 ]]; then
  echo "FATAL: frontend did not become healthy on :5173. Last log lines:" >&2
  tail -15 "$RUN_DIR/vite.log" >&2
  stop_all >/dev/null
  exit 1
fi

LAN_IP=$(hostname -I | awk '{print $1}')
echo "READY: $APP (backend :$PORT healthy, UI healthy)"
echo "  present from this machine:  http://localhost:5173"
echo "  present over the LAN:       http://$LAN_IP:5173"
echo "  stop with:                  make stop"
echo "  logs:                       $RUN_DIR/backend.log  $RUN_DIR/vite.log"
