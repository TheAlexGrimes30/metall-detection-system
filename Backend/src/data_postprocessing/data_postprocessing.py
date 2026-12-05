"""
Постпроцессинг выданных моделью детекций.

Фильтрация по порогу уверенности, NMS (non-maximum suppression),
масштабирование боксов из нормализованных координат в пиксели,
оценка критической дефекта.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import cv2
import numpy as np


@dataclass
class Detection:
    """Одна детекция после постпроцессинга."""
    class_id: int
    class_name: str
    confidence: float
    x_center: float  # в пикселях
    y_center: float
    width: float
    height: float


@dataclass
class DefectAssessment:
    """Оценка критичности дефекта."""
    is_critical: bool
    risk_score: float  # 0.0 .. 1.0
    reason: str


# Пороговые значения для фильтрации
DEFAULT_CONF_THRESHOLD = 0.25
DEFAULT_IOU_THRESHOLD = 0.45

# Веса для расчёта риска (можно вынести в конфиг)
RISK_WEIGHTS = {
    "area_fraction": 0.4,   # доля изображения, занимаемая дефектом
    "confidence": 0.3,      # уверенность модели
    "class_criticality": 0.3,  # критичность класса дефекта
}

# Критичность классов (0.0 = низкая, 1.0 = критическая)
CLASS_CRITICALITY = {
    0: 0.9,   # crease — трещина, может привести к разрыву
    1: 0.7,   # crescent_gap
    2: 0.6,   # inclusion — включение
    3: 0.5,   # oil_spot — пятно
    4: 0.8,   # punching_hole — отверстие, понижает прочность
    5: 0.4,   # rolled_pit
    6: 0.3,   # silk_spot — текстура
    7: 0.7,   # waist_folding — складка
    8: 0.3,   # water_spot
    9: 0.6,   # welding_line — сварочная линия
    10: 0.5,  # severstal_pitted_surface
    11: 0.7,  # severstal_crazing — трещины
    12: 0.4,  # severstal_scratches — царапины
    13: 0.4,  # severstal_patches — заплаты
}


def non_max_suppression(
    detections: list[Detection],
    iou_threshold: float = DEFAULT_IOU_THRESHOLD,
) -> list[Detection]:
    """
    NMS: удаляет перекрывающиеся боксы одного класса.

    Uses OpenCV's dnn.NMSBoxes under the hood.
    """
    if not detections:
        return []

    boxes = []
    scores = []
    class_ids = []

    for det in detections:
        x1 = det.x_center - det.width / 2
        y1 = det.y_center - det.height / 2
        x2 = det.x_center + det.width / 2
        y2 = det.y_center + det.height / 2
        boxes.append([x1, y1, x2, y2])
        scores.append(det.confidence)
        class_ids.append(det.class_id)

    boxes_arr = np.array(boxes, dtype=np.float32)
    scores_arr = np.array(scores, dtype=np.float32)
    class_ids_arr = np.array(class_ids, dtype=np.int32)

    # OpenCV NMS работает с корректными координатами [x1, y1, x2, y2]
    indices = cv2.dnn.NMSBoxes(
        boxes_arr.tolist(),
        scores_arr.tolist(),
        score_threshold=0.0,
        nms_threshold=iou_threshold,
    )

    if len(indices) == 0:
        return []

    indices = indices.flatten() if hasattr(indices, "flatten") else indices
    return [detections[int(i)] for i in indices]


def filter_by_confidence(
    detections: list[Detection],
    conf_threshold: float = DEFAULT_CONF_THRESHOLD,
) -> list[Detection]:
    """Оставляет только детекции с confidence >= порога."""
    return [d for d in detections if d.confidence >= conf_threshold]


def scale_to_pixels(
    detections: list[Detection],
    img_width: int,
    img_height: int,
) -> list[Detection]:
    """Переводит нормализованные координаты бокса в пиксели."""
    scaled = []
    for det in detections:
        scaled.append(Detection(
            class_id=det.class_id,
            class_name=det.class_name,
            confidence=det.confidence,
            x_center=det.x_center * img_width,
            y_center=det.y_center * img_height,
            width=det.width * img_width,
            height=det.height * img_height,
        ))
    return scaled


def assess_defect_risk(
    detection: Detection,
    img_width: int,
    img_height: int,
) -> DefectAssessment:
    """
    Оценивает риск дефекта на основе площади, уверенности и класса.

    Risk = w_area * area_fraction + w_conf * confidence + w_class * class_criticality
    """
    area_fraction = (detection.width * detection.height) / (img_width * img_height)
    confidence = detection.confidence
    class_criticality = CLASS_CRITICALITY.get(detection.class_id, 0.5)

    risk_score = (
        RISK_WEIGHTS["area_fraction"] * area_fraction
        + RISK_WEIGHTS["confidence"] * confidence
        + RISK_WEIGHTS["class_criticality"] * class_criticality
    )
    risk_score = float(np.clip(risk_score, 0.0, 1.0))

    is_critical = risk_score >= 0.7

    if risk_score >= 0.7:
        reason = "Высокий риск: большая площадь и/или критический класс дефекта"
    elif risk_score >= 0.4:
        reason = "Средний риск: требует внимания оператора"
    else:
        reason = "Низкий риск: поверхностный дефект"

    return DefectAssessment(
        is_critical=is_critical,
        risk_score=risk_score,
        reason=reason,
    )


def postprocess_detections(
    raw_detections: list[tuple[int, str, float, float, float, float, float]],
    img_width: int,
    img_height: int,
    conf_threshold: float = DEFAULT_CONF_THRESHOLD,
    iou_threshold: float = DEFAULT_IOU_THRESHOLD,
    assess_risk: bool = True,
) -> tuple[list[Detection], list[DefectAssessment]]:
    """
    Полный конвейер постпроцессинга.

    raw_detections: список (class_id, class_name, confidence, x_center, y_center, w, h)
    в нормализованных координатах [0, 1].

    Возвращает (фильтрованные детекции, оценки риска).
    """
    detections = [
        Detection(class_id=cid, class_name=name, confidence=conf,
                  x_center=x, y_center=y, width=w, height=h)
        for cid, name, conf, x, y, w, h in raw_detections
    ]

    detections = filter_by_confidence(detections, conf_threshold)
    detections = non_max_suppression(detections, iou_threshold)
    detections = scale_to_pixels(detections, img_width, img_height)

    assessments = []
    if assess_risk:
        for det in detections:
            assessments.append(assess_defect_risk(det, img_width, img_height))

    return detections, assessments


def save_annotated_image(
    image: np.ndarray,
    detections: list[Detection],
    assessments: Optional[list[DefectAssessment]] = None,
    output_path: Optional[Path] = None,
) -> np.ndarray:
    """
    Рисует боксы и оценки риска на изображении.

    Возвращает аннотированное изображение (BGR, uint8).
    """
    if image.ndim == 2:
        image = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)

    annotated = image.copy()

    for i, det in enumerate(detections):
        x1 = int(det.x_center - det.width / 2)
        y1 = int(det.y_center - det.height / 2)
        x2 = int(det.x_center + det.width / 2)
        y2 = int(det.y_center + det.height / 2)

        color = (0, 0, 255) if assessments and assessments[i].is_critical else (0, 255, 0)
        cv2.rectangle(annotated, (x1, y1), (x2, y2), color, 2)

        label = f"{det.class_name} {det.confidence:.2f}"
        if assessments:
            label += f" risk={assessments[i].risk_score:.2f}"

        cv2.putText(
            annotated, label, (x1, max(y1 - 5, 0)),
            cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1,
        )

    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(output_path), annotated)

    return annotated


def load_class_names(config_path: Path) -> list[str]:
    """Загружает имена классов из classes.yaml."""
    import yaml
    with open(config_path, encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return data.get("names", [])
