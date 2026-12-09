"""Estima FAR/FRR para pares de rostros etiquetados usando AuraFace real."""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "apps" / "api" / "src"))

from app.adapters.yunet_auraface_recognizer import YuNetAuraFaceRecognizer


def main() -> int:
    """Lee pares CSV: left,right,same; las rutas se resuelven bajo images-dir."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--pairs", type=Path, required=True, help="CSV con left,right,same"
    )
    parser.add_argument("--images-dir", type=Path, required=True)
    parser.add_argument("--models-dir", type=Path, default=Path("models"))
    args = parser.parse_args()
    try:
        recognizer = YuNetAuraFaceRecognizer(args.models_dir)
    except RuntimeError as exc:
        print(
            f"{exc} (descarga con python scripts/download_models.py)", file=sys.stderr
        )
        return 2
    distances: list[tuple[float, bool]] = []
    cache: dict[Path, object] = {}
    with args.pairs.open(encoding="utf-8", newline="") as file:
        reader = csv.DictReader(file)
        if not {"left", "right", "same"}.issubset(reader.fieldnames or []):
            parser.error("El CSV debe contener columnas left,right,same")
        for row in reader:
            paths = [args.images_dir / row[key] for key in ("left", "right")]
            embeddings = []
            for path in paths:
                if path not in cache:
                    cache[path] = recognizer.embed(path.read_bytes())
                embeddings.append(cache[path])
            distances.append(
                (
                    recognizer.distance(embeddings[0], embeddings[1]),
                    row["same"].lower() in {"1", "true", "yes", "si"},
                )
            )
    if not distances:
        parser.error("No hay pares etiquetados en el archivo")
    print("umbral\tFAR\tFRR\tFAR+FRR")
    best: tuple[float, float] | None = None
    candidates = [index / 1000 for index in range(0, 1001, 5)]
    eligible: list[tuple[float, float, float]] = []
    for threshold in candidates:
        impostors = [distance for distance, same in distances if not same]
        genuine = [distance for distance, same in distances if same]
        far = sum(distance <= threshold for distance in impostors) / max(
            len(impostors), 1
        )
        frr = sum(distance > threshold for distance in genuine) / max(len(genuine), 1)
        print(f"{threshold:.3f}\t{far:.4f}\t{frr:.4f}\t{far + frr:.4f}")
        if best is None or far + frr < best[0]:
            best = (far + frr, threshold)
        if far < 0.01:
            eligible.append((frr, threshold, far))
    if eligible:
        frr, threshold, far = min(eligible)
        print(f"Sugerido (FAR < 0.01): {threshold:.3f} (FAR={far:.4f}, FRR={frr:.4f})")
    elif best is not None:
        print(f"Sugerido (mínimo FAR+FRR): {best[1]:.3f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
