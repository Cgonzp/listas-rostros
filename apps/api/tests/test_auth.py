"""Pruebas de registro, sesión y mitigación de fuerza bruta."""

from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters.clock import FakeClock
from app.db.base import AuditLog, AuthAttempt, Consent, StudentProfile, User, UserSession
from tests.conftest import TEST_PASSWORD, LoginFactory, UserFactory

CONSENT_VERSION = "2026-12-01"


def test_register_creates_profile_and_consent(client: TestClient, db_session: Session) -> None:
    """El registro persiste estudiante, perfil y texto aceptado."""
    response = client.post(
        "/auth/register",
        json={
            "email": "new.student@example.com",
            "password": TEST_PASSWORD,
            "display_name": "New Student",
            "consent_version": CONSENT_VERSION,
        },
    )
    assert response.status_code == 201
    user = db_session.scalar(select(User).where(User.email == "new.student@example.com"))
    assert user is not None
    assert user.role == "estudiante"
    assert db_session.get(StudentProfile, user.id) is not None
    consent = db_session.scalar(select(Consent).where(Consent.user_id == user.id))
    assert consent is not None
    assert consent.text_version == CONSENT_VERSION


def test_register_requires_consent(client: TestClient) -> None:
    """La validación rechaza solicitudes sin versión de consentimiento."""
    response = client.post(
        "/auth/register",
        json={
            "email": "no.consent@example.com",
            "password": TEST_PASSWORD,
            "display_name": "No Consent",
        },
    )
    assert response.status_code == 422


def test_register_rejects_privileged_role(client: TestClient) -> None:
    """El registro público no permite autoasignar roles privilegiados."""
    response = client.post(
        "/auth/register",
        json={
            "email": "admin@example.com",
            "password": TEST_PASSWORD,
            "display_name": "Admin",
            "consent_version": CONSENT_VERSION,
            "role": "administrador",
        },
    )
    assert response.status_code == 422


def test_login_returns_http_only_cookie_csrf_and_stores_hash(
    client: TestClient,
    create_user: UserFactory,
    db_session: Session,
) -> None:
    """Login expone cookie HttpOnly pero solo conserva su hash en DB."""
    user = create_user("estudiante", "login@example.com")
    response = client.post(
        "/auth/login",
        json={"email": user.email, "password": TEST_PASSWORD},
    )
    assert response.status_code == 200
    cookie = response.cookies.get("session")
    assert cookie is not None
    assert "httponly" in response.headers["set-cookie"].lower()
    assert response.json()["csrf_token"]
    stored = db_session.scalar(select(UserSession).where(UserSession.user_id == user.id))
    assert stored is not None
    assert stored.token_hash != cookie
    assert stored.csrf_token == response.json()["csrf_token"]


def test_bad_password_returns_401_and_records_attempt(
    client: TestClient,
    create_user: UserFactory,
    db_session: Session,
) -> None:
    """Las credenciales incorrectas producen error genérico y persistencia."""
    create_user("estudiante", "wrong@example.com")
    response = client.post(
        "/auth/login",
        json={"email": "wrong@example.com", "password": "incorrect-password"},
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "Credenciales inválidas"
    attempt = db_session.scalar(
        select(AuthAttempt).where(AuthAttempt.identifier == "wrong@example.com")
    )
    assert attempt is not None
    assert attempt.kind == "login"
    assert attempt.success is False


def test_five_failed_logins_are_rate_limited_on_sixth(
    client: TestClient, create_user: UserFactory
) -> None:
    """El sexto intento durante la ventana recibe 429 y Retry-After."""
    create_user("estudiante", "brute@example.com")
    for _ in range(5):
        response = client.post(
            "/auth/login",
            json={"email": "brute@example.com", "password": "incorrect-password"},
        )
        assert response.status_code == 401
    response = client.post(
        "/auth/login",
        json={"email": "brute@example.com", "password": TEST_PASSWORD},
    )
    assert response.status_code == 429
    assert int(response.headers["retry-after"]) > 0


def test_locked_account_returns_423(
    client: TestClient,
    create_user: UserFactory,
    fake_clock: FakeClock,
    db_session: Session,
) -> None:
    """Una cuenta con bloqueo futuro recibe 423 antes de verificar contraseña."""
    user = create_user("estudiante", "locked@example.com")
    user.locked_until = fake_clock.now() + timedelta(minutes=5)
    db_session.commit()
    response = client.post(
        "/auth/login",
        json={"email": user.email, "password": TEST_PASSWORD},
    )
    assert response.status_code == 423


def test_logout_revokes_session_and_me_returns_401(
    client: TestClient, create_user: UserFactory, login_as: LoginFactory
) -> None:
    """Cerrar sesión revoca su credencial y elimina el acceso actual."""
    user = create_user("estudiante", "logout@example.com")
    csrf_token = login_as(client, user)
    response = client.post("/auth/logout", headers={"X-CSRF-Token": csrf_token})
    assert response.status_code == 204
    assert client.get("/auth/me").status_code == 401


def test_login_success_writes_audit(
    client: TestClient,
    create_user: UserFactory,
    db_session: Session,
    login_as: LoginFactory,
) -> None:
    """Un login correcto escribe auth.login."""
    user = create_user("estudiante", "audit.login@example.com")
    login_as(client, user)
    db_session.expire_all()
    event = db_session.scalar(
        select(AuditLog).where(AuditLog.actor_user_id == user.id, AuditLog.action == "auth.login")
    )
    assert event is not None
