# ADR 0001: Monorepo y stack

- Estado: aceptado
- Fecha: 2026-12-09

## Contexto

El primer hito necesita una API y una interfaz que evolucionen juntas, con un esquema SQL explícito y reproducible.

## Decisión

Se usa un monorepo con FastAPI, SQLAlchemy 2, Alembic y PostgreSQL en la API; React, TypeScript y Vite en la web; Docker Compose para desarrollo y GitHub Actions como barrera de calidad. Ruff y mypy se configuran estrictamente, y ambos gestores usan lockfiles.

## Consecuencias

Una sola revisión puede coordinar cambios entre API y web. CI verifica el contrato básico y aplica/revierte el esquema sobre PostgreSQL real. Las futuras funciones biométricas requieren decisiones específicas de consentimiento, seguridad y retención antes de implementarse.
