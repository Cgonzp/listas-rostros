"""Rutas de materias y matrículas protegidas por rol y pertenencia."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.adapters.clock import Clock
from app.db.base import Course, Enrollment, User
from app.deps.auth import get_clock, get_current_user, get_db, require_csrf
from app.services import courses as course_service

router = APIRouter()


class CourseCreate(BaseModel):
    """Datos de creación de materia."""

    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=1, max_length=80)
    name: str = Field(min_length=1, max_length=200)
    professor_id: UUID | None = None


class CourseResponse(BaseModel):
    """Materia visible para el actor."""

    id: UUID
    code: str
    name: str
    professor_id: UUID
    created_at: datetime

    @classmethod
    def from_model(cls, course: Course) -> "CourseResponse":
        return cls(
            id=course.id,
            code=course.code,
            name=course.name,
            professor_id=course.professor_id,
            created_at=course.created_at,
        )


class EnrollmentResponse(BaseModel):
    """Estado de una solicitud de matrícula."""

    id: UUID
    course_id: UUID
    student_id: UUID
    status: str
    decided_by: UUID | None
    decided_at: datetime | None
    created_at: datetime

    @classmethod
    def from_model(cls, enrollment: Enrollment) -> "EnrollmentResponse":
        return cls(
            id=enrollment.id,
            course_id=enrollment.course_id,
            student_id=enrollment.student_id,
            status=enrollment.status,
            decided_by=enrollment.decided_by,
            decided_at=enrollment.decided_at,
            created_at=enrollment.created_at,
        )


class EnrollmentDecision(BaseModel):
    """Decisión del profesor sobre una solicitud."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["aprobada", "rechazada"]


@router.post("/courses", response_model=CourseResponse, status_code=201)
def create_course(
    payload: CourseCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    _csrf: None = Depends(require_csrf),
) -> CourseResponse:
    """Crea una materia bajo el profesor actual o el profesor elegido por admin."""
    del _csrf
    course = course_service.create_course(
        db,
        user,
        code=payload.code,
        name=payload.name,
        professor_id=payload.professor_id,
    )
    return CourseResponse.from_model(course)


@router.get("/courses", response_model=list[CourseResponse])
def list_courses(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[CourseResponse]:
    """Lista materias según rol y pertenencia."""
    return [CourseResponse.from_model(item) for item in course_service.list_courses(db, user)]


@router.get("/courses/{course_id}", response_model=CourseResponse)
def get_course(
    course_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CourseResponse:
    """Obtiene una materia solo si pertenece al profesor o a matrícula aprobada."""
    return CourseResponse.from_model(course_service.get_course(db, user, course_id))


@router.post("/courses/{course_id}/enrollments", response_model=EnrollmentResponse, status_code=201)
def request_enrollment(
    course_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    _csrf: None = Depends(require_csrf),
) -> EnrollmentResponse:
    """Solicita matrícula para el estudiante autenticado."""
    del _csrf
    enrollment = course_service.request_enrollment(db, user, course_id)
    return EnrollmentResponse.from_model(enrollment)


@router.get("/courses/{course_id}/enrollments", response_model=list[EnrollmentResponse])
def list_enrollments(
    course_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[EnrollmentResponse]:
    """Lista solicitudes para el profesor responsable o administración."""
    enrollments = course_service.list_course_enrollments(db, user, course_id)
    return [EnrollmentResponse.from_model(item) for item in enrollments]


@router.get("/enrollments/{enrollment_id}", response_model=EnrollmentResponse)
def get_enrollment(
    enrollment_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EnrollmentResponse:
    """Obtiene una matrícula propia o perteneciente a una materia administrada."""
    enrollment = course_service.get_enrollment_for_user(db, user, enrollment_id)
    return EnrollmentResponse.from_model(enrollment)


@router.patch("/enrollments/{enrollment_id}", response_model=EnrollmentResponse)
def decide_enrollment(
    enrollment_id: UUID,
    payload: EnrollmentDecision,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    clock: Clock = Depends(get_clock),
    _csrf: None = Depends(require_csrf),
) -> EnrollmentResponse:
    """Aprueba o rechaza una matrícula del curso del profesor."""
    del _csrf
    enrollment = course_service.decide_enrollment(
        db, clock, user, enrollment_id, status=payload.status
    )
    return EnrollmentResponse.from_model(enrollment)
