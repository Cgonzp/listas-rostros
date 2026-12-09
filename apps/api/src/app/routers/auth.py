"""Registro, autenticación y cierre de sesiones."""

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, ConfigDict, EmailStr, Field
from sqlalchemy.orm import Session

from app.adapters.clock import Clock
from app.config import settings
from app.db.base import User, UserSession
from app.deps.auth import get_clock, get_current_session, get_current_user, get_db, require_csrf
from app.services import auth as auth_service

router = APIRouter()


class RegisterRequest(BaseModel):
    """Entrada pública de registro; la asignación de rol privilegiado no se acepta."""

    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str = Field(min_length=12, max_length=128)
    display_name: str = Field(min_length=1, max_length=200)
    consent_version: str = Field(min_length=1, max_length=100)
    role: Literal["estudiante"] = "estudiante"
    student_number: str | None = Field(default=None, max_length=80)


class LoginRequest(BaseModel):
    """Credenciales de acceso."""

    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class LoginResponse(BaseModel):
    """Token CSRF para peticiones que cambian estado."""

    csrf_token: str


class UserResponse(BaseModel):
    """Representación pública de una cuenta."""

    id: UUID
    email: EmailStr
    role: str
    display_name: str


def _user_response(user: User) -> UserResponse:
    return UserResponse(
        id=user.id,
        email=user.email,
        role=user.role,
        display_name=user.display_name,
    )


@router.post("/register", response_model=UserResponse, status_code=201)
def register(
    payload: RegisterRequest,
    db: Session = Depends(get_db),
    clock: Clock = Depends(get_clock),
) -> UserResponse:
    """Registra estudiante, perfil y consentimiento versionado."""
    user = auth_service.register_user(
        db,
        clock,
        email=str(payload.email),
        password=payload.password,
        display_name=payload.display_name,
        consent_version=payload.consent_version,
        student_number=payload.student_number,
    )
    return _user_response(user)


@router.post("/login", response_model=LoginResponse)
def login(
    payload: LoginRequest,
    response: Response,
    db: Session = Depends(get_db),
    clock: Clock = Depends(get_clock),
) -> LoginResponse:
    """Valida credenciales, emite cookie segura y token CSRF."""
    _user, current_session, token = auth_service.login_user(
        db,
        clock,
        email=str(payload.email),
        password=payload.password,
    )
    response.set_cookie(
        key=settings.session_cookie_name,
        value=token,
        max_age=settings.session_ttl_minutes * 60,
        httponly=True,
        secure=settings.session_cookie_secure,
        samesite="lax",
        path="/",
    )
    return LoginResponse(csrf_token=current_session.csrf_token)


@router.post("/logout", status_code=204)
def logout(
    response: Response,
    current_session: UserSession = Depends(get_current_session),
    db: Session = Depends(get_db),
    clock: Clock = Depends(get_clock),
    _csrf: None = Depends(require_csrf),
) -> Response:
    """Revoca la sesión actual."""
    del _csrf
    auth_service.logout_user(db, clock, current_session)
    response.delete_cookie(
        key=settings.session_cookie_name,
        path="/",
        secure=settings.session_cookie_secure,
        httponly=True,
        samesite="lax",
    )
    response.status_code = 204
    return response


@router.get("/me", response_model=UserResponse)
def me(user: User = Depends(get_current_user)) -> UserResponse:
    """Devuelve la identidad asociada a la cookie vigente."""
    return _user_response(user)
