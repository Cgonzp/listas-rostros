"""Retención y purga de embeddings vencidos."""

from datetime import timedelta

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.adapters.clock import Clock
from app.db.base import FaceEmbedding
from app.services import audit


def purge_old_embeddings(db: Session, clock: Clock, retention_days: int) -> int:
    """Elimina embeddings anteriores al plazo y registra el total borrado."""
    if retention_days < 1:
        raise ValueError("retention_days debe ser al menos 1")
    cutoff = clock.now() - timedelta(days=retention_days)
    deleted = db.execute(
        delete(FaceEmbedding)
        .where(FaceEmbedding.created_at < cutoff)
        .returning(FaceEmbedding.student_id)
    ).all()
    count = len(deleted)
    audit.record(
        db,
        actor_id=None,
        action="retention.purge",
        entity="face_embeddings",
        entity_id=None,
        metadata={"deleted": count},
    )
    db.commit()
    return count
