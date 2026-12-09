"""Adaptador determinista para pruebas.

No hace reconocimiento real. Se usa en tests y como default en docker compose up.
"""

import hashlib

import numpy as np

from app.adapters.face_recognizer import Embedding, cosine_distance


class FakeRecognizer:
    """Genera vectores repetibles a partir del contenido de la imagen."""

    def embed(self, image_bytes: bytes) -> Embedding:
        """Devuelve un vector float32 de 512 dimensiones y norma unitaria."""
        seed = hashlib.sha256(image_bytes).digest()
        stream = hashlib.shake_256(seed).digest(512 * 4)
        raw = np.frombuffer(stream, dtype=np.uint32).astype(np.float64)
        vector = (raw / np.float64(2**32 - 1) * 2.0 - 1.0).astype(np.float32)
        norm = float(np.linalg.norm(vector))
        if norm == 0:
            vector[0] = 1.0
            norm = 1.0
        return np.asarray(vector / norm, dtype=np.float32)

    def distance(self, a: Embedding, b: Embedding) -> float:
        """Usa la distancia coseno compartida."""
        return cosine_distance(a, b)
