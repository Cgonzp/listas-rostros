"""Pruebas de borrado de cuenta y plazo de retención biométrica."""

from collections.abc import Callable
from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters.clock import FakeClock
from app.adapters.fake_recognizer import FakeRecognizer
from app.db.base import (
    AuditLog,
    AuthAttempt,
    Consent,
    FaceEmbedding,
    StudentProfile,
    User,
    UserSession,
)
from app.services.retention import purge_old_embeddings


def test_delete_student_account_removes_biometric_data_and_audits(
    client: TestClient,
    db_session: Session,
    create_user: Callable[..., User],
    login_as: Callable[[TestClient, User], str],
) -> None:
    """El borrado cascada elimina la cuenta y conserva solo el evento sin identidad."""
    student = create_user(email="delete.me@example.com")
    student_id = student.id
    db_session.add(Consent(user_id=student_id, text_version="2026-12-01"))
    db_session.add(
        FaceEmbedding(
            student_id=student_id,
            embedding=FakeRecognizer().embed(b"face").tolist(),
            model_version="fake",
        )
    )
    db_session.commit()
    token = login_as(client, student)

    response = client.delete("/students/me", headers={"X-CSRF-Token": token})
    assert response.status_code == 204
    db_session.expire_all()
    assert db_session.get(User, student_id) is None
    assert db_session.get(StudentProfile, student_id) is None
    assert db_session.scalar(select(Consent.id).where(Consent.user_id == student_id)) is None
    assert db_session.get(FaceEmbedding, student_id) is None
    assert (
        db_session.scalar(select(UserSession.id).where(UserSession.user_id == student_id)) is None
    )
    assert (
        db_session.scalar(
            select(AuthAttempt.id).where(AuthAttempt.identifier == "delete.me@example.com")
        )
        is None
    )
    event = db_session.scalar(select(AuditLog).where(AuditLog.action == "account.delete"))
    assert event is not None
    assert event.actor_user_id is None
    assert event.entity_id is None


def test_retention_purge_deletes_only_old_embeddings_and_audits_count(
    db_session: Session,
    create_user: Callable[..., User],
    fake_clock: FakeClock,
) -> None:
    """La purga usa el reloj inyectado, conserva datos dentro del plazo y registra el total."""
    expired = create_user(email="expired@example.com")
    current = create_user(email="current@example.com")
    now = fake_clock.now()
    vector = FakeRecognizer().embed(b"same sample").tolist()
    db_session.add_all(
        [
            FaceEmbedding(
                student_id=expired.id,
                embedding=vector,
                model_version="fake",
                created_at=now - timedelta(days=366),
            ),
            FaceEmbedding(
                student_id=current.id,
                embedding=vector,
                model_version="fake",
                created_at=now - timedelta(days=1),
            ),
        ]
    )
    db_session.commit()
    deleted = purge_old_embeddings(db_session, fake_clock, retention_days=365)

    assert deleted == 1
    assert db_session.get(FaceEmbedding, expired.id) is None
    assert db_session.get(FaceEmbedding, current.id) is not None
    event = db_session.scalar(select(AuditLog).where(AuditLog.action == "retention.purge"))
    assert event is not None
    assert event.details == {"deleted": 1}
    assert event.actor_user_id is None
