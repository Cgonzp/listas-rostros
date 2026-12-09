"""Persistencia de solicitudes de matrícula."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.base import Enrollment


def get(db: Session, enrollment_id: UUID) -> Enrollment | None:
    """Busca una matrícula por UUID."""
    return db.get(Enrollment, enrollment_id)


def list_for_course(db: Session, course_id: UUID) -> list[Enrollment]:
    """Lista las matrículas de una materia."""
    query = select(Enrollment).where(Enrollment.course_id == course_id)
    return list(db.scalars(query.order_by(Enrollment.created_at)).all())


def create(db: Session, *, course_id: UUID, student_id: UUID) -> Enrollment:
    """Crea una solicitud pendiente."""
    enrollment = Enrollment(course_id=course_id, student_id=student_id, status="pendiente")
    db.add(enrollment)
    db.flush()
    return enrollment


def has_approved_course(db: Session, *, course_id: UUID, student_id: UUID) -> bool:
    """Comprueba matrícula aprobada sin consultar filas de otros estudiantes."""
    enrollment_id = db.scalar(
        select(Enrollment.id).where(
            Enrollment.course_id == course_id,
            Enrollment.student_id == student_id,
            Enrollment.status == "aprobada",
        )
    )
    return enrollment_id is not None
