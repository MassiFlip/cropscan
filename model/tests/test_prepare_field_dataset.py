import argparse
import csv
import io
import json
import random
import tempfile
import unittest
import zipfile
from pathlib import Path

from PIL import Image, ImageDraw

from model.prepare_field_dataset import LABELS, build_dataset, photo_quality, sha


def photo(seed):
    rng = random.Random(seed)
    image = Image.new("RGB", (640, 480))
    draw = ImageDraw.Draw(image)
    for y in range(0, 480, 20):
        for x in range(0, 640, 20):
            gray = rng.randrange(65, 193)
            draw.rectangle((x, y, x + 19, y + 19), fill=(gray, gray, gray))
    output = io.BytesIO()
    image.save(output, "PNG")
    return output.getvalue()


class FieldDatasetTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.pack = self.root / "captures"
        self.reviews = []
        self.review_file = self.root / "reviews.csv"
        self.history = self.root / "history.csv"
        self.run06 = self.root / "run06.csv"
        for path in (self.history, self.run06):
            data = photo(10001)
            (self.root / "motupe.png").write_bytes(data)
            path.write_text(
                "archivo,clase,particion,tipo,sha256,grupo_origen,fuente\n"
                f"motupe.png,con_queresa,test,original,{sha(data)},unprg_motupe,tesis\n",
                encoding="utf-8",
            )
        self.plan = self.root / "plan.json"
        self.plan.write_text(json.dumps({
            "protocol_ref": "synthetic-test-only",
            "eligible_after": "2026-11-01T00:00:00Z",
            "min_originals": dict.fromkeys(LABELS, 2),
            "min_independent_groups": dict.fromkeys(LABELS, 2),
        }), encoding="utf-8")
        self.args = argparse.Namespace(
            history=self.history, run06=self.run06, run06_images=self.root,
            reviews=self.review_file, plan=self.plan, inputs=[self.pack],
            out=self.root / "out", freeze_req02=False,
        )

    def capture(self, index, label=LABELS[0], cohort="development", review=True, **fields):
        data = photo(index)
        digest = sha(data)
        record = dict(
            sha256=digest, schema=1, type="original", photo="photo.png", parcel=f"p{index}",
            session=f"s{index}", origin=f"o{index}", provenance=f"source{index}",
            authorization=f"permission{index}", variety="Naval", location="Huaral",
            capture_method="camera", proposed_label=LABELS[0],
            recorded_at="2026-11-03T13:00:00Z", captured_at="2026-11-03T13:00:00Z",
        )
        record.update(fields)
        folder = self.pack / "records" / digest
        folder.mkdir(parents=True)
        (folder / "metadata.json").write_text(json.dumps(record), encoding="utf-8")
        (folder / "photo.png").write_bytes(data)
        if review:
            self.reviews.append(dict(
                **{name: record[name] for name in ("sha256", "parcel", "session", "origin",
                                                  "provenance", "authorization", "variety", "location",
                                                  "captured_at")},
                label=label, reviewer="ag-test", evidence=f"evidence{index}", host="Persea americana",
                subject="fruit", reviewed_at="2026-11-04T13:00:00Z", provenance_verified="yes",
                authorization_verified="yes", authorization_scope=cohort, cohort=cohort, history_screened="yes",
                condition="healthy_reviewed" if label == LABELS[0] else "documented_scale",
                species="" if label == LABELS[0] else "Hemiberlesia lataniae",
            ))
        return digest, folder

    def run_pipeline(self):
        with self.review_file.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(self.reviews[0]) if self.reviews else ["sha256"])
            writer.writeheader()
            writer.writerows(self.reviews)
        return build_dataset(self.args)

    def manifest(self):
        with (self.args.out / "manifest.csv").open(encoding="utf-8", newline="") as stream:
            return {row["sha256"]: row for row in csv.DictReader(stream)}

    def test_pending_bad_hash_duplicates_and_png_verification(self):
        verified, _ = self.capture(1)
        pending, _ = self.capture(2, review=False)
        damaged, folder = self.capture(3)
        (folder / "photo.png").write_bytes(b"changed")
        historical, _ = self.capture(10001, LABELS[1])
        archive = self.root / "same.zip"
        with zipfile.ZipFile(archive, "w") as zip_file:
            for file in self.pack.glob(f"records/{verified}/*"):
                zip_file.write(file, file.relative_to(self.pack).as_posix())
        self.args.inputs.append(archive)
        report = self.run_pipeline()
        manifest = self.manifest()
        self.assertEqual(report["copias_exactas_recibidas"], 1)
        self.assertEqual(report["integridad_invalida"], 1)
        self.assertEqual(manifest[verified]["estado"], "verificada")
        self.assertEqual(manifest[pending]["estado"], "pendiente_validacion")
        self.assertEqual(manifest[pending]["etiqueta"], "")
        self.assertEqual(manifest[damaged]["motivos"], "sha256_no_coincide")
        self.assertIn("grupo_historico", manifest[historical]["motivos"])
        self.assertFalse(report["req02_prueba_reservada"])
        self.assertFalse(photo_quality(photo(1), "png")["flags"])

    def test_groups_manifest_and_frozen_prospective_test(self):
        first, _ = self.capture(11, parcel="shared")
        second, _ = self.capture(12, LABELS[1], parcel="shared")
        self.capture(13)
        self.capture(14, LABELS[1])
        for i in range(20, 24):
            self.capture(i, LABELS[i % 2], "req02")
        self.assertFalse(self.run_pipeline()["req02_prueba_reservada"])
        self.args.freeze_req02 = True
        report = self.run_pipeline()
        self.assertTrue(report["req02_prueba_reservada"])
        self.assertEqual(report["particiones"]["test"], dict.fromkeys(LABELS, 2))
        manifest = self.manifest()
        self.assertEqual(manifest[first]["grupo"], manifest[second]["grupo"])
        self.assertEqual(manifest[first]["particion"], manifest[second]["particion"])
        for row in manifest.values():
            self.assertEqual(sha((self.args.out / row["archivo"]).read_bytes()), row["sha256"])
        frozen = (self.args.out / "frozen_req02.json").read_bytes()
        new, _ = self.capture(30, cohort="req02")
        self.run_pipeline()
        self.assertEqual(self.manifest()[new]["particion"], "")
        self.capture(31, parcel="p20")
        with self.assertRaisesRegex(ValueError, "Cambió la prueba"):
            self.run_pipeline()
        self.assertEqual(frozen, (self.args.out / "frozen_req02.json").read_bytes())

    def test_near_duplicate_and_pending_bridge_block_cross_cohort(self):
        first, folder = self.capture(50, parcel="parcel-dev", session="shared-session")
        match = folder / "photo.png"
        with Image.open(match) as image:
            destination = io.BytesIO()
            image.save(destination, "PNG", compress_level=1)
        data = destination.getvalue()
        digest = sha(data)
        dupe = self.pack / "records" / digest
        dupe.mkdir()
        meta = json.loads((folder / "metadata.json").read_bytes())
        meta.update(sha256=digest, session="another-session", parcel="other-parcel")
        (dupe / "metadata.json").write_text(json.dumps(meta), encoding="utf-8")
        (dupe / "photo.png").write_bytes(data)
        self.capture(51, review=False, session="shared-session", origin="bridge")
        other, _ = self.capture(52, LABELS[1], "req02", origin="bridge")
        self.run_pipeline()
        manifest = self.manifest()
        self.assertIn("similar", manifest[first]["motivos"])
        self.assertIn("similar", manifest[digest]["motivos"])
        self.assertIn("cohortes_en_conflicto", manifest[other]["motivos"])
        self.assertEqual(manifest[first]["grupo"], manifest[other]["grupo"])

    def test_review_batch_only_exports_technically_eligible_unreviewed_originals(self):
        pending, folder = self.capture(81, review=False)
        self.capture(82)
        self.capture(83, review=False, authorization="")
        self.capture(10001, review=False)
        self.args.review_out = self.root / "review.zip"
        report = self.run_pipeline()
        self.assertEqual(report["lote_revision_originales"], 1)
        with zipfile.ZipFile(self.args.review_out) as archive:
            photo_path = f"originales/{pending}.png"
            self.assertEqual(set(archive.namelist()), {photo_path, "revisiones.csv"})
            self.assertEqual(archive.read(photo_path), (folder / "photo.png").read_bytes())
            review, = csv.DictReader(archive.read("revisiones.csv").decode("utf-8-sig").splitlines())
            self.assertEqual(review["sha256"], pending)
            for field in ("label", "evidence", "reviewer", "framing_verified"):
                self.assertEqual(review[field], "")
        with self.assertRaisesRegex(ValueError, "lote de revisión ya existe"):
            self.run_pipeline()

    def test_explicit_units_keep_connected_captures_out_of_different_splits(self):
        plan = json.loads(self.plan.read_bytes())
        plan.update(units_by_split={"train": ["p91"], "validation": ["p92"], "test": ["p93"]},
                    min_originals=dict.fromkeys(LABELS, 80), min_independent_groups=dict.fromkeys(LABELS, 12))
        self.plan.write_text(json.dumps(plan), encoding="utf-8")
        self.args.run07 = self.root / "missing-run07.csv"
        first, _ = self.capture(91, session="same-session")
        second, _ = self.capture(92, LABELS[1], session="same-session")
        for row in self.reviews:
            row["framing_verified"] = "yes"
        report = self.run_pipeline()
        self.assertFalse(report["req02_prueba_reservada"])
        for digest in (first, second):
            self.assertIn("cruce_entre_particiones", self.manifest()[digest]["motivos"])
            self.assertEqual(self.manifest()[digest]["particion"], "")


if __name__ == "__main__":
    unittest.main()
