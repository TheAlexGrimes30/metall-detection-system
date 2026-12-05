"""
Тесты для ETL конвейера предобработки (data_preprocessing.py).
"""

from __future__ import annotations

from pathlib import Path
import unittest

import cv2
import numpy as np
import yaml

from src.data_preprocessing.data_preprocessing import (
    DATASET_MEAN,
    DATASET_STD,
    TARGET_SIZE,
    denormalize_image,
    load_image,
    normalize_image,
    preprocess_image,
    resize_image,
    run_preprocess_pipeline,
    scale_bboxes,
    save_preprocessed,
)


class TestImagePreprocessing(unittest.TestCase):
    """Тесты функций предобработки одного изображения."""

    def setUp(self):
        self.tmpdir = Path("/tmp/test_preproc_" + str(id(self)))
        self.tmpdir.mkdir(parents=True, exist_ok=True)

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def _write_gray_image(self, path: Path, h: int = 1000, w: int = 2000):
        img = np.random.randint(0, 255, (h, w), dtype=np.uint8)
        cv2.imwrite(str(path), img)

    def test_load_image(self):
        path = self.tmpdir / "test.jpg"
        self._write_gray_image(path)
        image = load_image(path)
        self.assertEqual(image.shape, (1000, 2000))
        self.assertEqual(image.dtype, np.uint8)

    def test_load_image_invalid(self):
        path = self.tmpdir / "bad.jpg"
        path.write_bytes(b"not an image")
        with self.assertRaises(ValueError):
            load_image(path)

    def test_resize_image(self):
        image = np.random.randint(0, 255, (1000, 2000), dtype=np.uint8)
        resized = resize_image(image, TARGET_SIZE)
        self.assertEqual(resized.shape, (256, 256))

    def test_normalize_image(self):
        image = np.full((100, 100), DATASET_MEAN, dtype=np.float32)
        normalized = normalize_image(image)
        self.assertAlmostEqual(normalized.mean(), 0.0, places=5)
        self.assertAlmostEqual(normalized.std(), 0.0, places=5)

    def test_denormalize_image(self):
        normalized = np.zeros((100, 100), dtype=np.float32)
        denorm = denormalize_image(normalized)
        self.assertEqual(denorm.dtype, np.uint8)
        # uint8 обрезает дробную часть: 85.695 -> 85
        self.assertAlmostEqual(denorm.mean(), int(DATASET_MEAN), places=1)

    def test_preprocess_image(self):
        image = np.random.randint(0, 255, (1000, 2000), dtype=np.uint8)
        processed = preprocess_image(image, target_size=TARGET_SIZE)
        self.assertEqual(processed.shape, (256, 256))
        self.assertEqual(processed.dtype, np.float32)

    def test_preprocess_image_no_normalization(self):
        image = np.random.randint(0, 255, (1000, 2000), dtype=np.uint8)
        processed = preprocess_image(image, target_size=TARGET_SIZE, apply_normalization=False)
        self.assertEqual(processed.shape, (256, 256))
        self.assertTrue(processed.min() >= 0 and processed.max() <= 255)

    def test_scale_bboxes(self):
        bboxes = [(0.5, 0.5, 0.1, 0.1)]
        orig_size = (1000, 2000)  # h, w
        target_size = (256, 256)

        scaled = scale_bboxes(bboxes, orig_size, target_size)
        self.assertEqual(len(scaled), 1)
        x, y, w, h = scaled[0]
        # 0.5 * 2000 = 1000, * (256/2000) = 128, / 256 = 0.5
        self.assertAlmostEqual(x, 0.5, places=5)
        self.assertAlmostEqual(y, 0.5, places=5)
        # width scales: 0.1 * 2000 = 200, * (256/2000) = 25.6, / 256 = 0.1
        self.assertAlmostEqual(w, 0.1, places=5)
        self.assertAlmostEqual(h, 0.1, places=5)

    def test_scale_bboxes_clamps(self):
        bboxes = [(0.99, 0.5, 0.5, 0.5)]
        scaled = scale_bboxes(bboxes, (1000, 2000), (256, 256))
        x, y, w, h = scaled[0]
        self.assertTrue(0.0 <= x <= 1.0)
        self.assertTrue(0.0 <= y <= 1.0)
        self.assertTrue(0.0 < w <= 1.0)
        self.assertTrue(0.0 < h <= 1.0)

    def test_save_preprocessed_uint8(self):
        image = np.full((100, 100), DATASET_MEAN, dtype=np.float32)
        output = self.tmpdir / "out.png"
        save_preprocessed(image, output, as_uint8=True)
        self.assertTrue(output.exists())
        loaded = cv2.imread(str(output), cv2.IMREAD_GRAYSCALE)
        self.assertIsNotNone(loaded)
        self.assertEqual(loaded.shape, (100, 100))

    def test_save_preprocessed_npy(self):
        image = np.random.randn(100, 100).astype(np.float32)
        output = self.tmpdir / "out.npy"
        save_preprocessed(image, output, as_uint8=False)
        self.assertTrue(output.exists())
        loaded = np.load(output)
        self.assertEqual(loaded.dtype, np.float32)

    def test_run_preprocess_pipeline(self):
        input_dir = self.tmpdir / "input"
        output_dir = self.tmpdir / "output"
        input_dir.mkdir()
        for i in range(3):
            self._write_gray_image(input_dir / f"img_{i}.jpg")

        config_path = self.tmpdir / "config.yaml"
        config = {"target_size": [256, 256], "apply_normalization": True}
        config_path.write_text(yaml.dump(config))

        run_preprocess_pipeline(str(input_dir), str(output_dir), str(config_path))

        outputs = list(output_dir.glob("*.npy"))
        self.assertEqual(len(outputs), 3)
        for out in outputs:
            arr = np.load(out)
            self.assertEqual(arr.shape, (256, 256))


if __name__ == "__main__":
    unittest.main()
