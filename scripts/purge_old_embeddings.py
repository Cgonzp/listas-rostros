"""Purga embeddings vencidos según RETENTION_DAYS y deja auditoría del total."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "apps" / "api" / "src"))

from app.adapters.clock import SystemClock
from app.config import settings
from app.db.session import SessionLocal
from app.services.retention import purge_old_embeddings


def main() -> int:
    """Ejecuta una purga que se puede programar con un cron externo."""
    with SessionLocal() as db:
        deleted = purge_old_embeddings(db, SystemClock(), settings.retention_days)
    print(f"Embeddings eliminados: {deleted}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
