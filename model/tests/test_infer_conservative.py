"""Exercise the experimental policies without running or changing CNN weights."""

import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from infer_conservative import quality, read_photo, roi_crop, summarize


class ExperimentalPolicyTest(unittest.TestCase):
    def read(self, scores, image=None, bounds=None):
        with TemporaryDirectory() as temporary:
            path = Path(temporary) / "photo.png"
            if image is None:
                image = Image.fromarray(np.tile(np.arange(160, dtype=np.uint8), (160, 1)))
            image.save(path)
            readings = iter(scores)
            return read_photo(path, lambda _: np.array(next(readings)), bounds)

    def test_view_disagreement_abstains_even_when_original_is_saturated(self):
        result = self.read([(0.001, 0.999), (0.999, 0.001), (0.001, 0.999), (0.001, 0.999)])
        self.assertEqual(result["decisions"]["original"], 1)
        self.assertEqual(result["decisions"]["corte_softmax"], 1)
        self.assertEqual(result["decisions"]["conservadora"], 2)

    def test_unanimous_views_preserve_both_classes(self):
        for scores, expected in (((0.2, 0.8), 1), ((0.7, 0.3), 0)):
            with self.subTest(expected=expected):
                reading = self.read([scores] * 4)
                self.assertEqual(reading["decisions"]["conservadora"], expected)
                self.assertEqual(reading["decisions"]["corte_softmax"], 2)

    def test_tie_and_blank_frames_are_inconclusive(self):
        self.assertEqual(self.read([(0.5, 0.5)] * 4)["decisions"]["conservadora"], 2)
        blank = Image.new("RGB", (160, 160))
        reading = self.read([(0.99, 0.01)] * 4, blank)
        self.assertEqual(reading["decisions"]["consistencia"], 0)
        self.assertEqual(reading["decisions"]["conservadora"], 2)
        self.assertIn("cuadro_casi_negro_o_blanco", reading["quality"]["reasons"])

    def test_small_photo_and_manual_crop(self):
        self.assertIn("resolucion_baja", quality(np.zeros((160, 160, 3)), (140, 240))["reasons"])
        image = Image.new("RGB", (800, 400))
        self.assertEqual(roi_crop(image, (1, 2, 5, 6)).size, (400, 200))
        with self.assertRaises(ValueError):
            roi_crop(image, (5, 2, 1, 6))
        reading = self.read([(0.8, 0.2)] * 4 + [(0.1, 0.9)], bounds=(1, 2, 5, 6))
        self.assertEqual(reading["decisions"]["roi_manual"], 1)
        self.assertEqual(reading["decisions"]["original"], 0)

    def test_abstaining_on_the_only_positive_does_not_hide_lost_coverage(self):
        def example(label, baseline, experimental):
            return {"clase": label}, {"decisions": {"original": baseline, "test": experimental}}
        records = [example("sanas", 0, 0), example("sanas", 1, 2), example("con_queresa", 1, 2)]
        result = summarize(records, "test")
        self.assertEqual(result["matrix_rows_actual_columns_clear_positive_inconclusive"],
                         [[1, 0, 1], [0, 0, 1]])
        self.assertEqual(result["false_negatives"], 0)
        self.assertEqual(result["by_class"]["con_queresa"]["coverage"], 0.0)
        self.assertIsNone(result["by_class"]["con_queresa"]["precision"])
        self.assertEqual(result["by_class"]["con_queresa"]["recall_overall"], 0.0)
        self.assertIsNone(result["macro_f1_issued"])
        self.assertAlmostEqual(result["macro_f1_overall"], 1 / 3)
