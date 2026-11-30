import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from run_07 import Sample, epoch_batches, measures, peripheral_blend, threshold_on_validation


class Run07Test(unittest.TestCase):
    def test_corte_protege_positivos_y_reduce_falsos_positivos_factibles(self):
        actual = np.array([0, 0, 0, 1])
        positive = np.array([0.45, 0.56, 0.88, 0.73], dtype=np.float32)
        scores = np.column_stack((1 - positive, positive))
        samples = [
            Sample(str(i), Path("fixture"), "unused", label, "sanas" if label == 0 else "queresa")
            for i, label in enumerate(actual)
        ]
        cut = threshold_on_validation(actual, scores)
        result = measures(actual, scores, cut, samples)
        self.assertEqual(result["matrix"], [[2, 1], [0, 1]])
        self.assertEqual(result["by_origin"]["sanas"]["false_positives"], 1)

    def test_muestreo_balancea_peso_y_limita_variantes_positivas(self):
        imgs = np.full((33, 160, 160, 3), 127, dtype=np.uint8)
        labels = np.array([0] * 32 + [1])
        indexed = [Sample(str(i), Path("fixture"), "unused", label, "sanas" if label == 0 else "queresa")
                   for i, label in enumerate(labels)]
        for augmented, expected in ((False, 1), (True, 6)):
            positives = 0
            for _, classes, weights in epoch_batches(
                imgs, labels, indexed, 0, augmented, True, np.arange(32)
            ):
                positives += int(np.count_nonzero(classes == 1))
                np.testing.assert_allclose(weights[classes == 0].sum(), weights[classes == 1].sum(), rtol=1e-6)
            self.assertEqual(positives, expected)

    def test_periferia_deja_el_centro_intacto(self):
        image = np.zeros((160, 160, 3), dtype=np.uint8)
        changed = peripheral_blend(image, .5)
        np.testing.assert_array_equal(changed[20:140, 20:140], image[20:140, 20:140])
        self.assertGreater(int(changed[0, 0, 0]), 0)


if __name__ == "__main__":
    unittest.main()
