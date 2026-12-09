"""Pruebas de estado de la API."""

from typing import Self

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.routers import health


def test_health_returns_ok(monkeypatch: pytest.MonkeyPatch) -> None:
    """Reporta servicio saludable cuando la conexión funciona."""

    class FakeConnection:
        def __enter__(self) -> Self:
            return self

        def __exit__(self, *_: object) -> None:
            return None

        def execute(self, _statement: object) -> None:
            return None

    class FakeEngine:
        def connect(self) -> FakeConnection:
            return FakeConnection()

    monkeypatch.setattr(health, "engine", FakeEngine())
    response = TestClient(app).get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}
