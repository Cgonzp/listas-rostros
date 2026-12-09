"""Punto de entrada ASGI."""

from collections.abc import Callable

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session as DbSession

from app.adapters.clock import Clock, SystemClock
from app.adapters.face_recognizer import FaceRecognizer
from app.adapters.recognizer_factory import build_recognizer
from app.config import Settings, settings
from app.db.session import SessionLocal
from app.domain.errors import DomainError, TooManyAttempts
from app.routers.auth import router as auth_router
from app.routers.courses import router as courses_router
from app.routers.health import router as health_router
from app.routers.privacy import router as privacy_router
from app.routers.recognition import router as recognition_router
from app.routers.reports import router as reports_router


def create_app(
    *,
    clock: Clock | None = None,
    session_factory: Callable[[], DbSession] | None = None,
    recognizer: FaceRecognizer | None = None,
    app_settings: Settings = settings,
) -> FastAPI:
    """Construye la API con reloj y sesiones inyectables."""
    application = FastAPI(title="listas-rostros API", version="0.2.0")
    application.state.clock = clock or SystemClock()
    application.state.session_factory = session_factory or SessionLocal
    application.state.recognizer = recognizer or build_recognizer(app_settings)
    application.state.settings = app_settings
    application.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE"],
        allow_headers=["*"],
    )

    @application.exception_handler(DomainError)
    async def handle_domain_error(request: Request, error: DomainError) -> JSONResponse:
        del request
        headers = (
            {"Retry-After": str(error.retry_after)} if isinstance(error, TooManyAttempts) else None
        )
        return JSONResponse(
            status_code=error.status_code,
            content={"detail": error.detail},
            headers=headers,
        )

    application.include_router(health_router)
    application.include_router(auth_router, prefix="/auth", tags=["auth"])
    application.include_router(courses_router, tags=["courses"])
    application.include_router(recognition_router, tags=["recognition", "attendance"])
    application.include_router(reports_router, tags=["reports"])
    application.include_router(privacy_router, tags=["privacy"])
    return application


app = create_app()
