"""Reglas de rol y pertenencia a recursos."""

from uuid import UUID

from sqlalchemy.orm import Session

from app.db.base import Course, User
from app.domain.errors import PermissionDenied, ResourceNotFound
from app.repositories import courses as course_repository


def require_role(user: User, *roles: str) -> None:
    """Exige uno de los roles indicados."""
    if user.role not in roles:
        raise PermissionDenied("Permisos insuficientes")


def require_professor_of_course(db: Session, user: User, course_id: UUID) -> Course:
    """Exige que el usuario administre la materia, o sea administrador."""
    course = course_repository.get_course(db, course_id)
    if course is None:
        raise ResourceNotFound("Materia no encontrada")
    if user.role != "administrador" and (user.role != "profesor" or course.professor_id != user.id):
        raise PermissionDenied("No tienes acceso a esta materia")
    return course


def require_student_self(user: User, student_id: UUID) -> None:
    """Limita los datos de estudiante a su titular y administradores."""
    if user.role != "administrador" and (user.role != "estudiante" or user.id != student_id):
        raise PermissionDenied("No tienes acceso a los datos de este estudiante")
