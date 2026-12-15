# ScrollSpot: backend (Python, uv) + frontend (React, Vite).  `make help` lists targets.
.PHONY: help install dev start demo api web check lint typecheck test test-pg db lint-migrations api-types eval up down

help:
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-11s %s\n", $$1, $$2}'

install: ## Install both apps and the git hooks
	cd backend && uv sync --all-extras
	cd frontend && npm ci
	cd backend && uv run pre-commit install --config ../.pre-commit-config.yaml

# npm writes node_modules/.package-lock.json on every install, so this reinstalls only after the
# lockfile changes (a `git pull` that adds a package), and `make start` never builds with stale deps.
frontend/node_modules/.package-lock.json: frontend/package-lock.json
	cd frontend && npm ci

start: frontend/node_modules/.package-lock.json ## Run the whole app for real videos on :8000 (uses backend/.env)
	cd frontend && npm run build
	cd backend && uv run scrollspot serve

demo: frontend/node_modules/.package-lock.json ## Run the whole app with sample results, no API keys needed
	cd frontend && npm run build
	cd backend && uv run scrollspot serve --demo

api: ## API with auto-reload on :8000
	cd backend && uv run scrollspot serve --reload

web: frontend/node_modules/.package-lock.json ## Web app dev server on :5173 (proxies /api to :8000)
	cd frontend && npm run dev

check: lint typecheck test ## Everything CI runs, except Docker

lint:
	cd backend && uv run ruff check . && uv run ruff format --check . && uv run lint-imports
	$(MAKE) lint-migrations
	cd frontend && npm run lint

typecheck:
	cd backend && uv run mypy
	cd frontend && npm run typecheck

test:
	cd backend && uv run pytest --cov
	cd frontend && npm test

# Migrations from here on are checked by Squawk; the earlier ones ran before it did.
SQUAWK_FROM := 0007

lint-migrations: ## Check the SQL every new migration runs on Postgres (Squawk)
	cd backend && uv run alembic upgrade $(SQUAWK_FROM):head --sql 2>/dev/null \
	  | uv run squawk --config .squawk.toml --stdin-filepath migrations.sql

TEST_DATABASE_URL := postgresql+psycopg://scrollspot:scrollspot@localhost:5432/scrollspot_test

db: ## Postgres 18 in Docker on localhost:5432 (and its scrollspot_test database)
	docker compose up --detach --wait db

test-pg: db ## Backend tests on Postgres instead of SQLite, as CI also runs them
	cd backend && SCROLLSPOT_TEST_DATABASE_URL=$(TEST_DATABASE_URL) uv run pytest

api-types: ## Regenerate the frontend's API types from the backend
	cd backend && uv run scrollspot openapi -o ../frontend/src/api/openapi.json
	cd frontend && npm run api-types

eval: ## Extraction accuracy on the synthetic set (needs an LLM backend)
	cd backend && uv run python scripts/make_synthetic_eval.py && \
	  uv run scrollspot eval examples/eval/synthetic/dataset.jsonl --no-transcribe --report report.json

up: ## Production stack: API, 2 workers, Postgres, Redis
	docker compose up --build

down:
	docker compose down
