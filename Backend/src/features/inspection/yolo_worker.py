from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from sys import platform
from time import perf_counter

MODEL_NAME = 'GC10 YOLO (best_yolo.pt)'
DEFAULT_WEIGHTS = Path(__file__).resolve().parents[4] / 'weights' / 'best_yolo.pt'


@dataclass(frozen=True)
class Detection:
    label: str
    confidence: float
    box: tuple[int, int, int, int]


@dataclass(frozen=True)
class YoloResult:
    detections: list[Detection]
    jpeg: bytes
    width: int
    height: int
    duration_seconds: float


def load_model(weights: Path) -> None:
    import torch
    from ultralytics import YOLO

    global _model, _device
    _device = 'mps' if platform == 'darwin' else 'cpu'
    if _device == 'mps' and not torch.backends.mps.is_available():
        raise RuntimeError('YOLO requires a working PyTorch MPS backend on macOS')
    _model = YOLO(str(weights))


def predict(preprocessed: bytes) -> YoloResult:
    import cv2
    import numpy as np

    from ...data_preprocessing.Images_preprocessing import DATASET_MEAN, DATASET_STD

    normalized = np.load(BytesIO(preprocessed), allow_pickle=False)
    if normalized.ndim != 2 or normalized.dtype != np.float32 or not np.isfinite(normalized).all():
        raise ValueError('Expected a normalized grayscale image')

    # The checkpoint was trained via Ultralytics' image loader, which scales bytes to [0, 1].
    grayscale = np.clip(np.rint(normalized * DATASET_STD + DATASET_MEAN), 0, 255)
    image = cv2.cvtColor(grayscale.astype(np.uint8), cv2.COLOR_GRAY2BGR)
    started = perf_counter()
    result = _model.predict(image, device=_device, verbose=False)[0]
    if _model.predictor.device.type != _device:
        raise RuntimeError(f'YOLO expected {_device}, got {_model.predictor.device}')
    duration = perf_counter() - started

    detections = []
    height, width = grayscale.shape
    for box in result.boxes:
        x1, y1, x2, y2 = box.xyxy[0].tolist()
        left, top = max(0, int(np.floor(x1))), max(0, int(np.floor(y1)))
        right, bottom = min(width, int(np.ceil(x2))), min(height, int(np.ceil(y2)))
        if right > left and bottom > top:
            detections.append(Detection(
                result.names[int(box.cls.item())],
                float(box.conf.item()),
                (left, top, right - left, bottom - top),
            ))

    encoded, jpeg = cv2.imencode('.jpg', result.plot())
    if not encoded:
        raise ValueError('Could not encode the annotated image')
    return YoloResult(detections, jpeg.tobytes(), width, height, duration)
