# listas-rostros

Sistema de asistencia académica con autenticación, control de matrículas y reconocimiento facial opcional. El monorepo contiene una API tipada, interfaz web, persistencia PostgreSQL y CI.

## Inicio rápido

1. Copia `.env.example` a `.env` y cambia `POSTGRES_PASSWORD` para un entorno compartido.
2. Ejecuta `docker compose up --build`.
3. API: http://localhost:8000/health. Interfaz: http://localhost:5173.

La primera migración se aplica al iniciar la API. Para ejecutarla a mano: `docker compose run --rm api alembic upgrade head`; para revertirla: `docker compose run --rm api alembic downgrade base`.

## Desarrollo

API (Python 3.11): `uv sync --locked --dev`, `uv run --locked ruff check .`, `uv run --locked mypy src tests`, `uv run --locked pytest`.

Web: `pnpm install --frozen-lockfile`, `pnpm dev` (desde `apps/web`).

Consulta [la especificación](docs/ESPECIFICACION.md), el [ADR de stack](docs/ADR/0001-monorepo-y-stack.md) y el [ADR de reconocimiento](docs/ADR/0009-motor-de-reconocimiento.md).

## Reconocimiento

Compose usa `FakeRecognizer` por defecto; es determinista para desarrollo y pruebas, y no reconoce personas reales. El motor opcional combina YuNet (MIT) para detección y AuraFace (Apache 2.0) para embeddings. Los hashes y URL fijadas están documentados en el ADR 0009. El dataset de AuraFace no fue auditado.

Para el motor real, descarga únicamente los dos modelos verificados: `python scripts/download_models.py`. Después configura `RECOGNIZER=real` en `.env`; Compose monta `models/` en solo lectura. Los pesos no se versionan.

El umbral de distancia no se fija a priori. Con pares etiquetados propios (`left,right,same` en CSV), ejecuta `uv run --project apps/api python scripts/calibrate_threshold.py --pairs pares.csv --images-dir ./imagenes`; el script genera una tabla FAR/FRR y una sugerencia. Documenta el umbral calibrado en el registro de tu conjunto antes de configurar `RECOGNITION_THRESHOLD`.

La API conserva el embedding, no la fotografía; el embedding sigue siendo dato biométrico. Como referencia, se ha reportado 99,56 % para YuNet + AuraFace frente a 99,83 % para buffalo_l en un benchmark de terceros; no es una garantía de desempeño para este sistema ni para otras poblaciones o condiciones.
