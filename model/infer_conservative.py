"""Evaluate fixed, offline post-processing rules for CropScan's frozen TFLite model."""

import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path
from time import perf_counter

import numpy as np
from PIL import Image, ImageOps

from prepare_experimental_dataset import digest, read_rows, verify


SIZE = 160
CLASSES = ("sanas", "con_queresa", "no_concluyente")
STRATEGIES = ("original", "calidad", "consistencia", "corte_softmax", "conservadora")
VIEWS = ("completa", "reflejo", "giro_90", "centro_85")
MODEL_HASH = "90feb048c071a71e9de693b30915121d90d153fc310d7f71e16eba6e48a9c0d0"
MANIFEST_HASH = "0409e71a0d7cc5e75c5376c454afff4dfffe3a776565dbf7e3716ceb65fb42d5"
NOTICE = "MODELO EXPERIMENTAL — RESULTADOS NO VALIDADOS"
DISPLAY = ("Sin signos visibles", "Posible queresa", "No concluyente")


def model_reader(path):
    model = path.read_bytes()
    if hashlib.sha256(model).hexdigest() != MODEL_HASH:
        raise ValueError("El modelo no coincide con el SHA-256 de CropScan v1.")
    import tensorflow as tf

    interpreter = tf.lite.Interpreter(model_content=model, num_threads=2)
    interpreter.allocate_tensors()
    input_spec, = interpreter.get_input_details()
    output_spec, = interpreter.get_output_details()
    if (tuple(input_spec["shape"]) != (1, SIZE, SIZE, 3)
            or tuple(output_spec["shape"]) != (1, 2)
            or input_spec["dtype"] != np.float32 or output_spec["dtype"] != np.float32):
        raise ValueError("Contrato TFLite incompatible.")

    def predict(pixels):
        interpreter.set_tensor(input_spec["index"], pixels[None].astype(np.float32))
        interpreter.invoke()
        scores = interpreter.get_tensor(output_spec["index"])[0]
        if (not np.isfinite(scores).all() or np.any(scores < 0) or np.any(scores > 1)
                or not np.isclose(scores.sum(), 1, atol=0.001)):
            raise ValueError("Salida TFLite inválida.")
        return scores

    return predict


def tensor(image):
    return np.asarray(image.resize((SIZE, SIZE), Image.Resampling.BILINEAR))


def quality(pixels, size):
    luma = pixels @ np.array([0.299, 0.587, 0.114])
    deviation = float(luma.std())
    dark = float((luma <= 5).mean())
    light = float((luma >= 250).mean())
    reasons = [name for condition, name in (
        (min(size) < SIZE, "resolucion_baja"),
        (deviation < 5, "contraste_global_bajo"),
        (max(dark, light) >= 0.98, "cuadro_casi_negro_o_blanco"),
    ) if condition]
    return {"width": size[0], "height": size[1], "luma_deviation": deviation,
            "dark_fraction": dark, "light_fraction": light, "reasons": reasons}


def roi_crop(image, bounds):
    x0, y0, x1, y1 = bounds
    if not (0 <= x0 < x1 <= 8 and 0 <= y0 < y1 <= 8):
        raise ValueError("La región debe tener área positiva y estar dentro de la rejilla 0–8.")
    width, height = image.size
    return image.crop(tuple(round(v * size / 8)
                            for v, size in zip(bounds, (width, height, width, height), strict=True)))


def read_photo(path, predict, bounds=None):
    with Image.open(path) as source:
        image = ImageOps.exif_transpose(source).convert("RGB")
    full = tensor(image)
    checks = quality(full, image.size)
    width, height = image.size
    x, y = round(width * 0.075), round(height * 0.075)
    centered = image.crop((x, y, width - x, height - y))
    view_scores = np.stack([
        predict(full), predict(tensor(ImageOps.mirror(image))),
        predict(tensor(image.transpose(Image.Transpose.ROTATE_90))), predict(tensor(centered)),
    ])
    scores = view_scores[0]
    choices = view_scores.argmax(axis=1)
    original = int(choices[0])
    agrees = np.all(choices == original) and not np.any(view_scores[:, 0] == view_scores[:, 1])
    consistency = original if agrees else 2
    decisions = {
        "original": original,
        "calidad": 2 if checks["reasons"] else original,
        "consistencia": consistency,
        "corte_softmax": original if scores.max() >= 0.90 else 2,
        "conservadora": 2 if checks["reasons"] else consistency,
    }
    roi_scores = None
    if bounds is not None:
        roi_scores = predict(tensor(roi_crop(image, bounds)))
        decisions["roi_manual"] = int(roi_scores.argmax())
    return {"decisions": decisions, "quality": checks, "scores": view_scores, "roi_scores": roi_scores}


def ratio(num, den):
    return num / den if den else None


def summarize(files, strategy):
    matrix = np.zeros((2, 3), dtype=int)
    transitions = Counter()
    for row, reading in files:
        actual = CLASSES.index(row["clase"])
        original = reading["decisions"]["original"]
        decision = reading["decisions"][strategy]
        matrix[actual, decision] += 1
        if decision != original:
            transitions[f"{row['clase']}:{CLASSES[original]}->{CLASSES[decision]}"] += 1
    covered = matrix[:, :2].sum(axis=1)
    support = matrix.sum(axis=1)
    by_class = {}
    for i, name in enumerate(CLASSES[:2]):
        correct = int(matrix[i, i])
        predicted = int(matrix[:, i].sum())
        by_class[name] = {
            "originals": int(support[i]), "predicted": predicted, "correct": correct,
            "abstentions": int(matrix[i, 2]), "coverage": ratio(int(covered[i]), int(support[i])),
            "precision": ratio(correct, predicted), "recall_overall": ratio(correct, int(support[i])),
            "f1_overall": ratio(2 * correct, int(support[i]) + predicted),
            "f1_issued": ratio(2 * correct, int(covered[i]) + predicted),
        }
    return {
        "matrix_rows_actual_columns_clear_positive_inconclusive": matrix.tolist(),
        "false_positives": int(matrix[0, 1]), "false_negatives": int(matrix[1, 0]),
        "abstentions": int(matrix[:, 2].sum()),
        "coverage": ratio(int(covered.sum()), len(files)),
        "inconclusive_rate": ratio(int(matrix[:, 2].sum()), len(files)),
        "accuracy_issued": ratio(int(matrix[0, 0] + matrix[1, 1]), int(covered.sum())),
        "macro_f1_overall": float(np.mean([row["f1_overall"] for row in by_class.values()]))
        if support.all() else None,
        "macro_f1_issued": float(np.mean([row["f1_issued"] for row in by_class.values()]))
        if covered.all() else None,
        "by_class": by_class, "transitions_from_original": dict(transitions),
    }


def manual_regions(path, rows):
    def identifier(row):
        return hashlib.sha256(row["archivo"].encode()).hexdigest()

    required = [r for r in rows if r["particion"] == "validation"
                or (r["particion"] == "test" and r["clase"] == "con_queresa")]
    required += sorted((r for r in rows if r["particion"] == "test" and r["clase"] == "sanas"),
                       key=identifier)[:16]
    annotations = read_rows(path)
    expected = [row["archivo"] for row in sorted(required, key=identifier)]
    if [(int(row["id"]), row["archivo"]) for row in annotations] != list(enumerate(expected, 1)):
        raise ValueError("Las anotaciones no cubren el subconjunto preespecificado.")
    return {r["archivo"]: tuple(int(r[k]) for k in ("x0_8", "y0_8", "x1_8", "y1_8"))
            for r in annotations}


def save_predictions(path, files):
    checks = ("width", "height", "luma_deviation", "dark_fraction", "light_fraction", "reasons")
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow([
            "archivo", "particion", "clase_real", "grupo_origen",
            *(f"{view}_{label}" for view in VIEWS for label in CLASSES[:2]),
            "roi_sanas", "roi_con_queresa", *checks, *STRATEGIES, "roi_manual",
        ])
        for row, reading in files:
            roi = reading["roi_scores"]
            decisions = reading["decisions"]
            writer.writerow([
                *(row[key] for key in ("archivo", "particion", "clase", "grupo_origen")),
                *map(float, reading["scores"].ravel()), *(map(float, roi) if roi is not None else ("", "")),
                *(reading["quality"][key] for key in checks[:-1]), ";".join(reading["quality"]["reasons"]),
                *(CLASSES[decisions[key]] if key in decisions else "" for key in (*STRATEGIES, "roi_manual")),
            ])


def evaluate(dataset, model, output, roi):
    started = perf_counter()
    manifest = dataset / "manifest.csv"
    if digest(manifest) != MANIFEST_HASH:
        raise ValueError("El manifiesto no coincide con el dataset histórico de CropScan.")
    rows = read_rows(manifest)
    integrity = verify(dataset, rows)
    regions = manual_regions(roi, rows)
    predict = model_reader(model)
    results = {"model_sha256": digest(model), "manifest_sha256": digest(manifest),
               "roi_sha256": digest(roi), "data": integrity, "splits": {}}
    files = []
    for split in ("validation", "test"):
        samples = [(row, read_photo(dataset / row["archivo"], predict, regions.get(row["archivo"])))
                   for row in rows if row["particion"] == split]
        files.extend(samples)
        subset = [(r, read) for r, read in samples if "roi_manual" in read["decisions"]]
        positive_row, positive = next((r, read) for r, read in samples if r["clase"] == "con_queresa")
        results["splits"][split] = {
            "strategies": {name: summarize(samples, name) for name in STRATEGIES},
            "manual_roi_subset": {name: summarize(subset, name) for name in ("original", "roi_manual")},
            "positive": {"image": positive_row["archivo"], "views": positive["scores"].tolist(),
                         "roi_scores": positive["roi_scores"].tolist(),
                         "decisions": {key: CLASSES[value] for key, value in positive["decisions"].items()}},
        }
        false_scores = [float(read["scores"][0, 1]) for r, read in samples
                        if r["clase"] == "sanas" and read["decisions"]["original"] == 1]
        results["splits"][split]["original_false_positive_scores"] = {
            "count": len(false_scores), "minimum": min(false_scores, default=None),
            "median": float(np.median(false_scores)) if false_scores else None,
            "maximum": max(false_scores, default=None),
            "at_least_0_90": sum(score >= 0.90 for score in false_scores),
            "at_least_0_99": sum(score >= 0.99 for score in false_scores),
            "at_least_0_999": sum(score >= 0.999 for score in false_scores),
        }
    if digest(model) != MODEL_HASH:
        raise ValueError("El modelo cambió durante la evaluación.")
    results["elapsed_seconds"] = perf_counter() - started
    output.mkdir(parents=True, exist_ok=True)
    save_predictions(output / "predicciones.csv", files)
    with (output / "metricas.json").open("x", encoding="utf-8") as stream:
        json.dump(results, stream, indent=2, ensure_ascii=False)
        stream.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    modes = parser.add_subparsers(dest="command", required=True)
    batch = modes.add_parser("evaluate")
    batch.add_argument("dataset", type=Path)
    batch.add_argument("roi", type=Path)
    batch.add_argument("output", type=Path)
    single = modes.add_parser("photo")
    single.add_argument("image", type=Path)
    single.add_argument("--roi", nargs=4, type=int)
    args = parser.parse_args()
    if args.command == "evaluate":
        evaluate(args.dataset, args.model, args.output, args.roi)
        return
    predict = model_reader(args.model)
    try:
        reading = read_photo(args.image, predict, args.roi)
    except OSError:
        print(json.dumps({"aviso": NOTICE, "resultado_experimental": DISPLAY[2],
                          "explicacion": "La foto no se pudo leer. Elige otra imagen."},
                         indent=2, ensure_ascii=False))
        return
    decision = reading["decisions"]["conservadora"]
    result = {
        "aviso": NOTICE, "resultado_experimental": DISPLAY[decision],
        "explicacion": "Puntuaciones softmax sin calibrar. Úsalas solo como referencia experimental.",
        "control_fotografico": reading["quality"],
        "vistas": dict(zip(VIEWS, reading["scores"].tolist(), strict=True)),
    }
    if decision == 2:
        result["motivo"] = ("La foto activó el control fotográfico."
                            if reading["quality"]["reasons"] else "Las vistas discrepan o hay empate.")
        result["sugerencia"] = "Revisa la iluminación y el encuadre, o solicita revisión especializada."
    if args.roi is not None:
        result["recorte_manual"] = {"resultado": DISPLAY[reading["decisions"]["roi_manual"]],
                                     "puntuaciones": reading["roi_scores"].tolist()}
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
