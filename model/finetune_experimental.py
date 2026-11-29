"""Continue a recorded CropScan model, selecting the result by validation loss only."""

import argparse
import hashlib
import json
import os
import platform
from collections import Counter
from pathlib import Path
from time import perf_counter

import numpy as np
from PIL import __version__ as pillow_version

from prepare_experimental_dataset import digest
from train import LABELS, SIZE, lite_scores
from train_experimental import (
    CONFIG, batches, export_and_smoke_test, load_split, save_history, verify_data, write_json,
)


def weights_sha256(model):
    fingerprint = hashlib.sha256()
    for weight in model.get_weights():
        fingerprint.update(weight.tobytes())
    return fingerprint.hexdigest()


def test_metrics(model, tf, images, labels, config):
    data = batches(tf, images, labels, config)
    scores = model.predict(data.map(lambda x, y: x), verbose=0)
    matrix = np.zeros((2, 2), dtype=int)
    np.add.at(matrix, (labels, scores.argmax(axis=1)), 1)
    by_class = {}
    for label, index in LABELS.items():
        correct = int(matrix[index, index])
        actual = int(matrix[index].sum())
        predicted = int(matrix[:, index].sum())
        by_class[label] = {
            "support": actual, "predicted": predicted,
            "precision": correct / predicted if predicted else None,
            "recall": correct / actual,
            "f1": 2 * correct / (actual + predicted),
        }
    result = {
        "accuracy": float(matrix.trace() / len(labels)),
        "loss": float(model.evaluate(data, verbose=0, return_dict=True)["loss"]),
        "per_class": by_class,
        "macro_f1": sum(item["f1"] for item in by_class.values()) / len(by_class),
        "false_positives": int(matrix[0, 1]), "false_negatives": int(matrix[1, 0]),
        "matrix": {"class_order": list(LABELS), "rows": "actual", "columns": "predicted",
                   "values": matrix.tolist()},
    }
    return result, scores


def finetune(dataset, original, output):
    started = perf_counter()
    os.environ.setdefault("TF_ENABLE_ONEDNN_OPTS", "0")
    import matplotlib
    import tensorflow as tf

    matplotlib.use("Agg")
    from matplotlib import pyplot as plt

    base = json.loads((original.parent / "status.json").read_text(encoding="utf-8"))
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    if config != base["config"] or base["step"] != "complete":
        raise ValueError("La configuración o el estado del modelo inicial difiere de la corrida 03.")
    config.update(learning_rate=0.00001, epochs=5, patience=2)
    tf.config.set_visible_devices([], "GPU")
    tf.config.threading.set_inter_op_parallelism_threads(config["inter_op_threads"])
    tf.config.threading.set_intra_op_parallelism_threads(config["intra_op_threads"])
    tf.keras.utils.set_random_seed(config["seed"])
    tf.config.experimental.enable_op_determinism()
    output.mkdir(parents=True)
    status_path = output / "status.json"
    original_hash = digest(original)
    status = {
        "step": "verification", "mode": "experimental_finetuning", "scientific_validation": False,
        "original_keras_sha256": original_hash, "config": config,
        "early_stopping": {"monitor": "val_loss", "patience": 2, "restore_best_weights": True},
        "environment": {"python": platform.python_version(), "tensorflow": tf.__version__,
                        "keras": tf.keras.__version__, "numpy": np.__version__, "pillow": pillow_version,
                        "matplotlib": matplotlib.__version__, "device": "CPU",
                        "oneDNN": os.environ["TF_ENABLE_ONEDNN_OPTS"]},
    }
    try:
        if original_hash != base["keras_model_sha256"]:
            raise ValueError("El archivo Keras no coincide con el SHA-256 registrado en la corrida 03.")
        rows, status["data"] = verify_data(dataset)
        counts = Counter(row["particion"] for row in rows)
        if counts != {"train": 806, "validation": 8, "test": 86}:
            raise ValueError(f"Particiones incompatibles: {counts}")
        if status["data"]["manifest_sha256"] != base["data"]["manifest_sha256"]:
            raise ValueError("El manifiesto no coincide con la corrida 03.")

        model = tf.keras.models.load_model(original, compile=False)
        if (model.count_params() != base["training"]["parameters"]
                or model.input_shape != (None, SIZE, SIZE, 3) or model.output_shape != (None, 2)):
            raise ValueError("La arquitectura cargada difiere del registro de la corrida 03.")
        status["parameters"] = model.count_params()
        status["original_weights_sha256"] = weights_sha256(model)

        def compile_model(candidate):
            candidate.compile(optimizer=tf.keras.optimizers.Adam(config["learning_rate"]),
                              loss="sparse_categorical_crossentropy", metrics=["accuracy"])

        compile_model(model)
        if weights_sha256(model) != status["original_weights_sha256"]:
            raise ValueError("Compilar cambió los pesos iniciales.")
        train_x, train_y, _ = load_split(dataset, rows, "train")
        val_x, val_y, _ = load_split(dataset, rows, "validation")
        validation = batches(tf, val_x, val_y, config)
        initial = model.evaluate(validation, verbose=0, return_dict=True)
        if not np.isclose(initial["loss"], base["training"]["final_epoch"]["val_loss"], atol=1e-6):
            raise ValueError("La pérdida inicial no reproduce la validación registrada en la corrida 03.")
        class_weights = (len(train_y) / (len(LABELS) * np.bincount(train_y))).astype(np.float32)
        status.update(step="training", initial_validation=initial,
                      class_weights=dict(zip(LABELS, map(float, class_weights))))
        write_json(status_path, status)
        print(f"Pérdida de validación inicial: {initial['loss']:.8f}", flush=True)
        stop = tf.keras.callbacks.EarlyStopping(monitor="val_loss", patience=config["patience"],
                                               mode="min", restore_best_weights=True)
        epoch_seconds = []
        epoch_started = 0.0

        def start_epoch(epoch, logs=None):
            nonlocal epoch_started
            epoch_started = perf_counter()

        def end_epoch(epoch, logs=None):
            epoch_seconds.append(perf_counter() - epoch_started)

        clock = tf.keras.callbacks.LambdaCallback(on_epoch_begin=start_epoch, on_epoch_end=end_epoch)
        fit_started = perf_counter()
        history = model.fit(batches(tf, train_x, train_y, config, weights=class_weights),
                            validation_data=validation, epochs=config["epochs"],
                            callbacks=[clock, stop], verbose=2).history
        status["fit_seconds"] = perf_counter() - fit_started
        status["epochs_completed"] = len(history["loss"])
        best = int(np.argmin(history["val_loss"]))
        observed = model.evaluate(validation, verbose=0, return_dict=True)
        if not np.isclose(observed["loss"], history["val_loss"][best], atol=1e-6):
            raise ValueError("Los pesos restaurados no corresponden a la mejor pérdida de validación.")
        improved = observed["loss"] < initial["loss"]
        status["best_adjusted_weights_sha256"] = weights_sha256(model)
        if not improved:
            model = tf.keras.models.load_model(original, compile=False)
            compile_model(model)
        status["selection"] = {
            "criterion": "val_loss", "chosen": "finetuned" if improved else "original_run_03",
            "best_adjusted_epoch": best + 1, "selected_epoch": best + 1 if improved else 0,
            "best_adjusted_validation": observed, "selected_validation": observed if improved else initial,
            "improved_over_original": improved,
            "selected_weights_sha256": weights_sha256(model),
        }
        status["step"] = "selected_before_test"
        write_json(status_path, status)
        save_history(output, history, plt, epoch_seconds)
        if improved:
            keras_path = output / "cropscan_experimental.keras"
            model.save(keras_path)
            status["selected_keras_sha256"] = digest(keras_path)
        else:
            status["selected_keras_sha256"] = original_hash

        test_x, test_y, test_rows = load_split(dataset, rows, "test")
        metrics, test_scores = test_metrics(model, tf, test_x, test_y, config)
        write_json(output / "metricas.json", {"descriptive_test": metrics,
                                             "run_03_reference": base["test_descriptive"],
                                             "selection": status["selection"]})
        write_json(output / "matriz_confusion.json", metrics["matrix"])
        if improved:
            status["step"] = "tflite_export"
            tolerance = config["tflite_max_abs_error"]
            status["tflite"] = export_and_smoke_test(tf, model, output, test_x, test_y, test_rows, tolerance)
            tflite_bytes = (output / "cropscan_experimental.tflite").read_bytes()
            parity = {}
            for split, images, scores in (
                ("validation", val_x, model.predict(batches(tf, val_x, val_y, config), verbose=0)),
                ("test", test_x, test_scores),
            ):
                lite = lite_scores(tflite_bytes, images)
                error = float(np.max(np.abs(lite - scores)))
                changes = int(np.count_nonzero(lite.argmax(axis=1) != scores.argmax(axis=1)))
                if (not np.isfinite(lite).all() or not np.allclose(lite.sum(axis=1), 1, atol=0.001)
                        or error > tolerance or changes):
                    raise ValueError(f"Keras y TFLite no son equivalentes en {split}.")
                parity[split] = {"images": len(images), "max_absolute_error": error, "class_changes": changes}
            status["tflite"]["equivalence"] = parity
        if digest(original) != original_hash:
            raise ValueError("El archivo de la corrida 03 cambió durante el ajuste.")
        status["step"] = "complete"
    except Exception as error:
        status["error"] = {"type": type(error).__name__, "message": str(error)}
        raise
    finally:
        status["total_seconds"] = perf_counter() - started
        write_json(status_path, status)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("original_keras", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    finetune(args.dataset.resolve(), args.original_keras.resolve(), args.output.resolve())
