"""Pruebas de autorización por rol, curso y titularidad."""

from uuid import UUID

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.db.base import Course, Enrollment
from tests.conftest import LoginFactory, UserFactory


def _course(db_session: Session, professor_id: UUID, code: str) -> Course:
    course = Course(code=code, name=f"Materia {code}", professor_id=professor_id)
    db_session.add(course)
    db_session.commit()
    db_session.refresh(course)
    return course


def test_anonymous_cannot_list_courses(client: TestClient) -> None:
    """La lista de materias requiere sesión."""
    assert client.get("/courses").status_code == 401


def test_student_cannot_create_course(
    client: TestClient, create_user: UserFactory, login_as: LoginFactory
) -> None:
    """El rol estudiante recibe 403 al crear una materia."""
    student = create_user("estudiante", "student.create@example.com")
    csrf = login_as(client, student)
    response = client.post(
        "/courses",
        json={"code": "MAT-1", "name": "Matemáticas"},
        headers={"X-CSRF-Token": csrf},
    )
    assert response.status_code == 403


def test_professor_cannot_read_other_professors_course(
    client: TestClient,
    create_user: UserFactory,
    login_as: LoginFactory,
    db_session: Session,
) -> None:
    """Un profesor no accede a una materia ajena aunque conozca su UUID."""
    professor_a = create_user("profesor", "prof.a@example.com")
    professor_b = create_user("profesor", "prof.b@example.com")
    course = _course(db_session, professor_b.id, "BIO-2")
    login_as(client, professor_a)
    assert client.get(f"/courses/{course.id}").status_code == 403


def test_student_cannot_read_another_students_enrollment(
    client: TestClient,
    create_user: UserFactory,
    login_as: LoginFactory,
    db_session: Session,
) -> None:
    """Una matrícula ajena responde 403, aunque el identificador sea válido."""
    student_a = create_user("estudiante", "student.a@example.com")
    student_b = create_user("estudiante", "student.b@example.com")
    professor = create_user("profesor", "prof.enrollment@example.com")
    course = _course(db_session, professor.id, "HIS-3")
    enrollment = Enrollment(
        course_id=course.id,
        student_id=student_b.id,
        status="pendiente",
    )
    db_session.add(enrollment)
    db_session.commit()
    login_as(client, student_a)
    assert client.get(f"/enrollments/{enrollment.id}").status_code == 403


def test_post_without_csrf_is_forbidden(
    client: TestClient, create_user: UserFactory, login_as: LoginFactory
) -> None:
    """Las operaciones autenticadas de escritura requieren CSRF."""
    professor = create_user("profesor", "csrf.missing@example.com")
    login_as(client, professor)
    response = client.post("/courses", json={"code": "CSRF-1", "name": "CSRF"})
    assert response.status_code == 403


def test_post_with_csrf_from_another_session_is_forbidden(
    client: TestClient, create_user: UserFactory, login_as: LoginFactory
) -> None:
    """El CSRF de una sesión no autoriza la cookie de otra sesión."""
    professor = create_user("profesor", "csrf.other@example.com")
    csrf_first = login_as(client, professor)
    first_cookie = client.cookies.get("session")
    assert first_cookie is not None
    csrf_second = login_as(client, professor)
    client.cookies.set("session", first_cookie)
    response = client.post(
        "/courses",
        json={"code": "CSRF-2", "name": "CSRF"},
        headers={"X-CSRF-Token": csrf_second},
    )
    assert csrf_first != csrf_second
    assert response.status_code == 403
