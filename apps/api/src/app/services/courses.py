"""Casos de uso de materias y matrículas."""

from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.adapters.clock import Clock
from app.db.base import Course, Enrollment, User
from app.domain.errors import Conflict, PermissionDenied, ResourceNotFound
from app.repositories import courses as course_repository
from app.repositories import enrollments as enrollment_repository
from app.services.audit import record as audit_record
from app.services.authorization import (
    require_professor_of_course,
    require_role,
    require_student_self,
)


def create_course(
    db: Session, actor: User, *, code: str, name: str, professor_id: UUID | None
) -> Course:
    """Crea una materia a nombre del profesor autenticado o el elegido por admin."""
    require_role(actor, "profesor", "administrador")
    owner_id = actor.id if actor.role == "profesor" else professor_id
    if owner_id is None:
        raise Conflict("professor_id es obligatorio para administración", status_code=422)
    owner = db.get(User, owner_id)
    if owner is None or owner.role != "profesor":
        raise Conflict("El responsable debe ser un profesor", status_code=422)
    try:
        course = course_repository.create_course(db, code=code, name=name, professor_id=owner_id)
        audit_record(
            db,
            actor_id=actor.id,
            action="course.create",
            entity="course",
            entity_id=course.id,
            metadata={"code": code},
        )
        db.commit()
        db.refresh(course)
        return course
    except IntegrityError as error:
        db.rollback()
        raise Conflict("El código de materia ya está en uso") from error


def list_courses(db: Session, actor: User) -> list[Course]:
    """Devuelve las materias visibles para el usuario."""
    return course_repository.list_courses(db, role=actor.role, user_id=actor.id)


def get_course(db: Session, actor: User, course_id: UUID) -> Course:
    """Obtiene una materia solo si el usuario tiene pertenencia."""
    course = course_repository.get_course(db, course_id)
    if course is None:
        raise ResourceNotFound("Materia no encontrada")
    if actor.role == "administrador" or (
        actor.role == "profesor" and course.professor_id == actor.id
    ):
        return course
    if actor.role == "estudiante":
        if enrollment_repository.has_approved_course(
            db, course_id=course_id, student_id=actor.id
        ):
            return course
    raise PermissionDenied("No tienes acceso a esta materia")


def request_enrollment(db: Session, actor: User, course_id: UUID) -> Enrollment:
    """Crea una solicitud pendiente para el propio estudiante."""
    require_role(actor, "estudiante")
    if course_repository.get_course(db, course_id) is None:
        raise ResourceNotFound("Materia no encontrada")
    try:
        enrollment = enrollment_repository.create(
            db, course_id=course_id, student_id=actor.id
        )
        db.commit()
        db.refresh(enrollment)
        return enrollment
    except IntegrityError as error:
        db.rollback()
        raise Conflict("Ya existe una matrícula para esta materia") from error


def list_course_enrollments(db: Session, actor: User, course_id: UUID) -> list[Enrollment]:
    """Lista solicitudes solo para el profesor responsable o administrador."""
    require_role(actor, "profesor", "administrador")
    require_professor_of_course(db, actor, course_id)
    return enrollment_repository.list_for_course(db, course_id)


def get_enrollment_for_user(db: Session, actor: User, enrollment_id: UUID) -> Enrollment:
    """Recupera una matrícula aplicando autorización por pertenencia."""
    enrollment = enrollment_repository.get(db, enrollment_id)
    if enrollment is None:
        raise ResourceNotFound("Matrícula no encontrada")
    if actor.role == "administrador":
        return enrollment
    if actor.role == "estudiante":
        require_student_self(actor, enrollment.student_id)
        return enrollment
    require_professor_of_course(db, actor, enrollment.course_id)
    return enrollment


def decide_enrollment(
    db: Session,
    clock: Clock,
    actor: User,
    enrollment_id: UUID,
    *,
    status: str,
) -> Enrollment:
    """Aprueba o rechaza una solicitud bajo la materia del profesor."""
    require_role(actor, "profesor", "administrador")
    enrollment = enrollment_repository.get(db, enrollment_id)
    if enrollment is None:
        raise ResourceNotFound("Matrícula no encontrada")
    require_professor_of_course(db, actor, enrollment.course_id)
    if status not in {"aprobada", "rechazada"}:
        raise Conflict("status debe ser aprobada o rechazada", status_code=422)
    enrollment.status = status
    enrollment.decided_by = actor.id
    enrollment.decided_at = clock.now()
    action = "enrollment.approve" if status == "aprobada" else "enrollment.reject"
    audit_record(
        db,
        actor_id=actor.id,
        action=action,
        entity="enrollment",
        entity_id=enrollment.id,
        metadata={"status": status, "course_id": str(enrollment.course_id)},
    )
    db.commit()
    db.refresh(enrollment)
    return enrollment
