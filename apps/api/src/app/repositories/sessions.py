"""Persistencia de sesiones y limitación de intentos."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.base import AuthAttempt, UserSession


def create(
    db: Session, *, user_id: UUID, token_hash: str, csrf_token: str, expires_at: datetime
) -> UserSession:
    """Guarda una sesión; el token en claro nunca llega al repositorio."""
    session = UserSession(
        user_id=user_id,
        token_hash=token_hash,
        csrf_token=csrf_token,
        expires_at=expires_at,
    )
    db.add(session)
    db.flush()
    return session


def find_by_hash(db: Session, token_hash: str) -> UserSession | None:
    """Busca sesión por hash de token."""
    return db.scalar(select(UserSession).where(UserSession.token_hash == token_hash))


def failed_login_count(db: Session, identifier: str, since: datetime) -> int:
    """Cuenta fallos recientes para un identificador."""
    count = db.scalar(
        select(func.count(AuthAttempt.id)).where(
            AuthAttempt.identifier == identifier,
            AuthAttempt.kind == "login",
            AuthAttempt.success.is_(False),
            AuthAttempt.created_at >= since,
        )
    )
    return int(count or 0)


def oldest_failed_login(db: Session, identifier: str, since: datetime) -> datetime | None:
    """Devuelve el fallo más antiguo aún dentro de la ventana."""
    return db.scalar(
        select(AuthAttempt.created_at)
        .where(
            AuthAttempt.identifier == identifier,
            AuthAttempt.kind == "login",
            AuthAttempt.success.is_(False),
            AuthAttempt.created_at >= since,
        )
        .order_by(AuthAttempt.created_at)
        .limit(1)
    )


def record_attempt(
    db: Session, *, identifier: str, kind: str, success: bool, created_at: datetime
) -> AuthAttempt:
    """Guarda un intento de autenticación."""
    attempt = AuthAttempt(
        identifier=identifier,
        kind=kind,
        success=success,
        created_at=created_at,
    )
    db.add(attempt)
    db.flush()
    return attempt
