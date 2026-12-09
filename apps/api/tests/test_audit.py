"""Pruebas de auditoría de acciones sensibles."""

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.base import AuditLog, Course, Enrollment
from tests.conftest import LoginFactory, UserFactory


def test_approval_writes_audit_event(
    client: TestClient,
    create_user: UserFactory,
    login_as: LoginFactory,
    db_session: Session,
) -> None:
    """Aprobar matrícula produce audit_log con acción estable."""
    professor = create_user("profesor", "audit.prof@example.com")
    student = create_user("estudiante", "audit.student@example.com")
    course = Course(code="AUD-1", name="Auditoría", professor_id=professor.id)
    db_session.add(course)
    db_session.flush()
    enrollment = Enrollment(course_id=course.id, student_id=student.id, status="pendiente")
    db_session.add(enrollment)
    db_session.commit()
    csrf = login_as(client, professor)

    response = client.patch(
        f"/enrollments/{enrollment.id}",
        json={"status": "aprobada"},
        headers={"X-CSRF-Token": csrf},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "aprobada"
    db_session.expire_all()
    event = db_session.scalar(
        select(AuditLog).where(
            AuditLog.actor_user_id == professor.id,
            AuditLog.action == "enrollment.approve",
            AuditLog.entity_id == enrollment.id,
        )
    )
    assert event is not None
