# ADR 0009: motor de reconocimiento facial

## Estado

Aceptado para Hito 3. El adaptador real es optativo; `FakeRecognizer` permanece como valor predeterminado.

## Decisión

Usar YuNet para localizar un único rostro y AuraFace (`glintr100.onnx`) para calcular un embedding de 512 dimensiones. El backend solo depende de ONNX Runtime en CPU y no importa OpenCV ni InsightFace. La alineación ajusta por mínimos cuadrados una transformación de similitud 2D sobre cinco landmarks hacia la plantilla facial 112×112; se aplica el warp inverso con interpolación bilineal. La entrada se normaliza como `(pixel - 127.5) / 128.0` y la salida a norma unitaria.

Los archivos autorizados y fijados son:

| Archivo | URL fijada/origen | SHA-256 | Licencia declarada |
| --- | --- | --- | --- |
| `glintr100.onnx` | [AuraFace-v1](https://huggingface.co/fal/AuraFace-v1/resolve/94ee6ceb788a98a88807db884ae1f00d7e070d23/glintr100.onnx) | `a7933ea5330113b01c9b60351d8f4c33003f145d8470ac5f0e52ee2effe25c60` | Apache 2.0 |
| `face_detection_yunet_2023mar.onnx` | [OpenCV Zoo](https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx) | `8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4` | MIT |

El dataset usado para entrenar AuraFace no fue auditado por este proyecto. Descarga solo esos dos archivos mediante `python scripts/download_models.py`; el script comprueba sus hashes y elimina una descarga que no coincida.

## Consecuencias

- `FakeRecognizer` es rápido y repetible para CI y Compose, pero no ofrece reconocimiento biométrico.
- El adaptador real requiere descargar y almacenar localmente los modelos; no se incluyen en Git ni se descargan en CI.
- El umbral y margen se calibran con imágenes propias y se fijan en configuración; el sistema rechaza la asistencia facial si el umbral no está calibrado.
- El embedding es dato biométrico incluso cuando se elimina la fotografía original.
- Un benchmark externo que reporte 99,56 % para YuNet + AuraFace frente a 99,83 % para buffalo_l es únicamente una referencia, no una garantía.
