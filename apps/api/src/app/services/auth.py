"""Casos de uso de registro y sesión con Argon2id."""

import hashlib
import math
import secrets
from datetime import timedelta

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.adapters.clock import Clock
from app.config import settings
from app.db.base import Consent, User, UserSession
from app.domain.errors import AccountLocked, AuthError, Conflict, TooManyAttempts
from app.repositories import sessions as session_repository
from app.repositories import users as user_repository
from app.services.audit import record as audit_record

_password_hasher = PasswordHasher()
_dummy_hash = _password_hasher.hash(secrets.token_urlsafe(32))


def hash_password(password: str) -> str:
    """Genera un hash Argon2id con los parámetros recomendados por argon2-cffi."""
    return _password_hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    """Verifica una contraseña sin filtrar excepciones de hash inválido."""
    try:
        return _password_hasher.verify(password_hash, password)
    except (InvalidHashError, VerificationError, VerifyMismatchError):
        return False


def register_user(
    db: Session,
    clock: Clock,
    *,
    email: str,
    password: str,
    display_name: str,
    consent_version: str,
    student_number: str | None = None,
) -> User:
    """Crea una cuenta estudiante, perfil y consentimiento explícito."""
    normalized_email = email.strip().lower()
    if consent_version != settings.consent_version_required:
        raise Conflict("La versión del consentimiento no está vigente", status_code=422)
    if user_repository.get_by_email(db, normalized_email) is not None:
        raise Conflict("No fue posible crear la cuenta")
    try:
        user = user_repository.create(
            db,
            email=normalized_email,
            password_hash=hash_password(password),
            role="estudiante",
            display_name=display_name,
            student_number=student_number,
        )
        db.add(Consent(user_id=user.id, text_version=consent_version, consented_at=clock.now()))
        session_repository.record_attempt(
            db,
            identifier=normalized_email,
            kind="register",
            success=True,
            created_at=clock.now(),
        )
        audit_record(
            db,
            actor_id=user.id,
            action="auth.register",
            entity="user",
            entity_id=user.id,
            metadata={"role": user.role, "consent_version": consent_version},
        )
        db.commit()
        db.refresh(user)
        return user
    except IntegrityError as error:
        db.rollback()
        raise Conflict("No fue posible crear la cuenta") from error


def login_user(
    db: Session,
    clock: Clock,
    *,
    email: str,
    password: str,
) -> tuple[User, UserSession, str]:
    """Verifica credenciales y crea una sesión con token guardado como hash."""
    now = clock.now()
    identifier = email.strip().lower()
    window_start = now - timedelta(minutes=settings.login_window_minutes)
    failed_count = session_repository.failed_login_count(db, identifier, window_start)
    if failed_count >= settings.login_max_attempts:
        oldest = session_repository.oldest_failed_login(db, identifier, window_start)
        retry_after = max(
            1,
            math.ceil(
                (
                    (oldest or now) + timedelta(minutes=settings.login_window_minutes) - now
                ).total_seconds()
            ),
        )
        session_repository.record_attempt(
            db, identifier=identifier, kind="login", success=False, created_at=now
        )
        db.commit()
        raise TooManyAttempts("Demasiados intentos. Intenta más tarde.", retry_after)

    user = user_repository.get_by_email(db, identifier)
    if user is not None and user.locked_until is not None and user.locked_until > now:
        session_repository.record_attempt(
            db, identifier=identifier, kind="login", success=False, created_at=now
        )
        db.commit()
        raise AccountLocked("Cuenta temporalmente bloqueada")

    stored_hash = user.password_hash if user is not None else _dummy_hash
    valid_password = verify_password(stored_hash, password)
    if user is None or not user.is_active or not valid_password:
        if user is not None:
            user.failed_login_attempts += 1
            if user.failed_login_attempts >= settings.login_max_attempts:
                user.locked_until = now + timedelta(minutes=settings.login_lock_minutes)
                user.failed_login_attempts = 0
        session_repository.record_attempt(
            db, identifier=identifier, kind="login", success=False, created_at=now
        )
        if failed_count + 1 >= settings.login_max_attempts:
            audit_record(
                db,
                actor_id=user.id if user is not None else None,
                action="auth.login_failed",
                entity="user",
                entity_id=user.id if user is not None else None,
                metadata={"identifier": identifier, "attempts": failed_count + 1},
            )
        db.commit()
        raise AuthError("Credenciales inválidas")

    user.failed_login_attempts = 0
    user.locked_until = None
    token = secrets.token_urlsafe(32)
    csrf_token = secrets.token_urlsafe(32)
    current_session = session_repository.create(
        db,
        user_id=user.id,
        token_hash=hashlib.sha256(token.encode("utf-8")).hexdigest(),
        csrf_token=csrf_token,
        expires_at=now + timedelta(minutes=settings.session_ttl_minutes),
    )
    session_repository.record_attempt(
        db, identifier=identifier, kind="login", success=True, created_at=now
    )
    audit_record(
        db,
        actor_id=user.id,
        action="auth.login",
        entity="user",
        entity_id=user.id,
        metadata={},
    )
    db.commit()
    db.refresh(user)
    db.refresh(current_session)
    return user, current_session, token


def logout_user(db: Session, clock: Clock, current_session: UserSession) -> None:
    """Revoca la sesión actual y audita el cierre."""
    if current_session.revoked_at is None:
        current_session.revoked_at = clock.now()
        audit_record(
            db,
            actor_id=current_session.user_id,
            action="auth.logout",
            entity="user_session",
            entity_id=current_session.id,
            metadata={},
        )
        db.commit()
