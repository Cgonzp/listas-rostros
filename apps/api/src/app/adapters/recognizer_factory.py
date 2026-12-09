"""Fábrica lazy de motores de reconocimiento facial."""

from app.adapters.face_recognizer import FaceRecognizer
from app.adapters.fake_recognizer import FakeRecognizer
from app.config import Settings


def build_recognizer(settings: Settings) -> FaceRecognizer:
    """Crea el adaptador indicado; el real solo se importa cuando se solicita."""
    if settings.recognizer == "real":
        from app.adapters.yunet_auraface_recognizer import YuNetAuraFaceRecognizer

        return YuNetAuraFaceRecognizer(models_dir=settings.models_dir)
    if settings.recognizer != "fake":
        raise ValueError("RECOGNIZER debe ser 'fake' o 'real'")
    return FakeRecognizer()
