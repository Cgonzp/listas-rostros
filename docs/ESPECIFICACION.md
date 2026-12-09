# Especificación — Hito 1

## Propósito

Establecer una base ejecutable para un sistema de asistencia que podrá identificar rostros con consentimiento y registrar eventos auditables. Este hito valida la arquitectura, el estado del servicio, la conexión de infraestructura y el esquema inicial; no realiza captura ni identificación biométrica.

## Alcance funcional

- API HTTP con `GET /health`, que reporta estado de servicio y de PostgreSQL.
- Interfaz web que consulta la API y muestra estados de carga, disponibilidad y error.
- PostgreSQL como almacenamiento; Alembic crea y elimina el esquema inicial.
- Compose local con comprobación de salud de dependencias.

## Requisitos de calidad

- Python 3.11+, typing estricto con mypy y reglas Ruff.
- TypeScript en modo estricto.
- Dependencias reproducibles mediante `uv.lock` y `pnpm-lock.yaml`.
- CI bloqueante: lint, tipos, pruebas, compilación web y migración reversible sobre PostgreSQL.

## Esquema inicial

`people` contiene identidad operacional (UUID, nombre visible, fechas); `attendance_events` registra persona, instante UTC, origen y confianza opcional. No se almacenan imágenes ni plantillas biométricas en este hito. Una política posterior deberá definir consentimiento, retención, acceso, auditoría y alternativas no biométricas.

## Fuera de alcance

Inscripción de personas, detección o comparación facial, autenticación de usuarios, panel administrativo y despliegue productivo.
