"""Enrolamiento biométrico, reconocimiento, sesiones y asistencia."""

from io import BytesIO
from uuid import UUID

import numpy as np
from fastapi import APIRouter, Depends, File, Request, Response, UploadFile
from PIL import Image, UnidentifiedImageError
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.adapters.clock import Clock
from app.adapters.face_recognizer import FaceRecognizer
from app.config import Settings
from app.db.base import (
    Attendance,
    ClassSession,
    Consent,
    Enrollment,
    FaceEmbedding,
    User,
)
from app.deps.auth import get_clock, get_current_user, get_db, get_recognizer, require_csrf
from app.domain.errors import Conflict, DomainError, PermissionDenied, ResourceNotFound
from app.services import audit
from app.services.authorization import require_professor_of_course, require_role

router = APIRouter()
MAX_IMAGE_BYTES = 5 * 1024 * 1024


def _read_image(image: UploadFile) -> bytes:
    if image.content_type not in {"image/jpeg", "image/png"}:
        raise DomainError("La imagen debe ser JPEG o PNG", status_code=415)
    data = image.file.read(MAX_IMAGE_BYTES + 1)
    if len(data) > MAX_IMAGE_BYTES:
        raise DomainError("La imagen excede el límite de 5 MB", status_code=413)
    try:
        with Image.open(BytesIO(data)) as opened:
            if opened.format not in {"JPEG", "PNG"}:
                raise DomainError("La imagen debe ser JPEG o PNG", status_code=415)
            opened.verify()
    except (UnidentifiedImageError, OSError) as exc:
        raise DomainError("El archivo no contiene una imagen válida", status_code=422) from exc
    return data


def _approved(db: Session, course_id: UUID, student_id: UUID) -> bool:
    return (
        db.scalar(
            select(Enrollment.id).where(
                Enrollment.course_id == course_id,
                Enrollment.student_id == student_id,
                Enrollment.status == "aprobada",
            )
        )
        is not None
    )


def _session_or_404(db: Session, session_id: UUID) -> ClassSession:
    session = db.get(ClassSession, session_id)
    if session is None:
        raise ResourceNotFound("Sesión de clase no encontrada")
    return session


@router.post("/students/me/face", status_code=204)
def enroll_face(
    request: Request,
    image: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    recognizer: FaceRecognizer = Depends(get_recognizer),
    _csrf: None = Depends(require_csrf),
) -> None:
    """Enrola o reemplaza el embedding del estudiante con consentimiento vigente."""
    del _csrf
    require_role(user, "estudiante")
    app_settings = request.app.state.settings
    consent = db.scalar(
        select(Consent.id).where(
            Consent.user_id == user.id,
            Consent.text_version == app_settings.consent_version_required,
            Consent.revoked_at.is_(None),
        )
    )
    if consent is None:
        raise PermissionDenied("Se requiere consentimiento biométrico vigente")
    vector = recognizer.embed(_read_image(image))
    statement = insert(FaceEmbedding).values(
        student_id=user.id,
        embedding=vector.astype(np.float32).tolist(),
        model_version=type(recognizer).__name__,
    )
    statement = statement.on_conflict_do_update(
        index_elements=[FaceEmbedding.student_id],
        set_={
            "embedding": statement.excluded.embedding,
            "model_version": statement.excluded.model_version,
            "created_at": func.now(),
        },
    )
    db.execute(statement)
    audit.record(
        db, actor_id=user.id, action="face.enroll", entity="face_embeddings", entity_id=user.id
    )
    db.commit()


@router.delete("/students/me/face", status_code=204)
def delete_face(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    _csrf: None = Depends(require_csrf),
) -> None:
    """Elimina el vector facial del estudiante autenticado."""
    del _csrf
    require_role(user, "estudiante")
    db.query(FaceEmbedding).filter(FaceEmbedding.student_id == user.id).delete()
    audit.record(
        db, actor_id=user.id, action="face.delete", entity="face_embeddings", entity_id=user.id
    )
    db.commit()


@router.post("/courses/{course_id}/class_sessions", status_code=201)
def open_class_session(
    course_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    clock: Clock = Depends(get_clock),
    _csrf: None = Depends(require_csrf),
) -> dict[str, object]:
    """Abre una sesión para el profesor responsable del curso."""
    del _csrf
    require_professor_of_course(db, user, course_id)
    session = ClassSession(course_id=course_id, starts_at=clock.now())
    db.add(session)
    db.flush()
    audit.record(
        db,
        actor_id=user.id,
        action="class_session.open",
        entity="class_sessions",
        entity_id=session.id,
        metadata={"started_by": str(user.id)},
    )
    db.commit()
    return {
        "id": str(session.id),
        "course_id": str(course_id),
        "started_at": session.starts_at.isoformat(),
    }


@router.patch("/class_sessions/{session_id}", status_code=204)
def close_class_session(
    session_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    clock: Clock = Depends(get_clock),
    _csrf: None = Depends(require_csrf),
) -> None:
    """Cierra una sesión abierta del curso administrado por el profesor."""
    del _csrf
    session = _session_or_404(db, session_id)
    require_professor_of_course(db, user, session.course_id)
    if session.ends_at is not None:
        raise Conflict("La sesión ya está cerrada")
    session.ends_at = clock.now()
    audit.record(
        db,
        actor_id=user.id,
        action="class_session.close",
        entity="class_sessions",
        entity_id=session.id,
    )
    db.commit()


@router.post("/class_sessions/{session_id}/attendance/facial")
def facial_attendance(
    session_id: UUID,
    request: Request,
    response: Response,
    image: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    recognizer: FaceRecognizer = Depends(get_recognizer),
    _csrf: None = Depends(require_csrf),
) -> dict[str, object]:
    """Compara solo contra la matrícula aprobada y registra asistencia idempotente."""
    del _csrf
    require_role(user, "estudiante")
    session = _session_or_404(db, session_id)
    if session.ends_at is not None:
        raise Conflict("La sesión está cerrada")
    if not _approved(db, session.course_id, user.id):
        raise PermissionDenied("No tienes matrícula aprobada en este curso")
    app_settings = request.app.state.settings
    if not isinstance(app_settings, Settings) or app_settings.recognition_threshold is None:
        raise DomainError("Umbral no calibrado; configura RECOGNITION_THRESHOLD", status_code=503)
    probe = recognizer.embed(_read_image(image))
    matches = db.execute(
        select(FaceEmbedding.student_id, FaceEmbedding.embedding)
        .join(Enrollment, Enrollment.student_id == FaceEmbedding.student_id)
        .where(Enrollment.course_id == session.course_id, Enrollment.status == "aprobada")
    ).all()
    if not matches:
        raise PermissionDenied("No hay embeddings de estudiantes aprobados para comparar")
    scored = sorted(
        (recognizer.distance(probe, np.asarray(row.embedding, dtype=np.float32)), row.student_id)
        for row in matches
    )
    best_distance, best_student = scored[0]
    margin = scored[1][0] - best_distance if len(scored) > 1 else 2.0
    if (
        best_distance > app_settings.recognition_threshold
        or margin < app_settings.recognition_margin
    ):
        raise PermissionDenied("El rostro no coincide con suficiente confianza")
    if best_student != user.id:
        raise PermissionDenied("El rostro no coincide con el estudiante autenticado")
    statement = (
        insert(Attendance)
        .values(
            class_session_id=session.id,
            student_id=user.id,
            source="facial",
            distance=best_distance,
        )
        .on_conflict_do_nothing(index_elements=[Attendance.class_session_id, Attendance.student_id])
        .returning(Attendance.id)
    )
    inserted = db.scalar(statement)
    audit.record(
        db,
        actor_id=user.id,
        action="attendance.facial",
        entity="attendance",
        entity_id=user.id,
        metadata={"class_session_id": str(session.id), "distance": best_distance},
    )
    db.commit()
    response.status_code = 201 if inserted else 200
    return {"created": inserted is not None, "student_id": str(user.id), "distance": best_distance}


class ManualAttendance(BaseModel):
    """Datos obligatorios de una marcación manual."""

    model_config = ConfigDict(extra="forbid")
    student_id: UUID
    reason: str = Field(min_length=1, max_length=1000)


@router.post("/class_sessions/{session_id}/attendance/manual")
def manual_attendance(
    session_id: UUID,
    payload: ManualAttendance,
    response: Response,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    _csrf: None = Depends(require_csrf),
) -> dict[str, object]:
    """Marca asistencia manual bajo el profesor responsable, de forma idempotente."""
    del _csrf
    session = _session_or_404(db, session_id)
    require_professor_of_course(db, user, session.course_id)
    if session.ends_at is not None:
        raise Conflict("La sesión está cerrada")
    if not _approved(db, session.course_id, payload.student_id):
        raise PermissionDenied("El estudiante no tiene matrícula aprobada en este curso")
    statement = (
        insert(Attendance)
        .values(
            class_session_id=session.id,
            student_id=payload.student_id,
            source="manual",
            reason=payload.reason.strip(),
        )
        .on_conflict_do_nothing(index_elements=[Attendance.class_session_id, Attendance.student_id])
        .returning(Attendance.id)
    )
    inserted = db.scalar(statement)
    audit.record(
        db,
        actor_id=user.id,
        action="attendance.manual",
        entity="attendance",
        entity_id=payload.student_id,
        metadata={"class_session_id": str(session.id), "reason": payload.reason.strip()},
    )
    db.commit()
    response.status_code = 201 if inserted else 200
    return {"created": inserted is not None, "student_id": str(payload.student_id)}
