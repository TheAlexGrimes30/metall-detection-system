"""
Базовый абстрактный класс для всех моделей детекции дефектов.

Определяет единый интерфейс: обучение (train), вывод (predict),
оценка (evaluate) и сохранение/загрузка весов (save/load).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Optional

import numpy as np


class DetectionResult:
    """Результат детекции одной картинки."""

    def __init__(
        self,
        class_ids: list[int],
        confidences: list[float],
        bboxes: list[tuple[float, float, float, float]],
        class_names: Optional[list[str]] = None,
    ):
        self.class_ids = class_ids
        self.confidences = confidences
        self.bboxes = bboxes  # (x_center, y_center, w, h) в [0, 1]
        self.class_names = class_names or []

    def to_list(self) -> list[tuple[int, str, float, float, float, float, float]]:
        """Возвращает список кортежей для постпроцессинга."""
        return [
            (cid, name, conf, x, y, w, h)
            for cid, name, conf, (x, y, w, h) in zip(
                self.class_ids, self.class_names, self.confidences, self.bboxes
            )
        ]


class ModelBase(ABC):
    """Абстрактный интерфейс модели детекции дефектов."""

    @abstractmethod
    def train(
        self,
        data_yaml: str | Path,
        epochs: int = 100,
        imgsz: int = 256,
        batch: int = 16,
        **kwargs,
    ) -> dict:
        """Обучает модель на датасете, описанном в data_yaml.

        Возвращает словарь с метриками обучения.
        """

    @abstractmethod
    def predict(self, image: np.ndarray) -> DetectionResult:
        """Детекция дефектов на одном изображении (H, W) grayscale или (H, W, C)."""

    @abstractmethod
    def evaluate(self, data_yaml: str | Path) -> dict:
        """Оценивает модель на валидационном наборе. Возвращает метрики (mAP, precision, recall, ...)."""

    @abstractmethod
    def save(self, path: str | Path) -> None:
        """Сохраняет веса модели."""

    @abstractmethod
    def load(self, path: str | Path) -> None:
        """Загружает веса модели."""

    @property
    @abstractmethod
    def class_names(self) -> list[str]:
        """Имена классов модели."""

    @property
    @abstractmethod
    def num_classes(self) -> int:
        """Количество классов."""


class BaseModelWrapper(ModelBase):
    """Опциональная база с общей логикой для конкретных реализаций."""

    def __init__(self, class_names: list[str]):
        self._class_names = class_names

    @property
    def class_names(self) -> list[str]:
        return self._class_names

    @property
    def num_classes(self) -> int:
        return len(self._class_names)

    def train(self, data_yaml, epochs=100, imgsz=256, batch=16, **kwargs):
        raise NotImplementedError

    def predict(self, image: np.ndarray) -> DetectionResult:
        raise NotImplementedError

    def evaluate(self, data_yaml):
        raise NotImplementedError

    def save(self, path):
        raise NotImplementedError

    def load(self, path):
        raise NotImplementedError
