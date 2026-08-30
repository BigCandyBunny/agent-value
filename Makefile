.PHONY: demo demo002 demo003 demo004 demo005 stop status reset db test gate

demo: ## start demo 001 detached with health checks; safe to re-run
	./scripts/demo.sh maintenance up

demo002: ## start demo 002 (procurement)
	./scripts/demo.sh procurement up

demo003: ## start demo 003 (simulator)
	./scripts/demo.sh simulator up

demo004: ## start demo 004 (transparency)
	./scripts/demo.sh transparency up

demo005: ## start demo 005 (knowledge)
	./scripts/demo.sh knowledge up

stop: ## stop all demo processes, verify ports free
	./scripts/demo.sh down

status: ## show which demo processes are running
	./scripts/demo.sh status

reset: ## wipe and recreate the demo database (run after tests, before a demo)
	docker compose down -v && docker compose up -d --wait

db:
	docker compose up -d --wait

test: db
	uv run --frozen pytest

gate: test
	uv run --frozen ruff format . && uv run --frozen ruff check .
	uv run --frozen pyright
	cd frontend && npm run type-check && npm run lint && npx vitest run
