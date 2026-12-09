# API

FastAPI sobre Python 3.12, SQLAlchemy y PostgreSQL. Ejecuta `uv sync --locked --dev`, luego `uv run uvicorn app.main:app --reload --app-dir src`. El endpoint `GET /health` comprueba API y base de datos. Alembic permite `upgrade head` y `downgrade base`.

El `FakeRecognizer` es el valor predeterminado. Para usar YuNet + AuraFace, descarga los dos modelos verificados con `python scripts/download_models.py` desde la raíz del repositorio, configura `RECOGNIZER=real` y calibra `RECOGNITION_THRESHOLD` con el script del README raíz. Los modelos permanecen fuera de Git.
