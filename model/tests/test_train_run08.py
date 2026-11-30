import csv
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from train_run08 import (
    LABELS, RUN08_MINIMA, digest, eligible_threshold, grouped_intervals, measure, preflight, seal, sha,
)


class Run08Test(unittest.TestCase):
    def test_preflight_blocks_empty_development_and_receipt_not_tied_to_manifest(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "development.csv").write_text("sha256\n", encoding="utf-8")
            receipt = root / "receipt.json"
            receipt.write_text(json.dumps({"schema": 1, "development_sha256": "0" * 64}), encoding="utf-8")
            rows, counts, blockers = preflight(root, receipt)
            self.assertFalse(rows)
            self.assertEqual(counts["validation"][LABELS[1]]["originals"], 0)
            self.assertEqual(len(blockers), 5)
            self.assertIn("el acta no corresponde", blockers[-1])

    def test_rejects_one_class_and_minimizes_fp_while_preserving_recall(self):
        labels = np.array([0] * 5 + [1] * 8)
        self.assertIsNone(eligible_threshold(labels, np.array([0.7] * len(labels))))
        scores = np.array([0.1, 0.2, 0.3, 0.4, 0.7] + [0.25] + [0.8] * 7)
        selected = eligible_threshold(labels, scores)
        self.assertEqual(selected["matrix"], [[5, 0], [1, 7]])
        self.assertEqual(measure(labels, scores, selected["threshold"])["macro_f1"], selected["macro_f1"])

    def test_grouped_intervals_keep_whole_units(self):
        rows = [{"parcela": f"p{i}", "grupo": f"g{i // 2}"} for i in range(24) for _ in range(2)]
        labels = np.tile([0, 1], 24)
        scores = np.tile([0.1, 0.9], 24)
        result = grouped_intervals(rows, labels, scores, 0.5)
        self.assertEqual(result["valid_replicates"], 2000)
        self.assertEqual((result["units"], result["groups"]), (24, 12))
        self.assertEqual(result["recall_scale_95"], [1, 1])
        self.assertEqual(result["macro_f1_95"], [1, 1])

    def test_custody_seal_allows_preflight_without_transferring_test(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            plan_path, receipt = root / "protocol.json", root / "receipt.json"
            plan = {"protocol_ref": "synthetic", "eligible_after": "2026-11-01T00:00:00Z",
                    "min_originals": dict.fromkeys(LABELS, 80), "min_independent_groups": dict.fromkeys(LABELS, 12),
                    "units_by_split": {split: [f"{split}-{i}" for i in range(units)]
                                       for split, (_, units) in RUN08_MINIMA.items()}}
            plan_path.write_text(json.dumps(plan), encoding="utf-8")
            rows = []
            for split, (count, _) in RUN08_MINIMA.items():
                units = plan["units_by_split"][split]
                folder = "reserved_req02" if split == "test" else "development"
                (root / folder / "originals").mkdir(parents=True, exist_ok=True)
                for label in LABELS:
                    for i in range(count):
                        unit = units[i % len(units)]
                        identity = f"{unit}-{label}-{i}"
                        data = identity.encode()
                        hash_value = sha(data)
                        relative = f"{folder}/originals/{hash_value}.png"
                        # The test targets transfer and sealing; no decoder or optimizer runs.
                        (root / relative).write_bytes(data)
                        rows.append(dict(sha256=hash_value, archivo=relative, particion=split, etiqueta=label,
                                         revisor="fixture", evidencia="fixture", estado="verificada", motivos="",
                                         tipo="original", cohorte="req02" if split == "test" else "development",
                                         grupo=unit, parcela=unit, origen=identity, sesion=unit, procedencia=unit))
            for path, is_test in ((root / "development.csv", False), (root / "req02_frozen.csv", True)):
                with path.open("w", encoding="utf-8", newline="") as stream:
                    writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
                    writer.writeheader()
                    writer.writerows(row for row in rows if (row["particion"] == "test") == is_test)
            (root / "frozen_req02.json").write_text(json.dumps({"protocol_sha256": digest(plan_path),
                "members": {row["sha256"]: "fixture" for row in rows if row["particion"] == "test"}}), encoding="utf-8")
            (root / "estado_dataset.json").write_text(json.dumps({"req02_prueba_reservada": True,
                "historial_run07_verificado": True, "inventario_historico_no_verificado": [],
                "capturas_sha_distintos": 600, "calidad": {"calidad_encuadre_trazabilidad_aprobados": 600}}),
                encoding="utf-8")
            seal(root, plan_path, receipt)
            development = root / "ml"
            shutil.copytree(root / "development", development / "development")
            shutil.copyfile(root / "development.csv", development / "development.csv")
            enrolled, _, blockers = preflight(development, receipt)
            self.assertEqual(len(enrolled), 440)
            self.assertFalse(blockers)
            self.assertFalse((development / "reserved_req02").exists())
            (development / "development.csv").write_bytes((root / "development.csv").read_bytes() + b"\n")
            self.assertIn("el acta no corresponde", preflight(development, receipt)[2][-1])


if __name__ == "__main__":
    unittest.main()
