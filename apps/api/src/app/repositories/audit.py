"""Escritura de eventos de auditoría."""

from uuid import UUID

from sqlalchemy.orm import Session

from app.db.base import AuditLog


def record(
    db: Session,
    *,
    actor_id: UUID | None,
    action: str,
    entity: str,
    entity_id: UUID | None,
    metadata: dict[str, object],
) -> AuditLog:
    """Añade una acción sensible a audit_log."""
    entry = AuditLog(
        actor_user_id=actor_id,
        action=action,
        entity_type=entity,
        entity_id=entity_id,
        details=metadata,
    )
    db.add(entry)
    db.flush()
    return entry
