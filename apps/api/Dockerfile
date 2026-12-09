FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN pip install --no-cache-dir uv==0.6.14 && uv sync --frozen
COPY alembic.ini ./
COPY alembic ./alembic
COPY src ./src
COPY alembic.ini ./
COPY alembic ./alembic
COPY src ./src
COPY tests ./tests
ENV PATH="/app/.venv/bin:$PATH" PYTHONPATH=/app/src
EXPOSE 8000
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload"]