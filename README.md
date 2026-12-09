# listas-rostros

Hito 1 de un sistema de asistencia por reconocimiento facial. Este monorepo establece una API tipada, una interfaz web mínima, persistencia PostgreSQL versionada y validación automatizada.

## Inicio rápido

1. Copia `.env.example` a `.env` y cambia `POSTGRES_PASSWORD` para un entorno compartido.
2. Ejecuta `docker compose up --build`.
3. API: http://localhost:8000/health. Interfaz: http://localhost:5173.

La primera migración se aplica al iniciar la API. Para ejecutarla a mano: `docker compose run --rm api alembic upgrade head`; para revertirla: `docker compose run --rm api alembic downgrade base`.

## Desarrollo

API (Python 3.11): `uv sync --locked --dev`, `uv run --locked ruff check .`, `uv run --locked mypy src tests`, `uv run --locked pytest`.

Web: `pnpm install --frozen-lockfile`, `pnpm dev` (desde `apps/web`).

Consulta [la especificación](docs/ESPECIFICACION.md) y [el ADR](docs/ADR/0001-monorepo-y-stack.md).
