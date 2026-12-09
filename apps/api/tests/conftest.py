"""Fixtures de integración contra PostgreSQL real."""

from collections.abc import Generator
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.adapters.clock import FakeClock
from app.adapters.fake_recognizer import FakeRecognizer
from app.config import Settings, settings
from app.db.base import StudentProfile, User
from app.db.session import SessionLocal, engine
from app.main import create_app
from app.services.auth import hash_password

TEST_PASSWORD = "Correct-Horse-Battery-Staple-42!"


class UserFactory(Protocol):
    """Constructor callable de usuarios para pruebas."""

    def __call__(
        self,
        role: str = "estudiante",
        email: str = "user@example.com",
        password: str = TEST_PASSWORD,
        display_name: str = "Test User",
    ) -> User: ...


class LoginFactory(Protocol):
    """Inicio de sesión callable para pruebas HTTP."""

    def __call__(self, client: TestClient, user: User) -> str: ...


@pytest.fixture(scope="session", autouse=True)
def migrate_test_database() -> None:
    """Aplica la cadena de migraciones antes de ejecutar pruebas."""
    api_dir = Path(__file__).resolve().parents[1]
    config = Config(str(api_dir / "alembic.ini"))
    config.set_main_option("script_location", str(api_dir / "alembic"))
    config.set_main_option("sqlalchemy.url", settings.database_url.replace("%", "%%"))
    command.upgrade(config, "head")


@pytest.fixture(autouse=True)
def clear_database(migrate_test_database: None) -> None:
    """Aísla cada caso limpiando tablas de dominio con cascada."""
    del migrate_test_database
    with engine.begin() as connection:
        connection.execute(
            text(
                "TRUNCATE TABLE auth_attempts, user_sessions, audit_log, consents, "
                "face_embeddings, attendance, class_sessions, enrollments, courses, "
                "student_profiles, users CASCADE"
            )
        )


@pytest.fixture
def fake_clock() -> FakeClock:
    """Reloj fijo en UTC para límites y expiración."""
    return FakeClock(datetime(2026, 12, 9, 12, 0, tzinfo=UTC))


@pytest.fixture
def db_session(clear_database: None) -> Generator[Session, None, None]:
    """Sesión de aserciones para las pruebas."""
    del clear_database
    with SessionLocal() as db:
        yield db
        db.rollback()


@pytest.fixture
def client(fake_clock: FakeClock, db_session: Session) -> Generator[TestClient, None, None]:
    """Cliente HTTP con el reloj de prueba inyectado."""
    del db_session
    test_settings = Settings(
        database_url=settings.database_url,
        recognition_threshold=0.2,
        recognition_margin=0.05,
    )
    with TestClient(
        create_app(clock=fake_clock, recognizer=FakeRecognizer(), app_settings=test_settings)
    ) as test_client:
        yield test_client


@pytest.fixture
def create_user(db_session: Session) -> UserFactory:
    """Crea una cuenta de fixture y su perfil de estudiante si aplica."""

    def factory(
        role: str = "estudiante",
        email: str = "user@example.com",
        password: str = TEST_PASSWORD,
        display_name: str = "Test User",
    ) -> User:
        user = User(
            email=email,
            password_hash=hash_password(password),
            role=role,
            display_name=display_name,
        )
        db_session.add(user)
        db_session.flush()
        if role == "estudiante":
            db_session.add(
                StudentProfile(
                    user_id=user.id,
                    student_number=str(user.id),
                    display_name=display_name,
                )
            )
        db_session.commit()
        db_session.refresh(user)
        return user

    return factory


@pytest.fixture
def login_as() -> LoginFactory:
    """Inicia sesión y devuelve el CSRF token; TestClient retiene la cookie."""

    def login(client: TestClient, user: User) -> str:
        response = client.post(
            "/auth/login",
            json={"email": user.email, "password": TEST_PASSWORD},
        )
        if response.status_code != 200:
            raise AssertionError(f"No se pudo iniciar sesión: {response.status_code}")
        return str(response.json()["csrf_token"])

    return login
