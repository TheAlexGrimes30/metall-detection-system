"""
Тесты для скрипта проверки целостности датасета (check_dataset_integrity.py).

Проверяют:
- валидный датасет проходит проверку,
- повреждённые изображения обнаруживаются,
- отсутствующие аннотации обнаруживаются,
- некорректный формат YOLO обнаруживается,
- координаты вне [0, 1] обнаруживаются,
- некорректный class_id обнаруживается,
- бокс, выходящий за границы изображения, обнаруживается,
- дубликаты имён файлов обнаруживаются.
"""

import tempfile
from pathlib import Path
import unittest

import numpy as np
import cv2

from src.data_preprocessing.check_dataset_integrity import check_dataset

# Ожидаемые размеры для gc10 (как в реальном датасете)
GC10_HEIGHT = 1000
GC10_WIDTH = 2048


class TestCheckDatasetIntegrity(unittest.TestCase):
    """Тесты для check_dataset.check_dataset()."""

    def setUp(self):
        self.tmpdir = Path(tempfile.mkdtemp())
        self.images_dir = self.tmpdir / "images"
        self.labels_dir = self.tmpdir / "labels"
        self.images_dir.mkdir()
        self.labels_dir.mkdir()

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def _write_image(self, path: Path, h: int = GC10_HEIGHT, w: int = GC10_WIDTH, corrupt: bool = False):
        if corrupt:
            path.write_bytes(b"not an image")
        else:
            img = np.random.randint(0, 255, (h, w), dtype=np.uint8)
            cv2.imwrite(str(path), img)

    def _write_label(self, path: Path, content: str):
        path.write_text(content, encoding="utf-8")

    def test_valid_dataset_passes(self):
        """Корректный датасет без ошибок."""
        self._write_image(self.images_dir / "img_001.jpg")
        self._write_image(self.images_dir / "img_002.jpg")
        self._write_label(self.labels_dir / "img_001.txt", "0 0.5 0.5 0.1 0.1\n")
        self._write_label(self.labels_dir / "img_002.txt", "")  # пустая аннотация — ок

        result = check_dataset(
            root=str(self.tmpdir),
            labels_folder=str(self.labels_dir),
            dataset_type="gc10",
            num_classes=10,
        )

        self.assertEqual(len(result.errors), 0, f"Ошибки: {result.errors}")
        self.assertEqual(len(result.warnings), 0, f"Предупреждения: {result.warnings}")

    def test_corrupted_image_detected(self):
        """Повреждённый файл изображения вызывается ошибкой."""
        self._write_image(self.images_dir / "good.jpg", corrupt=False)
        self._write_image(self.images_dir / "bad.jpg", corrupt=True)

        result = check_dataset(
            root=str(self.tmpdir),
            labels_folder=str(self.labels_dir),
            dataset_type="gc10",
            num_classes=10,
        )

        self.assertTrue(any("bad.jpg" in e for e in result.errors),
                        f"Повреждённое изображение не обнаружено: {result.errors}")

    def test_missing_annotation_detected(self):
        """Изображение без файла аннотации — предупреждение."""
        self._write_image(self.images_dir / "img_001.jpg")
        # не создаём labels/img_001.txt

        result = check_dataset(
            root=str(self.tmpdir),
            labels_folder=str(self.labels_dir),
            dataset_type="gc10",
            num_classes=10,
        )

        self.assertTrue(any("нет файла аннотации" in w for w in result.warnings),
                        f"Отсутствующая аннотация не обнаружена: {result.warnings}")

    def test_invalid_yolo_format_detected(self):
        """Неверное количество значений в строке аннотации."""
        self._write_image(self.images_dir / "img_001.jpg")
        self._write_label(self.labels_dir / "img_001.txt", "0 0.5 0.5\n")  # только 3 значения

        result = check_dataset(
            root=str(self.tmpdir),
            labels_folder=str(self.labels_dir),
            dataset_type="gc10",
            num_classes=10,
        )

        self.assertTrue(any("ожидалось 5 значений" in e for e in result.errors),
                        f"Неверный формат YOLO не обнаружен: {result.errors}")

    def test_out_of_range_coordinates_detected(self):
        """Координаты вне [0, 1] вызывают ошибку."""
        self._write_image(self.images_dir / "img_001.jpg")
        self._write_label(self.labels_dir / "img_001.txt", "0 1.5 0.5 0.1 0.1\n")  # x > 1

        result = check_dataset(
            root=str(self.tmpdir),
            labels_folder=str(self.labels_dir),
            dataset_type="gc10",
            num_classes=10,
        )

        self.assertTrue(any("x_center" in e and "вне" in e for e in result.errors),
                        f"Координата вне диапазона не обнаружена: {result.errors}")

    def test_invalid_class_id_detected(self):
        """class_id вне диапазона [0, num_classes-1] вызывает ошибку."""
        self._write_image(self.images_dir / "img_001.jpg")
        self._write_label(self.labels_dir / "img_001.txt", "15 0.5 0.5 0.1 0.1\n")  # class_id=15, num_classes=10

        result = check_dataset(
            root=str(self.tmpdir),
            labels_folder=str(self.labels_dir),
            dataset_type="gc10",
            num_classes=10,
        )

        self.assertTrue(any("class_id=15" in e for e in result.errors),
                        f"Неверный class_id не обнаружен: {result.errors}")

    def test_box_outside_image_bounds_detected(self):
        """Бокс, выходящий за границы изображения, вызывает ошибку."""
        self._write_image(self.images_dir / "img_001.jpg")
        # x_center=0.99, width=0.5 -> правый край = 0.99+0.25=1.24 > 1
        self._write_label(self.labels_dir / "img_001.txt", "0 0.99 0.5 0.5 0.5\n")

        result = check_dataset(
            root=str(self.tmpdir),
            labels_folder=str(self.labels_dir),
            dataset_type="gc10",
            num_classes=10,
        )

        self.assertTrue(any("границ" in e for e in result.errors),
                        f"Бокс за границами не обнаружен: {result.errors}")

    def test_zero_width_box_detected(self):
        """Бокс с нулевой шириной вызывает ошибку."""
        self._write_image(self.images_dir / "img_001.jpg")
        self._write_label(self.labels_dir / "img_001.txt", "0 0.5 0.5 0 0.1\n")

        result = check_dataset(
            root=str(self.tmpdir),
            labels_folder=str(self.labels_dir),
            dataset_type="gc10",
            num_classes=10,
        )

        self.assertTrue(any("width" in e for e in result.errors),
                        f"Нулевая ширина бокса не обнаружена: {result.errors}")

    def test_duplicate_filenames_detected(self):
        """Дубликаты имён файлов в разных подпапках вызывают ошибку."""
        split_dir = self.images_dir / "train"
        split_dir.mkdir()
        self._write_image(split_dir / "img_001.jpg")
        self._write_image(self.images_dir / "img_001.jpg")  # то же имя, другая папка

        result = check_dataset(
            root=str(self.tmpdir),
            labels_folder=str(self.labels_dir),
            dataset_type="gc10",
            num_classes=10,
        )

        self.assertTrue(any("Дубликаты" in e for e in result.errors),
                        f"Дубликаты имён не обнаружены: {result.errors}")

    def test_orphan_labels_warned(self):
        """Аннотация без изображения — предупреждение."""
        self._write_image(self.images_dir / "img_001.jpg")
        self._write_label(self.labels_dir / "orphan.txt", "0 0.5 0.5 0.1 0.1\n")

        result = check_dataset(
            root=str(self.tmpdir),
            labels_folder=str(self.labels_dir),
            dataset_type="gc10",
            num_classes=10,
        )

        self.assertTrue(any("Аннотаций без изображений" in w for w in result.warnings),
                        f"Сирота-аннотация не обнаружена: {result.warnings}")

    def test_non_numeric_values_detected(self):
        """Нечисловые значения в аннотации вызывают ошибку."""
        self._write_image(self.images_dir / "img_001.jpg")
        self._write_label(self.labels_dir / "img_001.txt", "0 0.5 0.5 abc 0.1\n")

        result = check_dataset(
            root=str(self.tmpdir),
            labels_folder=str(self.labels_dir),
            dataset_type="gc10",
            num_classes=10,
        )

        self.assertTrue(any("нечисловые" in e for e in result.errors),
                        f"Нечисловые значения не обнаружены: {result.errors}")

    def test_empty_label_file_is_ok(self):
        """Пустой файл аннотации — это отрицательный пример, не ошибка."""
        self._write_image(self.images_dir / "img_001.jpg")
        self._write_label(self.labels_dir / "img_001.txt", "")

        result = check_dataset(
            root=str(self.tmpdir),
            labels_folder=str(self.labels_dir),
            dataset_type="gc10",
            num_classes=10,
        )

        self.assertEqual(len(result.errors), 0, f"Ошибки на пустой аннотации: {result.errors}")
        self.assertEqual(len(result.warnings), 0, f"Предупреждения на пустой аннотации: {result.warnings}")


if __name__ == "__main__":
    unittest.main()
