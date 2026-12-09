"""Operaciones de privacidad de la cuenta."""

from fastapi import APIRouter, Depends, Response
from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.db.base import AuthAttempt, User
from app.deps.auth import get_current_user, get_db, require_csrf
from app.services import audit
from app.services.authorization import require_role

router = APIRouter()


@router.delete("/students/me", status_code=204)
def delete_student_account(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    _csrf: None = Depends(require_csrf),
) -> Response:
    """Borra la cuenta estudiantil y sus datos en cascada, preservando la auditoría."""
    del _csrf
    require_role(user, "estudiante")
    audit.record(
        db,
        actor_id=user.id,
        action="account.delete",
        entity="user",
        entity_id=None,
    )
    # Auth attempts are keyed by email rather than FK, so remove them explicitly.
    db.execute(delete(AuthAttempt).where(AuthAttempt.identifier == user.email))
    db.delete(user)
    db.commit()
    return Response(status_code=204)
