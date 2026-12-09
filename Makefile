.PHONY: up down api-check web-build test

up:
	docker compose up --build

down:
	docker compose down

api-check:
	cd apps/api && uv run --locked ruff check . && uv run --locked mypy src tests && uv run --locked pytest

test:
	docker compose run --rm --entrypoint sh api -c "uv sync --frozen --dev && uv run --locked pytest -v"

web-build:
	cd apps/web && pnpm install --frozen-lockfile && pnpm build

migrate:
	docker compose exec api alembic upgrade head
