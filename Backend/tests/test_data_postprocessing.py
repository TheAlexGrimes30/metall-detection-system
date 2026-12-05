"""
Тесты для постпроцессинга детекций (data_postprocessing.py).
"""

from __future__ import annotations

from pathlib import Path
import unittest

import cv2
import numpy as np

from src.data_postprocessing.data_postprocessing import (
    DEFAULT_CONF_THRESHOLD,
    DEFAULT_IOU_THRESHOLD,
    Detection,
    assess_defect_risk,
    filter_by_confidence,
    non_max_suppression,
    postprocess_detections,
    save_annotated_image,
    scale_to_pixels,
)


class TestPostprocessing(unittest.TestCase):
    """Тесты функций постпроцессинга."""

    def test_filter_by_confidence(self):
        detections = [
            Detection(0, "cls0", 0.9, 0.5, 0.5, 0.1, 0.1),
            Detection(1, "cls1", 0.3, 0.5, 0.5, 0.1, 0.1),
            Detection(2, "cls2", 0.1, 0.5, 0.5, 0.1, 0.1),
        ]
        result = filter_by_confidence(detections, conf_threshold=0.25)
        self.assertEqual(len(result), 2)
        self.assertTrue(all(d.confidence >= 0.25 for d in result))

    def test_non_max_suppression(self):
        # Два пересекающихся бокса одного класса — должен остаться только с высоким confidence
        detections = [
            Detection(0, "cls0", 0.9, 0.5, 0.5, 0.2, 0.2),
            Detection(0, "cls0", 0.8, 0.52, 0.52, 0.2, 0.2),
            Detection(0, "cls0", 0.7, 0.9, 0.9, 0.1, 0.1),
        ]
        result = non_max_suppression(detections, iou_threshold=0.5)
        # Ersten два сильно пересекаются — останется только один (0.9)
        # Третий далеко — должен остаться
        self.assertEqual(len(result), 2)
        self.assertEqual(result[0].confidence, 0.9)
        self.assertEqual(result[1].confidence, 0.7)

    def test_scale_to_pixels(self):
        detections = [
            Detection(0, "cls0", 0.9, 0.5, 0.5, 0.1, 0.1),
        ]
        result = scale_to_pixels(detections, img_width=1000, img_height=1000)
        self.assertEqual(result[0].x_center, 500.0)
        self.assertEqual(result[0].y_center, 500.0)
        self.assertEqual(result[0].width, 100.0)
        self.assertEqual(result[0].height, 100.0)

    def test_assess_defect_risk_low(self):
        # Маленький бокс 50x50 на 1000x1000 -> area_fraction = 0.0025
        det = Detection(6, "silk_spot", 0.5, 50, 50, 50, 50)
        assessment = assess_defect_risk(det, img_width=1000, img_height=1000)
        self.assertFalse(assessment.is_critical)
        self.assertTrue(0.0 <= assessment.risk_score <= 1.0)

    def test_assess_defect_risk_high(self):
        # Бокс в пикселях: 900x900 на изображении 1000x1000 -> area_fraction = 0.81
        det = Detection(0, "crease", 0.95, 500, 500, 900, 900)
        assessment = assess_defect_risk(det, img_width=1000, img_height=1000)
        self.assertTrue(assessment.is_critical)
        self.assertGreater(assessment.risk_score, 0.7)

    def test_postprocess_detections_full(self):
        raw = [
            (0, "crease", 0.95, 0.5, 0.5, 0.1, 0.1),
            (0, "crease", 0.94, 0.51, 0.51, 0.1, 0.1),  # duplicate, NMS удалит
            (6, "silk_spot", 0.1, 0.2, 0.2, 0.1, 0.1),  # low conf, удалится
        ]
        detections, assessments = postprocess_detections(
            raw, img_width=1000, img_height=1000,
            conf_threshold=0.25, iou_threshold=0.5,
        )
        self.assertEqual(len(detections), 1)
        self.assertEqual(len(assessments), 1)
        self.assertEqual(detections[0].class_id, 0)
        self.assertTrue(detections[0].confidence >= 0.25)

    def test_save_annotated_image(self):
        image = np.random.randint(0, 255, (256, 256), dtype=np.uint8)
        detections = [
            Detection(0, "crease", 0.9, 128, 128, 100, 100),
        ]
        assessments = [
            type("A", (), {"is_critical": True, "risk_score": 0.9})(),
        ]
        output_path = Path("/tmp/test_annotated.png")
        annotated = save_annotated_image(image, detections, assessments, output_path)
        self.assertTrue(output_path.exists())
        self.assertEqual(annotated.shape, (256, 256, 3))
        output_path.unlink(missing_ok=True)

    def test_defaults(self):
        self.assertEqual(DEFAULT_CONF_THRESHOLD, 0.25)
        self.assertEqual(DEFAULT_IOU_THRESHOLD, 0.45)


if __name__ == "__main__":
    unittest.main()
