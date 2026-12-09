"""YuNet (MIT) + AuraFace (Apache-2.0), pesos fijados y dataset de AuraFace no auditado.

AuraFace URL: https://huggingface.co/fal/AuraFace-v1/resolve/94ee6ceb788a98a88807db884ae1f00d7e070d23/glintr100.onnx
SHA-256: a7933ea5330113b01c9b60351d8f4c33003f145d8470ac5f0e52ee2effe25c60
YuNet URL: https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx
SHA-256: 8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4

Los cinco puntos se ajustan por mínimos cuadrados a la plantilla ArcFace 112x112:
minimizar ||s R p_i + t - q_i||² (transformación de similitud 2D).
"""

from pathlib import Path

import numpy as np
import onnxruntime as ort
from numpy.typing import NDArray
from PIL import Image

from app.adapters.face_recognizer import Embedding, cosine_distance
from app.domain.errors import MultipleFacesDetectedError, NoFaceDetectedError

_TEMPLATE = np.array(
    [
        [38.2946, 51.6963],
        [73.5318, 51.5014],
        [56.0252, 71.7366],
        [41.5493, 92.3655],
        [70.7299, 92.2041],
    ],
    dtype=np.float32,
)
_STRIDES = (8, 16, 32)


class YuNetAuraFaceRecognizer:
    """Inferencia CPU. YuNet MIT y AuraFace Apache 2.0; dataset AuraFace sin auditar."""

    def __init__(self, models_dir: Path) -> None:
        aura_path = models_dir / "glintr100.onnx"
        yunet_path = models_dir / "face_detection_yunet_2023mar.onnx"
        missing = [str(path) for path in (aura_path, yunet_path) if not path.is_file()]
        if missing:
            raise RuntimeError(
                "Faltan modelos: "
                + ", ".join(missing)
                + ". Ejecuta python scripts/download_models.py."
            )
        self._detector = ort.InferenceSession(str(yunet_path), providers=["CPUExecutionProvider"])
        self._embedder = ort.InferenceSession(str(aura_path), providers=["CPUExecutionProvider"])
        self._detector_input = self._detector.get_inputs()[0].name
        self._embedder_input = self._embedder.get_inputs()[0].name
        self._detector_shape = self._detector.get_inputs()[0].shape

    def embed(self, image_bytes: bytes) -> Embedding:
        """Detecta un único rostro, lo alinea y calcula su embedding AuraFace."""
        from io import BytesIO

        with Image.open(BytesIO(image_bytes)) as source:
            image = source.convert("RGB")
        image.thumbnail((640, 640), Image.Resampling.LANCZOS)
        rgb = np.asarray(image, dtype=np.uint8)
        height, width = rgb.shape[:2]
        input_shape = self._detector_shape
        input_height = int(input_shape[2]) if isinstance(input_shape[2], int) else 320
        input_width = int(input_shape[3]) if isinstance(input_shape[3], int) else 320
        scale = min(input_width / width, input_height / height)
        resized_width, resized_height = round(width * scale), round(height * scale)
        resized = np.asarray(image.resize((resized_width, resized_height)), dtype=np.uint8)
        canvas = np.zeros((input_height, input_width, 3), dtype=np.uint8)
        canvas[:resized_height, :resized_width] = resized
        tensor = canvas[:, :, ::-1].transpose(2, 0, 1)[None].astype(np.float32)
        outputs = self._detector.run(None, {self._detector_input: tensor})
        faces = self._decode_yunet(outputs, input_width, input_height, scale)
        if not faces:
            raise NoFaceDetectedError("No se detectó un rostro con confianza superior a 0.7")
        if len(faces) != 1:
            raise MultipleFacesDetectedError("La imagen debe contener exactamente un rostro")
        landmarks = faces[0]
        aligned = self._align(rgb, landmarks)
        crop = (aligned.astype(np.float32) - 127.5) / 128.0
        input_meta = self._embedder.get_inputs()[0]
        shape = input_meta.shape
        if len(shape) == 4 and shape[1] == 3:
            embed_input = crop.transpose(2, 0, 1)[None]
        else:
            embed_input = crop[None]
        result = np.asarray(
            self._embedder.run(None, {self._embedder_input: embed_input})[0]
        ).reshape(-1)
        if result.size != 512:
            raise RuntimeError(f"AuraFace devolvió {result.size} valores; se esperaban 512")
        norm = float(np.linalg.norm(result))
        if norm == 0:
            raise RuntimeError("AuraFace devolvió un embedding de norma cero")
        return np.asarray(result / norm, dtype=np.float32)

    @staticmethod
    def _decode_yunet(
        outputs: list[NDArray[np.floating]], width: int, height: int, scale: float
    ) -> list[NDArray[np.float32]]:
        """Decodifica cls/obj/bbox/kps de YuNet 2023mar y filtra score > 0.7."""
        named: dict[str, NDArray[np.floating]] = {}
        # ONNX Runtime returns values in model output order; the fixed YuNet model exposes
        # cls, obj, bbox, kps groups, each for strides 8, 16 and 32.
        for index, key in enumerate(
            [f"{kind}_{stride}" for kind in ("cls", "obj", "bbox", "kps") for stride in _STRIDES]
        ):
            if index < len(outputs):
                named[key] = outputs[index]
        candidates: list[tuple[float, NDArray[np.float32], NDArray[np.float32]]] = []
        for stride in _STRIDES:
            cls = named.get(f"cls_{stride}")
            obj = named.get(f"obj_{stride}")
            bbox = named.get(f"bbox_{stride}")
            kps = named.get(f"kps_{stride}")
            if cls is None or obj is None or bbox is None or kps is None:
                continue
            scores = np.sqrt(np.clip(cls.reshape(-1), 0, 1) * np.clip(obj.reshape(-1), 0, 1))
            box_values = bbox.reshape(-1, 4)
            point_values = kps.reshape(-1, 10)
            cols = width // stride
            for idx in np.flatnonzero(scores > 0.7):
                row, col = divmod(int(idx), cols)
                box = box_values[idx]
                center_x = (col + box[0]) * stride
                center_y = (row + box[1]) * stride
                box_width, box_height = np.exp(box[2:]) * stride
                bounds = np.array(
                    [
                        (center_x - box_width / 2) / scale,
                        (center_y - box_height / 2) / scale,
                        (center_x + box_width / 2) / scale,
                        (center_y + box_height / 2) / scale,
                    ],
                    dtype=np.float32,
                )
                points = point_values[idx].reshape(5, 2).copy()
                points[:, 0] = (points[:, 0] + col) * stride / scale
                points[:, 1] = (points[:, 1] + row) * stride / scale
                points[:, 0] = np.clip(points[:, 0], 0, (width // stride * stride) / scale)
                points[:, 1] = np.clip(points[:, 1], 0, (height // stride * stride) / scale)
                candidates.append((float(scores[idx]), bounds, points.astype(np.float32)))
        candidates.sort(key=lambda item: item[0], reverse=True)
        selected_boxes: list[NDArray[np.float32]] = []
        selected: list[NDArray[np.float32]] = []
        for _score, bounds, points in candidates:
            # Greedy NMS removes overlapping detections from the model's stride heads.
            area = max(0.0, float(bounds[2] - bounds[0])) * max(0.0, float(bounds[3] - bounds[1]))
            overlap = False
            for other in selected_boxes:
                ix = max(
                    0.0,
                    min(float(bounds[2]), float(other[2])) - max(float(bounds[0]), float(other[0])),
                )
                iy = max(
                    0.0,
                    min(float(bounds[3]), float(other[3])) - max(float(bounds[1]), float(other[1])),
                )
                intersection = ix * iy
                other_area = max(0.0, float(other[2] - other[0])) * max(
                    0.0, float(other[3] - other[1])
                )
                if intersection / max(area + other_area - intersection, 1e-9) > 0.3:
                    overlap = True
                    break
            if not overlap:
                selected_boxes.append(bounds)
                selected.append(points)
        return selected

    @staticmethod
    def _align(image: NDArray[np.uint8], source_points: NDArray[np.float32]) -> NDArray[np.uint8]:
        """Aplica warp inverso bilineal para la similitud ajustada a 112x112."""
        source = source_points.astype(np.float64)
        target = _TEMPLATE.astype(np.float64)
        source_mean, target_mean = source.mean(axis=0), target.mean(axis=0)
        centered_source, centered_target = source - source_mean, target - target_mean
        covariance = centered_source.T @ centered_target / len(source)
        u, singular, vt = np.linalg.svd(covariance)
        sign = np.eye(2)
        sign[1, 1] = np.linalg.det(u @ vt)
        rotation = u @ sign @ vt
        variance = float(np.mean(np.sum(centered_source**2, axis=1)))
        factor = float(np.sum(singular * np.diag(sign)) / variance)
        transform = np.eye(3)
        transform[:2, :2] = factor * rotation
        transform[:2, 2] = target_mean - factor * rotation @ source_mean
        inverse = np.linalg.inv(transform)
        yy, xx = np.mgrid[0:112, 0:112]
        coords = inverse @ np.stack([xx.ravel(), yy.ravel(), np.ones(112 * 112)])
        x, y = coords[0], coords[1]
        x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
        dx, dy = x - x0, y - y0
        h, w = image.shape[:2]
        x0c, x1c = np.clip(x0, 0, w - 1), np.clip(x0 + 1, 0, w - 1)
        y0c, y1c = np.clip(y0, 0, h - 1), np.clip(y0 + 1, 0, h - 1)
        sampled = (
            image[y0c, x0c] * ((1 - dx) * (1 - dy))[:, None]
            + image[y0c, x1c] * (dx * (1 - dy))[:, None]
            + image[y1c, x0c] * ((1 - dx) * dy)[:, None]
            + image[y1c, x1c] * (dx * dy)[:, None]
        )
        return np.asarray(sampled.reshape(112, 112, 3).clip(0, 255), dtype=np.uint8)

    def distance(self, a: Embedding, b: Embedding) -> float:
        """Usa la distancia coseno compartida."""
        return cosine_distance(a, b)
