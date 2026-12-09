# listas-rostros

Sistema de asistencia por reconocimiento facial con detección de vida. Proyecto de portafolio, sin despliegue público.

## Qué es y qué no es

Este monorepo muestra una API de asistencia académica, matrículas, auditoría y reconocimiento facial opcional con una interfaz web local. Usa `FakeRecognizer` al iniciar por defecto para que el recorrido sea ejecutable sin descargar modelos. Guarda el embedding, no la fotografía; el embedding sigue siendo un dato biométrico protegido. Liveness: **no implementado todavía**. Si se implementa, será una capa disuasoria, no una garantía contra suplantaciones.

No es un producto comercial, no tiene demo pública y no garantiza cumplimiento legal ni precisión biométrica. Para usarlo con personas reales se necesita una base legal, una política de tratamiento y datos de calibración propios.

## Demo visual

<!-- TODO: reemplazar con GIF -->

![Captura estática de la pantalla local de inicio de listas-rostros](docs/assets/pantalla-inicio.png)

## Cómo levantarlo

Desde la raíz del repositorio, copia el entorno de ejemplo y levanta los servicios:

```sh
cp .env.example .env && docker compose up -d
```

Abre [http://localhost:5173](http://localhost:5173). Compose usa `FakeRecognizer` por defecto y muestra el estado de la API sin descargar modelos. Para reconstruir después de cambiar código, ejecuta `docker compose up -d --build`.

## Reconocimiento real

El motor real es opcional. Descarga únicamente los dos modelos autorizados y verificados, cambia `RECOGNIZER=real` en `.env` y reinicia la API:

```sh
python scripts/download_models.py
docker compose up -d --build api
```

Los pesos quedan bajo `models/`, ignorados por Git. Revisa las licencias, hashes y limitaciones de AuraFace en el [ADR 0009](docs/ADR/0009-motor-de-reconocimiento.md). El umbral no se fija a priori: debe calibrarse con pares propios mediante `uv run --project apps/api python scripts/calibrate_threshold.py --pairs pares.csv --images-dir ./imagenes`. Este repositorio no incluye un conjunto de datos de calibración ni un umbral recomendado.

## Arquitectura

```text
HTTP → routers → services → repositories → PostgreSQL + pgvector
         │           │
         │           ├── FaceRecognizer → FakeRecognizer | YuNet + AuraFace
         │           └── Clock          → SystemClock | FakeClock
         └── validación HTTP, roles y CSRF
```

Es un monolito modular local: pgvector se usa por coherencia entre datos y embeddings y como ejercicio, no por una necesidad de rendimiento con clases pequeñas. Consulta [la especificación](docs/ESPECIFICACION.md) y los [diagramas de arquitectura y datos](docs/ARQUITECTURA.md).

## Estado de los hitos

| Hito | Estado |
| --- | --- |
| 1 · Base, esquema e infraestructura | Implementado |
| 2 · Autenticación y núcleo académico | Implementado |
| 3 · Reconocimiento y asistencia idempotente | Implementado; adaptador real opcional |
| 4 · Cámara y detección de vida | No implementado todavía |
| 5 · Pulido, CSV, privacidad y documentación | Implementado |

## Privacidad y retención

Se guarda el embedding, no la fotografía; el embedding sigue siendo dato biométrico. El consentimiento se registra con versión y fecha, el estudiante puede borrar el embedding o eliminar su cuenta y las acciones sensibles quedan auditadas. La retención de embeddings vencidos se configura con `RETENTION_DAYS` (365 días por defecto); ejecuta `uv run --project apps/api python scripts/purge_old_embeddings.py` a mano o con un cron externo. No se configura un cron dentro de Compose. Lee [Privacidad por diseño en la especificación](docs/ESPECIFICACION.md#6-privacidad-por-diseño).

El Hito 4 no incluye cámara, desafío de gesto ni verificación de vida. Cuando se añada, será una capa disuasoria, no una garantía: un cliente manipulado o un video generado pueden evadir una comprobación ejecutada en el navegador.

## Arquitectura y decisiones

El flujo actual de reconocimiento y el modelo de datos están en [docs/ARQUITECTURA.md](docs/ARQUITECTURA.md). Las decisiones resumidas están en [`docs/ADR/`](docs/ADR/): en particular, el [ADR 0009](docs/ADR/0009-motor-de-reconocimiento.md) documenta las licencias MIT de YuNet y Apache 2.0 de AuraFace, los hashes y que el dataset de AuraFace no fue auditado.

## Licencias

El código del proyecto usa [MIT](LICENSE). AuraFace se distribuye bajo Apache 2.0 y YuNet bajo MIT, según sus fuentes y el alcance anotado en el [ADR 0009](docs/ADR/0009-motor-de-reconocimiento.md). Los modelos no se incluyen en el repositorio.

## Pruebas

Con Docker disponible y el servicio `db` levantado, ejecuta:

```sh
make test
```

El target crea un contenedor de prueba con dependencias de desarrollo y corre pytest contra PostgreSQL. Ruff y mypy se ejecutan en CI; localmente, desde `apps/api`, usa `uv run --locked ruff check . ../../scripts` y `uv run --locked mypy src tests`.
