.PHONY: demo db test gate

demo: ## start Postgres, backend (:8000) and frontend (:5173)
	./scripts/demo.sh

db:
	docker compose up -d --wait

test: db
	uv run --frozen pytest

gate: test
	uv run --frozen ruff format . && uv run --frozen ruff check .
	uv run --frozen pyright
	cd frontend && npm run type-check && npm run lint && npx vitest run
