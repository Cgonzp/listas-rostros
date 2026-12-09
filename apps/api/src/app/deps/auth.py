"""Dependencias de sesión, usuario y protección CSRF."""

import hashlib
import hmac
from collections.abc import Callable, Generator
from typing import cast

from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from app.adapters.clock import Clock
from app.adapters.face_recognizer import FaceRecognizer
from app.config import settings
from app.db.base import User, UserSession
from app.domain.errors import AuthError, PermissionDenied


def get_db(request: Request) -> Generator[DbSession, None, None]:
    """Entrega una sesión SQLAlchemy por petición."""
    factory = cast(Callable[[], DbSession], request.app.state.session_factory)
    db = factory()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def get_clock(request: Request) -> Clock:
    """Provee el reloj configurado en la instancia de aplicación."""
    return cast(Clock, request.app.state.clock)


def get_recognizer(request: Request) -> FaceRecognizer:
    """Provee el reconocedor configurado o inyectado para pruebas."""
    return cast(FaceRecognizer, request.app.state.recognizer)


def get_current_session(
    request: Request,
    db: DbSession = Depends(get_db),
    clock: Clock = Depends(get_clock),
) -> UserSession:
    """Resuelve la cookie a una sesión vigente por medio de su hash."""
    token = request.cookies.get(settings.session_cookie_name)
    if not token:
        raise AuthError("Autenticación requerida")
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    current_session = db.scalar(
        select(UserSession).where(
            UserSession.token_hash == token_hash,
            UserSession.revoked_at.is_(None),
            UserSession.expires_at > clock.now(),
        )
    )
    if current_session is None:
        raise AuthError("Sesión inválida o expirada")
    request.state.current_session = current_session
    return current_session


def get_current_user(
    current_session: UserSession = Depends(get_current_session),
    db: DbSession = Depends(get_db),
) -> User:
    """Resuelve el usuario asociado a la sesión vigente."""
    user = db.get(User, current_session.user_id)
    if user is None or not user.is_active:
        raise AuthError("Sesión inválida o expirada")
    return user


def require_csrf(
    request: Request,
    current_session: UserSession = Depends(get_current_session),
) -> None:
    """Exige el token CSRF correspondiente a la sesión autenticada."""
    supplied = request.headers.get(settings.csrf_header_name, "")
    if not supplied or not hmac.compare_digest(supplied, current_session.csrf_token):
        raise PermissionDenied("Token CSRF inválido")
