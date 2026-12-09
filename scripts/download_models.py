"""Descarga solo los dos pesos aprobados para respetar alcance y licencias documentadas."""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path
from urllib.request import urlretrieve

MODELS = {
    "glintr100.onnx": (
        "https://huggingface.co/fal/AuraFace-v1/resolve/94ee6ceb788a98a88807db884ae1f00d7e070d23/glintr100.onnx",
        "a7933ea5330113b01c9b60351d8f4c33003f145d8470ac5f0e52ee2effe25c60",
    ),
    "face_detection_yunet_2023mar.onnx": (
        "https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx",
        "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4",
    ),
}


def sha256(path: Path) -> str:
    """Calcula SHA-256 en bloques para no cargar los pesos completos en memoria."""
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for block in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> int:
    """Descarga y verifica exactamente los dos archivos permitidos."""
    root = Path(__file__).resolve().parents[1] / "models"
    root.mkdir(parents=True, exist_ok=True)
    for filename, (url, expected) in MODELS.items():
        destination = root / filename
        print(f"Descargando {filename}...")
        try:
            urlretrieve(url, destination)  # noqa: S310 - URL fijo HTTPS, listado en MODELS.
        except OSError as exc:
            destination.unlink(missing_ok=True)
            print(f"Falló la descarga de {filename}: {exc}", file=sys.stderr)
            return 1
        actual = sha256(destination)
        if actual != expected:
            destination.unlink(missing_ok=True)
            print(
                f"SHA-256 incorrecto para {filename}: esperado {expected}, "
                f"recibido {actual}; archivo eliminado.",
                file=sys.stderr,
            )
            return 1
        print(f"Verificado: {destination}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
