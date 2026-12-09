# API

FastAPI sobre Python 3.11, SQLAlchemy y PostgreSQL. Ejecuta `uv sync --locked --dev`, luego `uv run uvicorn app.main:app --reload --app-dir src`. El endpoint `GET /health` comprueba API y base de datos. Alembic permite `upgrade head` y `downgrade base`.
