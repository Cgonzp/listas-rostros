"""Consultas y escrituras de cuentas."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.base import StudentProfile, User


def get_by_email(db: Session, email: str) -> User | None:
    """Busca una cuenta por correo normalizado."""
    return db.scalar(select(User).where(User.email == email))


def get_by_id(db: Session, user_id: UUID) -> User | None:
    """Busca una cuenta por UUID."""
    return db.get(User, user_id)


def create(
    db: Session,
    *,
    email: str,
    password_hash: str,
    role: str,
    display_name: str,
    student_number: str | None = None,
) -> User:
    """Crea una cuenta y su perfil si corresponde a un estudiante."""
    user = User(
        email=email,
        password_hash=password_hash,
        role=role,
        display_name=display_name,
    )
    db.add(user)
    db.flush()
    if role == "estudiante":
        db.add(
            StudentProfile(
                user_id=user.id,
                student_number=student_number or str(user.id),
                display_name=display_name,
            )
        )
    return user
