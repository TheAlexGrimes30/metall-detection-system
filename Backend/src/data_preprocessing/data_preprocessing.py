"""
ETL конвейер предобработки изображений для обучения модели детекции дефектов.

Реализует загрузку, ресайз, нормализацию и сохранение изображений
в формате, готовом для обучения (YOLO). Содержит функция-
обёртки для запуска из Airflow DAG.
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import cv2
import numpy as np
import yaml

# Статистика GC10-DET, полученная в EDA
DATASET_MEAN = 85.695
DATASET_STD = 25.074

TARGET_SIZE = (256, 256)
SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


def load_image(path: Path) -> np.ndarray:
    """Загружает изображение в оттенках серого."""
    image = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    if image is None:
        raise ValueError(f"Не удалось загрузить изображение: {path}")
    return image


def resize_image(image: np.ndarray, size: tuple[int, int] = TARGET_SIZE) -> np.ndarray:
    """Ресайзит изображение до целевого размера."""
    return cv2.resize(image, size)


def normalize_image(image: np.ndarray) -> np.ndarray:
    """Нормализует пиксели по статистике датасета: (x - mean) / std."""
    image = image.astype(np.float32)
    image = (image - DATASET_MEAN) / DATASET_STD
    return image


def denormalize_image(image: np.ndarray) -> np.ndarray:
    """Обратная нормализация для визуализации."""
    image = image * DATASET_STD + DATASET_MEAN
    return np.clip(image, 0, 255).astype(np.uint8)


def preprocess_image(
    image: np.ndarray,
    target_size: tuple[int, int] = TARGET_SIZE,
    apply_normalization: bool = True,
) -> np.ndarray:
    """
    Полный конвейер предобработки одного изображения.

    1. Ресайз до target_size
    2. Опциональная нормализация по среднему/стандартному отклонению датасета

    Возвращает float32 массив формы (H, W).
    """
    image = resize_image(image, target_size)
    if apply_normalization:
        image = normalize_image(image)
    return image


def scale_bboxes(
    bboxes: list[tuple[float, float, float, float]],
    orig_size: tuple[int, int],
    target_size: tuple[int, int] = TARGET_SIZE,
) -> list[tuple[float, float, float, float]]:
    """
    Масштабирует YOLO-боксы (x_center, y_center, w, h в [0, 1])
    при изменении размера изображения.

    orig_size: (height, width) исходного изображения.
    target_size: (height, width) целевого.
    """
    orig_h, orig_w = orig_size
    target_h, target_w = target_size

    scale_x = target_w / orig_w
    scale_y = target_h / orig_h

    scaled = []
    for x_center, y_center, w, h in bboxes:
        # Переводим в абсолютные координаты, масштабируем, возвращаем в нормализованные
        x_abs = x_center * orig_w
        y_abs = y_center * orig_h
        w_abs = w * orig_w
        h_abs = h * orig_h

        x_new = (x_abs * scale_x) / target_w
        y_new = (y_abs * scale_y) / target_h
        w_new = (w_abs * scale_x) / target_w
        h_new = (h_abs * scale_y) / target_h

        x_new = float(np.clip(x_new, 0.0, 1.0))
        y_new = float(np.clip(y_new, 0.0, 1.0))
        w_new = float(np.clip(w_new, 1e-6, 1.0))
        h_new = float(np.clip(h_new, 1e-6, 1.0))

        scaled.append((x_new, y_new, w_new, h_new))

    return scaled


def save_preprocessed(
    image: np.ndarray,
    output_path: Path,
    as_uint8: bool = False,
) -> None:
    """
    Сохраняет предобработанное изображение.

    as_uint8=True — денирмализует и сохраняет как uint8 PNG для визуальной проверки.
    as_uint8=False — сохраняет как .npy (float32) для обучения модели.
    """
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if as_uint8:
        image_to_save = denormalize_image(image)
        cv2.imwrite(str(output_path), image_to_save)
    else:
        np.save(output_path, image.astype(np.float32))


def load_config(config_path: Path) -> dict:
    """Загружает YAML-конфигурацию конвейера."""
    with open(config_path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def run_preprocess_pipeline(
    input_folder: str,
    output_folder: str,
    config_path: Optional[str] = None,
) -> None:
    """
    Запускает полный ETL-конвейер предобработки папки с изображениями.

    Parameters
    ----------
    input_folder : str
        Папка с исходными изображениями.
    output_folder : str
        Куда сохранять предобработанные .npy файлы.
    config_path : str | None
        Путь к YAML-конфигу (опционально).
    """
    config = load_config(Path(config_path)) if config_path else {}
    target_size = tuple(config.get("target_size", TARGET_SIZE))  # type: ignore[arg-type]
    apply_norm = config.get("apply_normalization", True)

    input_path = Path(input_folder)
    output_path = Path(output_folder)
    output_path.mkdir(parents=True, exist_ok=True)

    for image_path in sorted(input_path.iterdir()):
        if not image_path.is_file():
            continue
        if image_path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            continue

        image = load_image(image_path)
        processed = preprocess_image(image, target_size=target_size, apply_normalization=apply_norm)

        output_file = output_path / f"{image_path.stem}.npy"
        save_preprocessed(processed, output_file, as_uint8=False)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="ETL preprocessing pipeline for metal defect dataset")
    parser.add_argument("--input", required=True, help="Input images folder")
    parser.add_argument("--output", required=True, help="Output folder for .npy files")
    parser.add_argument("--config", default=None, help="Path to YAML config (optional)")
    args = parser.parse_args()

    run_preprocess_pipeline(args.input, args.output, args.config)
