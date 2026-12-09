"""Persistencia de materias y matrículas."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.base import Course, Enrollment


def get_course(db: Session, course_id: UUID) -> Course | None:
    """Busca una materia por UUID."""
    return db.get(Course, course_id)


def list_courses(db: Session, *, role: str, user_id: UUID) -> list[Course]:
    """Lista materias visibles para el rol y usuario."""
    query = select(Course)
    if role == "profesor":
        query = query.where(Course.professor_id == user_id)
    elif role == "estudiante":
        query = query.join(Enrollment, Enrollment.course_id == Course.id).where(
            Enrollment.student_id == user_id, Enrollment.status == "aprobada"
        )
    return list(db.scalars(query.order_by(Course.code)).all())


def create_course(db: Session, *, code: str, name: str, professor_id: UUID) -> Course:
    """Crea una materia."""
    course = Course(code=code, name=name, professor_id=professor_id)
    db.add(course)
    db.flush()
    return course


