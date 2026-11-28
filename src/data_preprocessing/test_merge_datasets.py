"""
Тесты для скрипта объединения датасетов (merge_datasets.py).

Проверяют:
- корректность объединения GC10-DET и Severstal,
- переназначение class_id (GC10: 0-9, Severstal: 10-13),
- соотношение train/val/test split,
- создание metadata файлов (classes.yaml, dataset.yaml, source_dataset.csv),
- целостность скопированных изображений и аннотаций.
"""

import csv
import shutil
import tempfile
from pathlib import Path
import unittest

import numpy as np
import cv2
import yaml

from src.data_preprocessing.merge_datasets import merge_datasets


class TestMergeDatasets(unittest.TestCase):
    """Тесты для merge_datasets.merge_datasets()."""

    def setUp(self):
        """Создаёт временные miniature-датасеты GC10-DET и Severstal."""
        self.tmpdir = Path(tempfile.mkdtemp())

        # --- GC10-DET miniature ---
        self.gc10_img = self.tmpdir / "gc10_images"
        self.gc10_lbl = self.tmpdir / "gc10_labels"
        self.gc10_img.mkdir()
        self.gc10_lbl.mkdir()

        # 3 GC10 изображения с разными классами
        self._write_gray_image(self.gc10_img / "img_01_000001.jpg", 100, 200)
        self._write_gray_image(self.gc10_img / "img_01_000002.jpg", 100, 200)
        self._write_gray_image(self.gc10_img / "img_01_000003.jpg", 100, 200)

        (self.gc10_lbl / "img_01_000001.txt").write_text(
            "0 0.5 0.5 0.1 0.1\n1 0.3 0.3 0.2 0.2\n"
        )
        (self.gc10_lbl / "img_01_000002.txt").write_text("2 0.7 0.7 0.15 0.15\n")
        (self.gc10_lbl / "img_01_000003.txt").write_text("")  # пустая аннотация

        # --- Severstal miniature ---
        self.severstal_img = self.tmpdir / "severstal_images"
        self.severstal_lbl = self.tmpdir / "severstal_labels_yolo"
        self.severstal_img.mkdir()
        self.severstal_lbl.mkdir()

        # 3 Severstal изображения (хранятся как RGB)
        self._write_rgb_image(self.severstal_img / "aaa_001.jpg", 256, 1600)
        self._write_rgb_image(self.severstal_img / "aaa_002.jpg", 256, 1600)
        self._write_rgb_image(self.severstal_img / "aaa_003.jpg", 256, 1600)

        # Severstal class_id: 0=defect_1, 1=defect_2, 2=defect_3, 3=defect_4
        # При объединении мапятся в 10, 11, 12, 13
        (self.severstal_lbl / "aaa_001.txt").write_text("0 0.4 0.4 0.1 0.1\n")
        (self.severstal_lbl / "aaa_002.txt").write_text("2 0.6 0.6 0.05 0.05\n")
        (self.severstal_lbl / "aaa_003.txt").write_text("3 0.2 0.8 0.3 0.1\n")

        self.output_root = self.tmpdir / "merged"

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    @staticmethod
    def _write_gray_image(path: Path, h: int, w: int):
        img = np.random.randint(0, 255, (h, w), dtype=np.uint8)
        cv2.imwrite(str(path), img)

    @staticmethod
    def _write_rgb_image(path: Path, h: int, w: int):
        img = np.random.randint(0, 255, (h, w, 3), dtype=np.uint8)
        cv2.imwrite(str(path), img)

    def test_merge_creates_expected_directory_structure(self):
        merge_datasets(
            gc10_images_dir=str(self.gc10_img),
            gc10_labels_dir=str(self.gc10_lbl),
            severstal_images_dir=str(self.severstal_img),
            severstal_labels_dir=str(self.severstal_lbl),
            output_root=str(self.output_root),
            train_ratio=0.7,
            val_ratio=0.15,
            test_ratio=0.15,
            random_state=42,
        )

        self.assertTrue((self.output_root / "images" / "train").is_dir())
        self.assertTrue((self.output_root / "images" / "val").is_dir())
        self.assertTrue((self.output_root / "images" / "test").is_dir())
        self.assertTrue((self.output_root / "labels" / "train").is_dir())
        self.assertTrue((self.output_root / "labels" / "val").is_dir())
        self.assertTrue((self.output_root / "labels" / "test").is_dir())
        self.assertTrue((self.output_root / "metadata").is_dir())

    def test_merge_all_images_and_labels_copied(self):
        merge_datasets(
            gc10_images_dir=str(self.gc10_img),
            gc10_labels_dir=str(self.gc10_lbl),
            severstal_images_dir=str(self.severstal_img),
            severstal_labels_dir=str(self.severstal_lbl),
            output_root=str(self.output_root),
            train_ratio=0.7,
            val_ratio=0.15,
            test_ratio=0.15,
            random_state=42,
        )

        all_imgs = list((self.output_root / "images").rglob("*.png"))
        all_lbls = list((self.output_root / "labels").rglob("*.txt"))

        self.assertEqual(len(all_imgs), 6, "Должно быть 6 изображений (3 GC10 + 3 Severstal)")
        self.assertEqual(len(all_lbls), 6, "Должно быть 6 файлов аннотаций")

    def test_gc10_class_ids_remain_0_to_9(self):
        merge_datasets(
            gc10_images_dir=str(self.gc10_img),
            gc10_labels_dir=str(self.gc10_lbl),
            severstal_images_dir=str(self.severstal_img),
            severstal_labels_dir=str(self.severstal_lbl),
            output_root=str(self.output_root),
            train_ratio=0.7,
            val_ratio=0.15,
            test_ratio=0.15,
            random_state=42,
        )

        # Читаем все скопированные аннотации и проверяем class_id GC10
        for lbl_file in (self.output_root / "labels").rglob("*.txt"):
            if not lbl_file.stem.startswith("gc10_"):
                continue
            content = lbl_file.read_text().strip()
            if not content:
                continue
            for line in content.splitlines():
                class_id = int(line.split()[0])
                self.assertIn(class_id, range(0, 10),
                              f"GC10 class_id {class_id} вне диапазона 0-9 в {lbl_file.name}")

    def test_severstal_class_ids_remapped_to_10_to_13(self):
        merge_datasets(
            gc10_images_dir=str(self.gc10_img),
            gc10_labels_dir=str(self.gc10_lbl),
            severstal_images_dir=str(self.severstal_img),
            severstal_labels_dir=str(self.severstal_lbl),
            output_root=str(self.output_root),
            train_ratio=0.7,
            val_ratio=0.15,
            test_ratio=0.15,
            random_state=42,
        )

        for lbl_file in (self.output_root / "labels").rglob("*.txt"):
            if not lbl_file.stem.startswith("severstal_"):
                continue
            content = lbl_file.read_text().strip()
            if not content:
                continue
            for line in content.splitlines():
                class_id = int(line.split()[0])
                self.assertIn(class_id, range(10, 14),
                              f"Severstal class_id {class_id} вне диапазона 10-13 в {lbl_file.name}")

    def test_split_ratio_approximate(self):
        merge_datasets(
            gc10_images_dir=str(self.gc10_img),
            gc10_labels_dir=str(self.gc10_lbl),
            severstal_images_dir=str(self.severstal_img),
            severstal_labels_dir=str(self.severstal_lbl),
            output_root=str(self.output_root),
            train_ratio=0.7,
            val_ratio=0.15,
            test_ratio=0.15,
            random_state=42,
        )

        train_count = len(list((self.output_root / "images" / "train").glob("*.png")))
        val_count = len(list((self.output_root / "images" / "val").glob("*.png")))
        test_count = len(list((self.output_root / "images" / "test").glob("*.png")))

        total = train_count + val_count + test_count
        self.assertEqual(total, 6)

        # Проверяем приблизительное соотношение (допуск ±1 изображение)
        self.assertAlmostEqual(train_count / total, 0.7, delta=0.34)
        self.assertAlmostEqual(val_count / total, 0.15, delta=0.34)
        self.assertAlmostEqual(test_count / total, 0.15, delta=0.34)

    def test_metadata_csv_created(self):
        merge_datasets(
            gc10_images_dir=str(self.gc10_img),
            gc10_labels_dir=str(self.gc10_lbl),
            severstal_images_dir=str(self.severstal_img),
            severstal_labels_dir=str(self.severstal_lbl),
            output_root=str(self.output_root),
            train_ratio=0.7,
            val_ratio=0.15,
            test_ratio=0.15,
            random_state=42,
        )

        metadata_path = self.output_root / "metadata" / "source_dataset.csv"
        self.assertTrue(metadata_path.is_file(), "source_dataset.csv должен существовать")

        with open(metadata_path, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            rows = list(reader)

        self.assertEqual(len(rows), 6)
        self.assertIn("source", rows[0])
        self.assertIn("split", rows[0])
        self.assertIn("class_ids", rows[0])
        self.assertIn("num_objects", rows[0])

        sources = {row["source"] for row in rows}
        self.assertEqual(sources, {"gc10", "severstal"})

    def test_classes_yaml_created(self):
        merge_datasets(
            gc10_images_dir=str(self.gc10_img),
            gc10_labels_dir=str(self.gc10_lbl),
            severstal_images_dir=str(self.severstal_img),
            severstal_labels_dir=str(self.severstal_lbl),
            output_root=str(self.output_root),
            train_ratio=0.7,
            val_ratio=0.15,
            test_ratio=0.15,
            random_state=42,
        )

        classes_path = self.output_root / "metadata" / "classes.yaml"
        self.assertTrue(classes_path.is_file())

        with open(classes_path, encoding="utf-8") as f:
            data = yaml.safe_load(f)

        self.assertEqual(data["nc"], 14)
        self.assertEqual(len(data["names"]), 14)

    def test_dataset_yaml_created(self):
        merge_datasets(
            gc10_images_dir=str(self.gc10_img),
            gc10_labels_dir=str(self.gc10_lbl),
            severstal_images_dir=str(self.severstal_img),
            severstal_labels_dir=str(self.severstal_lbl),
            output_root=str(self.output_root),
            train_ratio=0.7,
            val_ratio=0.15,
            test_ratio=0.15,
            random_state=42,
        )

        ds_path = self.output_root / "dataset.yaml"
        self.assertTrue(ds_path.is_file())

        with open(ds_path, encoding="utf-8") as f:
            data = yaml.safe_load(f)

        self.assertEqual(data["nc"], 14)
        self.assertIn("train", data)
        self.assertIn("val", data)
        self.assertIn("test", data)


if __name__ == "__main__":
    unittest.main()
