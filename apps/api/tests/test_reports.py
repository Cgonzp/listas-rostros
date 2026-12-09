"""Autorización y contrato de exportación CSV."""

import csv
from collections.abc import Callable
from datetime import UTC, datetime
from io import StringIO

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.db.base import Attendance, ClassSession, Course, User


def test_professor_exports_course_attendance_and_other_roles_are_denied(
    client: TestClient,
    db_session: Session,
    create_user: Callable[..., User],
    login_as: Callable[[TestClient, User], str],
) -> None:
    """El CSV contiene encabezados y todas las filas del curso, con autorización por rol."""
    professor = create_user(role="profesor", email="csv.prof@example.com")
    other_professor = create_user(role="profesor", email="csv.other@example.com")
    student = create_user(email="csv.student@example.com", display_name="Ana Pérez")
    course = Course(code="BIO-101", name="Biología", professor_id=professor.id)
    db_session.add(course)
    db_session.flush()
    sessions = [
        ClassSession(
            course_id=course.id,
            starts_at=datetime(2026, 12, 8 + index, 9, tzinfo=UTC),
        )
        for index in (0, 1)
    ]
    db_session.add_all(sessions)
    db_session.flush()
    db_session.add_all(
        [
            Attendance(
                class_session_id=sessions[0].id,
                student_id=student.id,
                source="facial",
                distance=0.12,
                created_at=datetime(2026, 12, 8, 9, 5, tzinfo=UTC),
            ),
            Attendance(
                class_session_id=sessions[1].id,
                student_id=student.id,
                source="manual",
                reason="Verificación en aula",
                created_at=datetime(2026, 12, 9, 9, 5, tzinfo=UTC),
            ),
        ]
    )
    db_session.commit()

    login_as(client, professor)
    url = f"/courses/{course.id}/attendance.csv"
    response = client.get(url)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert response.headers["content-disposition"] == (
        'attachment; filename="attendance_BIO-101.csv"'
    )
    rows = list(csv.reader(StringIO(response.text)))
    assert rows[0] == [
        "student_code",
        "display_name",
        "email",
        "recorded_at",
        "source",
        "distance",
        "reason",
    ]
    assert len(rows) == 3
    assert rows[1][0] == str(student.id)
    assert rows[1][4:6] == ["facial", "0.12"]
    assert rows[2][4:] == ["manual", "", "Verificación en aula"]

    login_as(client, other_professor)
    assert client.get(url).status_code == 403
    login_as(client, student)
    assert client.get(url).status_code == 403
