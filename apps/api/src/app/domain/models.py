"""Tipos de dominio para identidad y sesión."""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from uuid import UUID


class Role(StrEnum):
    """Roles almacenados en la base de datos."""

    STUDENT = "estudiante"
    PROFESSOR = "profesor"
    ADMIN = "administrador"


@dataclass(frozen=True, slots=True)
class User:
    """Identidad autenticada expuesta a servicios de dominio."""

    id: UUID
    email: str
    role: Role
    display_name: str


@dataclass(frozen=True, slots=True)
class Session:
    """Sesión autenticada sin el token secreto del navegador."""

    id: UUID
    user_id: UUID
    csrf_token: str
    expires_at: datetime
