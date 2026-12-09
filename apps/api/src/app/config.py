"""Configuración de la aplicación."""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Valores de configuración desde entorno o archivo .env."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore", env_ignore_empty=True)

    database_url: str = (
        "postgresql+psycopg://listas_rostros:change-me@localhost:5432/listas_rostros"
    )
    session_cookie_name: str = "session"
    session_ttl_minutes: int = 720
    session_cookie_secure: bool = False
    login_max_attempts: int = 5
    login_window_minutes: int = 15
    login_lock_minutes: int = 15
    csrf_header_name: str = "X-CSRF-Token"
    consent_version_required: str = "2026-12-01"
    recognizer: str = "fake"
    models_dir: Path = Path("/app/models")
    recognition_threshold: float | None = None
    recognition_margin: float = 0.05
    retention_days: int = 365


settings = Settings()
