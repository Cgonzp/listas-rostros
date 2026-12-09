"""Puerto y distancia común para los motores de embeddings faciales."""

from typing import Protocol

import numpy as np
from numpy.typing import NDArray

Embedding = NDArray[np.float32]


class FaceRecognizer(Protocol):
    """Motor que transforma una imagen en un vector facial unitario de 512 valores."""

    def embed(self, image_bytes: bytes) -> Embedding:
        """Devuelve el embedding float32 de una imagen."""

    def distance(self, a: Embedding, b: Embedding) -> float:
        """Devuelve distancia coseno; 0 es idéntico y 2 es opuesto."""


def cosine_distance(a: NDArray[np.floating], b: NDArray[np.floating]) -> float:
    """Calcula 1 - cosine_similarity para vectores; resultado nominal en [0, 2]."""
    norm_product = float(np.linalg.norm(a) * np.linalg.norm(b))
    if norm_product == 0:
        raise ValueError("No se puede comparar un embedding de norma cero")
    similarity = float(np.dot(a, b) / norm_product)
    return 1.0 - max(-1.0, min(1.0, similarity))
