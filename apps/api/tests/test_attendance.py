"""Flujos HTTP de enrolamiento y asistencia sobre PostgreSQL real."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from io import BytesIO
from typing import Any, cast
from uuid import UUID

from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.adapters.clock import FakeClock
from app.adapters.fake_recognizer import FakeRecognizer
from app.db.base import (
    Attendance,
    AuditLog,
    ClassSession,
    Consent,
    Course,
    Enrollment,
    FaceEmbedding,
    User,
)


def png_bytes(color: tuple[int, int, int] = (120, 80, 60)) -> bytes:
    """Imagen PNG válida para los endpoints multipart."""
    image = Image.new("RGB", (24, 24), color)
    content = BytesIO()
    image.save(content, format="PNG")
    return content.getvalue()


def prepare_course(
    db: Session,
    create_user: Callable[..., User],
    *,
    student: User | None = None,
    close: bool = False,
) -> tuple[User, User, Course, ClassSession]:
    student_user = student or create_user(email="learner@example.com")
    professor = create_user(role="profesor", email="prof@example.com")
    course = Course(code=f"C-{professor.id.hex[:6]}", name="Física", professor_id=professor.id)
    db.add(course)
    db.flush()
    db.add(Enrollment(student_id=student_user.id, course_id=course.id, status="aprobada"))
    session = ClassSession(
        course_id=course.id,
        starts_at=datetime(2026, 12, 9, 12, tzinfo=UTC),
        ends_at=datetime(2026, 12, 9, 13, tzinfo=UTC) if close else None,
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return student_user, professor, course, session


def csrf_headers(token: str) -> dict[str, str]:
    return {"X-CSRF-Token": token}


def test_enroll_and_facial_attendance_are_idempotent(
    client: TestClient,
    db_session: Session,
    create_user: Callable[..., User],
    login_as: Callable[[TestClient, User], str],
) -> None:
    student, _professor, _course, session = prepare_course(db_session, create_user)
    db_session.add(Consent(user_id=student.id, text_version="2026-12-01"))
    db_session.commit()
    token = login_as(client, student)
    photo = png_bytes()
    enroll = client.post(
        "/students/me/face",
        headers=csrf_headers(token),
        files={"image": ("face.png", photo, "image/png")},
    )
    assert enroll.status_code == 204
    assert db_session.get(FaceEmbedding, student.id) is not None
    url = f"/class_sessions/{session.id}/attendance/facial"
    first = client.post(
        url, headers=csrf_headers(token), files={"image": ("face.png", photo, "image/png")}
    )
    again = client.post(
        url, headers=csrf_headers(token), files={"image": ("face.png", photo, "image/png")}
    )
    assert first.status_code == 201
    assert first.json()["created"] is True
    assert again.status_code == 200
    assert again.json()["created"] is False
    assert db_session.scalar(select(func.count()).select_from(Attendance)) == 1
    assert db_session.scalar(select(Attendance.source)) == "facial"
    assert (
        db_session.scalar(
            select(func.count()).select_from(AuditLog).where(AuditLog.action == "face.enroll")
        )
        == 1
    )
    assert (
        db_session.scalar(
            select(func.count()).select_from(AuditLog).where(AuditLog.action == "attendance.facial")
        )
        == 2
    )


def test_unenrolled_student_cannot_mark_facial_attendance(
    client: TestClient,
    db_session: Session,
    create_user: Callable[..., User],
    login_as: Callable[[TestClient, User], str],
) -> None:
    student, _prof, _course, session = prepare_course(db_session, create_user)
    outsider = create_user(email="outsider@example.com")
    token = login_as(client, outsider)
    response = client.post(
        f"/class_sessions/{session.id}/attendance/facial",
        headers=csrf_headers(token),
        files={"image": ("face.png", png_bytes(), "image/png")},
    )
    assert response.status_code == 403
    assert db_session.get(FaceEmbedding, student.id) is None


def test_missing_embedding_and_closed_session_are_rejected(
    client: TestClient,
    db_session: Session,
    create_user: Callable[..., User],
    login_as: Callable[[TestClient, User], str],
) -> None:
    student, _prof, _course, session = prepare_course(db_session, create_user)
    token = login_as(client, student)
    response = client.post(
        f"/class_sessions/{session.id}/attendance/facial",
        headers=csrf_headers(token),
        files={"image": ("face.png", png_bytes(), "image/png")},
    )
    assert response.status_code == 403
    session.ends_at = datetime(2026, 12, 9, 13, tzinfo=UTC)
    db_session.commit()
    db_session.add(
        FaceEmbedding(
            student_id=student.id,
            embedding=FakeRecognizer().embed(png_bytes()).tolist(),
            model_version="fake",
        )
    )
    db_session.commit()
    closed = client.post(
        f"/class_sessions/{session.id}/attendance/facial",
        headers=csrf_headers(token),
        files={"image": ("face.png", png_bytes(), "image/png")},
    )
    assert closed.status_code == 409


def test_manual_attendance_requires_course_professor_and_is_idempotent(
    client: TestClient,
    db_session: Session,
    create_user: Callable[..., User],
    login_as: Callable[[TestClient, User], str],
) -> None:
    student, professor, _course, session = prepare_course(db_session, create_user)
    token = login_as(client, professor)
    url = f"/class_sessions/{session.id}/attendance/manual"
    payload = {"student_id": str(student.id), "reason": "Verificación presencial"}
    first = client.post(url, json=payload, headers=csrf_headers(token))
    duplicate = client.post(url, json=payload, headers=csrf_headers(token))
    assert first.status_code == 201
    assert duplicate.status_code == 200
    row = db_session.scalar(select(Attendance))
    assert row is not None
    assert row.source == "manual"
    assert row.reason == payload["reason"]

    other_professor = create_user(role="profesor", email="other-prof@example.com")
    other_token = login_as(client, other_professor)
    assert client.post(url, json=payload, headers=csrf_headers(other_token)).status_code == 403
    student_token = login_as(client, student)
    assert client.post(url, json=payload, headers=csrf_headers(student_token)).status_code == 403


def test_face_enrollment_requires_consent_and_threshold_must_be_calibrated(
    client: TestClient,
    db_session: Session,
    create_user: Callable[..., User],
    login_as: Callable[[TestClient, User], str],
) -> None:
    student, _prof, _course, session = prepare_course(db_session, create_user)
    token = login_as(client, student)
    photo = png_bytes()
    denied = client.post(
        "/students/me/face",
        headers=csrf_headers(token),
        files={"image": ("face.png", photo, "image/png")},
    )
    assert denied.status_code == 403
    db_session.add(Consent(user_id=student.id, text_version="2026-12-01"))
    db_session.add(
        FaceEmbedding(
            student_id=student.id,
            embedding=FakeRecognizer().embed(photo).tolist(),
            model_version="fake",
        )
    )
    db_session.commit()
    cast(Any, client.app).state.settings.recognition_threshold = None
    unavailable = client.post(
        f"/class_sessions/{session.id}/attendance/facial",
        headers=csrf_headers(token),
        files={"image": ("face.png", photo, "image/png")},
    )
    assert unavailable.status_code == 503
    assert "umbral no calibrado" in unavailable.json()["detail"].lower()


def test_delete_face_removes_embedding(
    client: TestClient,
    db_session: Session,
    create_user: Callable[..., User],
    login_as: Callable[[TestClient, User], str],
) -> None:
    student = create_user()
    db_session.add(Consent(user_id=student.id, text_version="2026-12-01"))
    db_session.add(
        FaceEmbedding(
            student_id=student.id,
            embedding=FakeRecognizer().embed(b"face").tolist(),
            model_version="fake",
        )
    )
    db_session.commit()
    token = login_as(client, student)
    response = client.delete("/students/me/face", headers=csrf_headers(token))
    assert response.status_code == 204
    assert db_session.get(FaceEmbedding, student.id) is None
    assert (
        db_session.scalar(select(AuditLog.action).where(AuditLog.action == "face.delete"))
        == "face.delete"
    )


def test_professor_can_open_and_close_class_session(
    client: TestClient,
    db_session: Session,
    fake_clock: FakeClock,
    create_user: Callable[..., User],
    login_as: Callable[[TestClient, User], str],
) -> None:
    professor = create_user(role="profesor", email="session-prof@example.com")
    course = Course(code="OPEN-1", name="Laboratorio", professor_id=professor.id)
    db_session.add(course)
    db_session.commit()
    token = login_as(client, professor)
    opened = client.post(f"/courses/{course.id}/class_sessions", headers=csrf_headers(token))
    assert opened.status_code == 201
    session_id = opened.json()["id"]
    fake_clock.advance(timedelta(milliseconds=1))
    closed = client.patch(f"/class_sessions/{session_id}", headers=csrf_headers(token))
    assert closed.status_code == 204
    session = db_session.get(ClassSession, UUID(session_id))
    assert session is not None
    assert session.ends_at is not None
