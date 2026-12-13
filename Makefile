.PHONY: setup dev migrate eval test lint typecheck up down

setup:
	cd backend && uv sync
	cd frontend && npm ci

dev:
	cd backend && uv run uvicorn ingredia.main:app --reload

migrate:
	cd backend && uv run alembic upgrade head

lint:
	cd backend && uv run ruff check . && uv run ruff format --check .
	cd frontend && npm run lint

typecheck:
	cd backend && uv run mypy
	cd frontend && npm run typecheck

eval:
	cd backend && uv run python evals/run_evals.py

test:
	cd backend && uv run pytest --cov=ingredia --cov-fail-under=80
	cd frontend && npm test

up:
	docker compose up -d --build

down:
	docker compose down -v
