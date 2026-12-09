"""Pruebas rápidas del motor determinista y su distancia común."""

import numpy as np

from app.adapters.face_recognizer import cosine_distance
from app.adapters.fake_recognizer import FakeRecognizer


def test_fake_recognizer_is_deterministic_and_normalized() -> None:
    recognizer = FakeRecognizer()
    first = recognizer.embed(b"imagen A")
    repeated = recognizer.embed(b"imagen A")
    other = recognizer.embed(b"imagen B")
    assert first.shape == (512,)
    assert np.isclose(np.linalg.norm(first), 1.0)
    assert np.array_equal(first, repeated)
    assert not np.array_equal(first, other)


def test_cosine_distance_covers_identical_and_opposite_vectors() -> None:
    vector = np.zeros(512, dtype=np.float32)
    vector[0] = 1
    opposite = -vector
    assert cosine_distance(vector, vector) == 0
    assert cosine_distance(vector, opposite) == 2
