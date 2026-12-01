"""Reproduce the C10 fusion from authorized feature caches or export an isolated Android head."""

import argparse
import csv
import hashlib
import io
import json
import zipfile
from collections import Counter
from itertools import product
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import normalize
from threadpoolctl import threadpool_limits

SEEDS = (42, 1729, 7, 314, 2026)
DINO_SHA256 = "83141175ec78b4ff9a2bb58a4c7c264ba0054d1c2e122e5a8114b79a8d4179ea"
MOBILE_SHA256 = "002803a73df2ab65425267ee2082d1ec213b6aa9716f19ac1a1ed5361239c5f6"
LABELS = ("no_visible_signs", "possible_scale")


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def load(archive, cache):
    with zipfile.ZipFile(archive) as source:
        rows = list(csv.DictReader(io.StringIO(source.read("manifest_900.csv").decode("utf-8-sig"))))
    hashes = [row["sha256"] for row in rows]
    if len(rows) != 900 or len(set(hashes)) != len(rows) or Counter(row["clase"] for row in rows) != {
        "sanas": 450, "con_queresa": 450,
    }:
        raise ValueError("El CSV no coincide con el corpus histórico")
    origins = {row["sha256"]: row for row in rows if row["tipo"] == "original"}
    groups = {}
    for row in rows:
        source = origins.get(row["sha256_original"])
        fields = ("grupo_origen", "clase", "particion")
        assignment = (row["clase"], row["particion"])
        if (source is None or any(row[name] != source[name] for name in fields)
                or groups.setdefault(row["grupo_origen"], assignment) != assignment
                or row["tipo"] not in {"original", "aumentada"}
                or (row["tipo"] == "aumentada" and row["particion"] != "train")):
            raise ValueError("Un origen, grupo o derivado cruza clases o particiones")
    with np.load(cache / "features_900_dinov2_textura.npz") as dino, np.load(
        cache / "features_900_mobilenetv3small_recorte_65.npz"
    ) as mobile:
        if dino["sha"].tolist() != hashes or mobile["sha"].tolist() != hashes:
            raise ValueError("Las características no corresponden al mismo manifiesto y orden")
        features = normalize(np.concatenate([dino["dino_detalle"], dino["dino_centro"], mobile["features"]], axis=1))
    if features.shape != (900, 1344) or not np.isfinite(features).all():
        raise ValueError("Características de fusión inválidas")
    return rows, features


def weights(rows):
    variants = Counter((r["clase"], r["grupo_origen"], r["sha256_original"]) for r in rows)
    originals = Counter((label, source) for label, source, _ in variants)
    sources = Counter(label for label, _ in originals)
    return np.array([len(rows) / (2 * sources[label] * originals[label, source] * variants[label, source, photo])
                     for label, source, photo in ((r["clase"], r["grupo_origen"], r["sha256_original"]) for r in rows)])


def head(rows, features, excluded):
    selected = [i for i, r in enumerate(rows) if r["grupo_origen"] not in excluded]
    train = [rows[i] for i in selected]
    y = [int(row["clase"] == "con_queresa") for row in train]
    with threadpool_limits(limits=4):
        return LogisticRegression(C=10.0, max_iter=1000).fit(features[selected], y, sample_weight=weights(train))


def control_split(rows, indices, seed):
    ordered = sorted(indices, key=lambda i: hashlib.sha256(f"{seed}:{rows[i]['sha256']}".encode()).hexdigest())
    count = max(2, len(ordered) * 2 // 3)
    return np.asarray(ordered[:count]), np.asarray(ordered[count:])


def held_indices(rows, group, label):
    return [i for i, r in enumerate(rows) if r["grupo_origen"] == group and r["clase"] == label and r["tipo"] == "original"]


def historical(rows, features):
    """Reproduce the already published rotation, for evidence only."""
    groups = [sorted({r["grupo_origen"] for r in rows if r["clase"] == label}) for label in ("con_queresa", "sanas")]
    all_matrices = {seed: np.zeros((2, 2), dtype=int) for seed in SEEDS}
    for positive, healthy in product(*groups):
        pos = held_indices(rows, positive, "con_queresa")
        neg = held_indices(rows, healthy, "sanas")
        score = head(rows, features, {positive, healthy}).decision_function(features)
        for seed, matrix in all_matrices.items():
            controls, test = control_split(rows, neg, seed)
            threshold = np.nextafter(np.max(score[controls]), np.inf)
            predicted = score[np.concatenate([pos, test])] >= threshold
            np.add.at(matrix, ([1] * len(pos) + [0] * len(test), predicted.astype(int)), 1)
    return all_matrices


def export_mobile(rows, features, cache, weights_file, output):
    import tensorflow as tf

    # The deployment head never fits even a variant of a reserved historical unit.
    excluded = {r["grupo_origen"] for r in rows if r["particion"] == "test"}
    if len(excluded) != 2:
        raise ValueError("Reserva histórica inválida")
    dino = cache / "dinov2-small.onnx"
    if digest(dino) != DINO_SHA256 or digest(weights_file) != MOBILE_SHA256:
        raise ValueError("Los pesos públicos no coinciden con la versión verificada")
    model = head(rows, features, excluded)
    base = tf.keras.applications.MobileNetV3Small(input_shape=(160, 160, 3), include_top=False,
                                                   include_preprocessing=True, pooling="avg", weights=None)
    base.load_weights(str(weights_file))
    base.trainable = False
    output.mkdir(parents=True)
    saved = output.parent / (output.name + "-savedmodel")
    base.export(saved, input_signature=[tf.TensorSpec([1, 160, 160, 3], tf.float32)])
    converter = tf.lite.TFLiteConverter.from_saved_model(str(saved))
    (output / "fusion-mobile.tflite").write_bytes(converter.convert())
    (output / "fusion-dino.onnx").write_bytes(dino.read_bytes())
    (output / "fusion-head.json").write_text(json.dumps({
        "version": 1, "model": "fusion_local/C10", "labels": LABELS, "coefficient": model.coef_[0].tolist(),
        "intercept": float(model.intercept_[0]), "calibration": "max_healthy_reference_margin_0",
        "training_excludes_historical_test": True,
    }), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("cache", type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--reproduce", action="store_true")
    mode.add_argument("--mobile-out", type=Path)
    parser.add_argument("--mobile-weights", type=Path)
    args = parser.parse_args()
    rows, features = load(args.archive, args.cache)
    if args.reproduce:
        print(json.dumps({seed: matrix.tolist() for seed, matrix in historical(rows, features).items()}, indent=2))
    else:
        if not args.mobile_weights:
            parser.error("--mobile-out requiere --mobile-weights")
        export_mobile(rows, features, args.cache, args.mobile_weights, args.mobile_out)


if __name__ == "__main__":
    main()
