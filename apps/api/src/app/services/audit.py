"""Caso de uso para registrar acciones auditables."""

from uuid import UUID

from sqlalchemy.orm import Session

from app.repositories import audit as audit_repository


def record(
    db: Session,
    *,
    actor_id: UUID | None,
    action: str,
    entity: str,
    entity_id: UUID | None,
    metadata: dict[str, object] | None = None,
) -> None:
    """Registra una acción sensible dentro de la transacción actual."""
    audit_repository.record(
        db,
        actor_id=actor_id,
        action=action,
        entity=entity,
        entity_id=entity_id,
        metadata=metadata or {},
    )
