.PHONY: demo demo002 demo003 demo004 demo005 db test gate

demo: ## start Postgres, app-001 backend (:8001) and frontend (:5173)
	./scripts/demo.sh maintenance

demo002: ## start Postgres, app-002 backend (:8002) and frontend (:5173)
	./scripts/demo.sh procurement

demo003: ## start Postgres, app-003 backend (:8003) and frontend (:5173)
	./scripts/demo.sh simulator

demo004: ## start Postgres, app-004 backend (:8004) and frontend (:5173)
	./scripts/demo.sh transparency

demo005: ## start Postgres, app-005 backend (:8005) and frontend (:5173)
	./scripts/demo.sh knowledge

db:
	docker compose up -d --wait

test: db
	uv run --frozen pytest

gate: test
	uv run --frozen ruff format . && uv run --frozen ruff check .
	uv run --frozen pyright
	cd frontend && npm run type-check && npm run lint && npx vitest run
