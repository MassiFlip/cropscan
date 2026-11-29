"""Run the single, preregistered label-smoothing trial from CropScan run 04."""

import argparse
import csv
import json
import os
import platform
from collections import Counter
from pathlib import Path
from time import perf_counter

import numpy as np
from PIL import __version__ as pillow_version

from finetune_experimental import test_metrics, weights_sha256
from prepare_experimental_dataset import digest, read_rows
from train import LABELS, lite_scores
from train_experimental import batches, export_and_smoke_test, load_split, save_history, verify_data, write_json


def dense_labels(tf, data, smoothing=0.0):
    def encode(*parts):
        labels = tf.one_hot(parts[1], len(LABELS)) * (1 - smoothing) + smoothing / len(LABELS)
        return (parts[0], labels, *parts[2:])

    return data.map(encode)


def audit_test(output, rows, tensors, baseline, selected, audit_path):
    backgrounds = {r["archivo"]: r["fondo"] for r in read_rows(audit_path)}
    categories = Counter()
    luma_by_outcome = {"false_positive": [], "correct_clear": []}
    fp_scores = []
    transitions = Counter()
    with (output / "predicciones_prueba.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(("archivo", "etiqueta_fuente_clase", "grupo", "fondo_revisado",
                         "luma_media_entrada", "run04_clear", "run04_scale", "run05_clear",
                         "run05_scale", "run04_argmax", "candidate_argmax", "run04_false_positive"))
        for r, x, a, b in zip(rows, tensors, baseline, selected, strict=True):
            old, new = int(a.argmax()), int(b.argmax())
            healthy = r["clase"] == "sanas"
            background = backgrounds.get(r["archivo"], "")
            luma = float((x @ np.array([0.299, 0.587, 0.114])).mean())
            if healthy:
                categories[(background, old)] += 1
                luma_by_outcome["false_positive" if old else "correct_clear"].append(luma)
                transitions[f"{old}->{new}"] += 1
                if old:
                    fp_scores.append(float(a[1]))
            writer.writerow((r["archivo"], r["clase"], r["grupo_origen"], background, luma,
                             *map(float, a), *map(float, b), old, new, healthy and old == 1))
    return {
        "run04_false_positives": len(fp_scores),
        "score_median": float(np.median(fp_scores)),
        "score_at_least_0_99": sum(p >= 0.99 for p in fp_scores),
        "score_at_least_0_999": sum(p >= 0.999 for p in fp_scores),
        "healthy_test_by_background": {b: {"correct_clear": categories[b, 0], "false_positive": categories[b, 1]}
                                       for b in sorted({b for b, _ in categories})},
        "median_luma_by_outcome": {key: float(np.median(values)) for key, values in luma_by_outcome.items()},
        "healthy_transitions": dict(transitions),
    }


def run(dataset, run04, output):
    start = perf_counter()
    os.environ.setdefault("TF_ENABLE_ONEDNN_OPTS", "0")
    import matplotlib
    import tensorflow as tf

    matplotlib.use("Agg")
    from matplotlib import pyplot as plt

    prior = json.loads((run04 / "status.json").read_text(encoding="utf-8"))
    checkpoint = run04 / "cropscan_experimental.keras"
    config = dict(prior["config"], label_smoothing=0.05)
    tf.config.set_visible_devices([], "GPU")
    tf.config.threading.set_inter_op_parallelism_threads(config["inter_op_threads"])
    tf.config.threading.set_intra_op_parallelism_threads(config["intra_op_threads"])
    tf.keras.utils.set_random_seed(config["seed"])
    tf.config.experimental.enable_op_determinism()
    output.mkdir(parents=True, exist_ok=True)
    if (output / "status.json").exists():
        raise FileExistsError("Usa una carpeta nueva para los resultados.")
    status_file = output / "status.json"
    status = {"step": "verification", "config": config, "scientific_validation": False,
              "original_keras_sha256": digest(checkpoint),
              "environment": {"python": platform.python_version(), "tensorflow": tf.__version__,
                              "keras": tf.keras.__version__, "numpy": np.__version__,
                              "pillow": pillow_version, "matplotlib": matplotlib.__version__, "device": "CPU",
                              "oneDNN": os.environ["TF_ENABLE_ONEDNN_OPTS"]}}
    try:
        if prior["step"] != "complete" or status["original_keras_sha256"] != prior["selected_keras_sha256"]:
            raise ValueError("El punto de partida no coincide con la corrida 04.")
        rows, status["data"] = verify_data(dataset)
        if status["data"]["manifest_sha256"] != prior["data"]["manifest_sha256"]:
            raise ValueError("El conjunto difiere de la corrida 04.")
        counts = Counter(r["particion"] for r in rows)
        if counts != {"train": 806, "validation": 8, "test": 86}:
            raise ValueError(f"Particiones incompatibles: {counts}")
        original = tf.keras.models.load_model(checkpoint, compile=False)
        model = tf.keras.models.load_model(checkpoint, compile=False)
        before = weights_sha256(model)
        if before != prior["selection"]["selected_weights_sha256"]:
            raise ValueError("Los pesos cargados no coinciden con la corrida 04.")
        status["weight_sha256_before"] = before
        status["parameters"] = model.count_params()
        train_x, train_y, _ = load_split(dataset, rows, "train")
        val_x, val_y, _ = load_split(dataset, rows, "validation")
        weights = (len(train_y) / (len(LABELS) * np.bincount(train_y))).astype(np.float32)
        status["class_weights"] = dict(zip(LABELS, map(float, weights), strict=True))
        status["groups_of_originals"] = {
            split: dict(Counter(f"{r['clase']}:{r['grupo_origen']}" for r in rows
                                if r["particion"] == split and r["tipo"] == "original"))
            for split in counts
        }
        train_luma = train_x @ np.array([0.299, 0.587, 0.114], dtype=np.float32)
        light = (train_luma >= 243).mean(axis=(1, 2)) > 0.65
        train_rows = [r for r in rows if r["particion"] == "train"]
        status["bright_training_frames"] = {
            f"{label}:{kind}": {"bright": sum(bool(flag) for r, flag in zip(train_rows, light, strict=True)
                                             if (r["clase"], r["tipo"]) == (label, kind)),
                               "total": sum((r["clase"], r["tipo"]) == (label, kind) for r in train_rows)}
            for label in ("sanas", "con_queresa") for kind in ("original", "aumentada")
        }
        del train_luma
        val = dense_labels(tf, batches(tf, val_x, val_y, config))
        model.compile(optimizer=tf.keras.optimizers.Adam(config["learning_rate"]),
                      loss="categorical_crossentropy", metrics=["categorical_accuracy"])
        if weights_sha256(model) != before:
            raise ValueError("La compilación cambió los pesos iniciales.")

        def validation_result():
            metrics = model.evaluate(val, verbose=0, return_dict=True)
            scores = model.predict(val, verbose=0)
            return {"loss": float(metrics["loss"]), "accuracy": float(metrics["categorical_accuracy"]),
                    "positive_correct": int(np.count_nonzero((scores.argmax(axis=1) == 1) & (val_y == 1)))}

        initial = validation_result()
        if not np.isclose(initial["loss"], prior["selection"]["selected_validation"]["loss"], atol=1e-6):
            raise ValueError("La evaluación con etiquetas duras no reproduce la validación de referencia.")
        status.update(step="training", initial_validation=initial)
        write_json(status_file, status)
        print(f"Validación inicial: {initial}", flush=True)
        epoch_seconds = []
        epoch_start = 0.0

        def start_epoch(epoch, logs=None):
            nonlocal epoch_start
            epoch_start = perf_counter()

        def end_epoch(epoch, logs=None):
            epoch_seconds.append(perf_counter() - epoch_start)

        clock = tf.keras.callbacks.LambdaCallback(on_epoch_begin=start_epoch, on_epoch_end=end_epoch)
        stop = tf.keras.callbacks.EarlyStopping(monitor="val_loss", mode="min",
                                               patience=config["patience"], restore_best_weights=True)
        train = dense_labels(tf, batches(tf, train_x, train_y, config, weights=weights), config["label_smoothing"])
        history = model.fit(train, validation_data=val, epochs=config["epochs"], callbacks=[clock, stop],
                            verbose=2).history
        best = int(np.argmin(history["val_loss"]))
        adjusted = validation_result()
        if not np.isclose(adjusted["loss"], history["val_loss"][best], atol=1e-6):
            raise ValueError("La restauración no corresponde a la mejor pérdida de validación.")
        accepted = (adjusted["loss"] < initial["loss"] and adjusted["accuracy"] >= initial["accuracy"]
                    and adjusted["positive_correct"] >= initial["positive_correct"])
        status.update(step="selected_before_test", epochs_completed=len(epoch_seconds),
                      selection={"accepted": accepted, "best_adjusted_epoch": best + 1,
                                 "best_adjusted_validation": adjusted, "selected": "run05" if accepted else "run04",
                                 "selected_weights_sha256": weights_sha256(model) if accepted else before})
        write_json(status_file, status)
        history["accuracy"] = history["categorical_accuracy"]
        history["val_accuracy"] = history["val_categorical_accuracy"]
        save_history(output, history, plt, epoch_seconds)

        def compile_for_test(candidate):
            candidate.compile(loss="sparse_categorical_crossentropy", metrics=["accuracy"])

        # Test images enter the inference path only after the validation decision is persisted.
        test_x, test_y, test_rows = load_split(dataset, rows, "test")
        compile_for_test(original)
        baseline, baseline_scores = test_metrics(original, tf, test_x, test_y, config)
        historical = json.loads((run04 / "metricas.json").read_text(encoding="utf-8"))["descriptive_test"]
        if baseline["matrix"] != historical["matrix"]:
            raise ValueError("La auditoría no reproduce la matriz histórica de la corrida 04.")
        evaluated, scores = baseline, baseline_scores
        if accepted:
            compile_for_test(model)
            target = output / "cropscan_experimental.keras"
            model.save(target)
            status["keras_sha256"] = digest(target)
            evaluated, scores = test_metrics(model, tf, test_x, test_y, config)
            status["tflite"] = export_and_smoke_test(tf, model, output, test_x, test_y, test_rows,
                                                    config["tflite_max_abs_error"])
            lite = lite_scores((output / "cropscan_experimental.tflite").read_bytes(), test_x)
            error = float(np.max(np.abs(lite - scores)))
            changes = int(np.count_nonzero(lite.argmax(axis=1) != scores.argmax(axis=1)))
            if (not np.isfinite(lite).all() or not np.allclose(lite.sum(axis=1), 1, atol=0.001)
                    or error > config["tflite_max_abs_error"] or changes):
                raise ValueError("Falló la comprobación Keras–TFLite en prueba.")
            status["tflite"]["test_equivalence"] = {"max_absolute_error": error, "class_changes": changes,
                                                    "images": len(test_y)}
        analysis = audit_test(output, test_rows, test_x, baseline_scores, scores,
                              run04.parent / "cnn_900_error_analysis" / "revision_fondos.csv")
        run03 = json.loads((run04.parent / "cnn_900_github_run_03" / "status.json")
                           .read_text(encoding="utf-8"))["test_descriptive"]
        write_json(output / "metricas.json", {"run03_reference": run03, "run04_reproduced": baseline,
                                             "selected_test": evaluated, "selected": status["selection"]["selected"]})
        write_json(output / "auditoria_falsos_positivos.json", analysis)
        write_json(output / "matriz_confusion.json", evaluated["matrix"])
        if digest(checkpoint) != status["original_keras_sha256"]:
            raise ValueError("El modelo original cambió durante la corrida.")
        status["step"] = "complete"
    except Exception as error:
        status["error"] = {"type": type(error).__name__, "message": str(error)}
        raise
    finally:
        status["total_seconds"] = perf_counter() - start
        write_json(status_file, status)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("run04", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    run(args.dataset.resolve(), args.run04.resolve(), args.output.resolve())
