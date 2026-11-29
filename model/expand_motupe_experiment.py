"""Run the originals-only Motupe expansion with group-held exploratory validation."""

import argparse
import csv
import json
import os
import platform
import shutil
from collections import Counter
from pathlib import Path
from time import perf_counter

import numpy as np
from PIL import Image

from finetune_experimental import test_metrics, weights_sha256
from optimize_experimental import dense_labels
from prepare_experimental_dataset import digest, read_rows
from train import LABELS, lite_scores
from train_experimental import batches, export_and_smoke_test, load_split, save_history, write_json


MOTUPE = (18, 19, 20, 21, 24)
RUNGWE = (1, 1201, 1405, 1507, 500, 806)
FIELDS = ("archivo", "particion", "clase", "etiqueta", "grupo_origen", "id_origen",
          "fuente", "licencia", "sha256", "procedencia", "exposicion_run05")


def stage_dataset(history, research, intake, output):
    rows = []
    old = read_rows(history / "manifest.csv")
    references = read_rows(research / "investigacion/manifest.csv")
    catalog = Path(__file__).resolve().parent / "dataset-queresa"
    chapingo = {r["sha256"]: r for r in read_rows(catalog / "fuente-chapingo.csv")}
    previous_positive = {r["sha256"]: r for r in references if r["uso"] == "referencia_histórica"}
    by_name = {r["archivo"]: r for r in references}
    rungwe = {Path(r["archivo"]).name: r for r in read_rows(intake / "manifest.csv")
              if r["grupo_origen"] == "zenodo_22645784_sin_unidades"}
    casma_group = next(row["grupo_origen"] for row in old
                       if row["tipo"] == "original" and row["archivo_original"] == "con_queresa/uns_anexo1_C.jpg")
    protocol = {
        "chapingo_lote_estudio": "train", casma_group: "train",
        "unprg_motupe": "train", "queensland_archivo": "validation",
        "zenodo_22645784_sin_unidades": "validation",
    }
    seen = set()

    def include(source_path, metadata, description, exposure):
        sha = metadata["sha256"]
        if sha in seen or digest(source_path) != sha:
            raise ValueError(f"Original repetido o alterado: {source_path}")
        seen.add(sha)
        split = protocol[metadata["grupo_origen"]]
        label = metadata["clase"]
        relative = f"{split}/{label}/{source_path.name}"
        target = output / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        with Image.open(source_path) as image:
            image.load()
        shutil.copyfile(source_path, target)
        if digest(target) != sha:
            raise ValueError(f"Error al copiar {source_path}")
        rows.append({"archivo": relative, "particion": split, "clase": label,
                     "etiqueta": "no_visible_signs" if label == "sanas" else "possible_scale",
                     "grupo_origen": metadata["grupo_origen"], "sha256": sha, "id_origen": metadata["id_origen"],
                     "fuente": metadata["fuente"], "licencia": metadata["licencia"],
                     "procedencia": description, "exposicion_run05": exposure})

    for row in old:
        if row["tipo"] != "original" or row["grupo_origen"] not in protocol:
            continue
        source = history / row["archivo"]
        if row["clase"] == "sanas":
            ref = chapingo[row["sha256"]]
            if row["etiqueta_fuente"] != "Healthy" or ref["etiqueta_fuente"] != "Healthy":
                raise ValueError("La etiqueta saneada de Chapingo no coincide.")
            include(source, dict(row, id_origen=ref["original"], licencia=ref["licencia"]),
                    "Fruto Healthy de Chapingo, México", row["particion"])
        elif row["sha256"] in previous_positive:
            ref = previous_positive[row["sha256"]]
            if ref["especie"] != "Hemiberlesia lataniae" or ref["hospedero"] != "Persea americana":
                raise ValueError("Etiqueta positiva histórica incompatible.")
            include(source, dict(row, id_origen=ref["id_origen"], licencia=ref["licencia"]),
                    "Fruto con Hemiberlesia lataniae documentada", row["particion"])
    for number in MOTUPE:
        ref = by_name[f"unprg_motupe_foto{number}.jpeg"]
        if (ref["grupo_origen"] != "unprg_motupe" or ref["especie"] != "Hemiberlesia lataniae"
                or ref["hospedero"] != "Persea americana" or ref["clase_modelo"] != "possible_scale"
                or not ref["licencia"].startswith("CC BY-SA 4.0")):
            raise ValueError(f"Evidencia de Motupe incompleta: {number}")
        include(research / "investigacion" / ref["archivo"], dict(ref, clase="con_queresa"),
                "Hoja con Hemiberlesia lataniae en campo" if number != 24 else "Hoja documentada en laboratorio",
                "sin uso previo de este archivo")
    for number in RUNGWE:
        ref = rungwe[f"HEALTHY_{number}.png"]
        if (ref["etiqueta_fuente"] != "HEALTHY" or ref["hospedero"] != "Persea americana"
                or ref["licencia"] != "CC BY 4.0"):
            raise ValueError(f"Evidencia de Rungwe incompleta: {number}")
        include(intake / ref["archivo"], dict(ref, clase="sanas"),
                "Hoja Healthy revisada visualmente, fondo recortado, Tanzania", "sin uso previo")
    totals = Counter((r["particion"], r["clase"]) for r in rows)
    if totals != {("train", "sanas"): 252, ("train", "con_queresa"): 7,
                  ("validation", "sanas"): 6, ("validation", "con_queresa"): 1}:
        raise ValueError(f"El inventario difiere del protocolo: {totals}")
    if {r["particion"] for r in rows if r["grupo_origen"] == "unprg_motupe"} != {"train"}:
        raise ValueError("El grupo Motupe quedó repartido.")
    with (output / "manifest.csv").open("x", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    return rows, protocol


def weights(labels):
    return (len(labels) / (len(LABELS) * np.bincount(labels))).astype(np.float32)


def run(history, research, intake, prior, dataset, output):
    start = perf_counter()
    os.environ.setdefault("TF_ENABLE_ONEDNN_OPTS", "0")
    import matplotlib
    import tensorflow as tf

    matplotlib.use("Agg")
    from matplotlib import pyplot as plt

    previous = json.loads((prior / "status.json").read_text(encoding="utf-8"))
    previous_model = prior / "cropscan_experimental.keras"
    original_sha = digest(previous_model)
    if previous["step"] != "complete" or original_sha != previous["keras_sha256"]:
        raise ValueError("El checkpoint original difiere de la corrida 05.")
    if digest(history / "manifest.csv") != previous["data"]["manifest_sha256"]:
        raise ValueError("El manifiesto histórico difiere del utilizado en la corrida 05.")
    cfg = previous["config"]
    tf.config.set_visible_devices([], "GPU")
    tf.config.threading.set_inter_op_parallelism_threads(cfg["inter_op_threads"])
    tf.config.threading.set_intra_op_parallelism_threads(cfg["intra_op_threads"])
    tf.keras.utils.set_random_seed(cfg["seed"])
    tf.config.experimental.enable_op_determinism()
    if (output / "status.json").exists():
        raise FileExistsError("Usa un directorio nuevo para el experimento.")
    output.mkdir(parents=True, exist_ok=True)
    status_path = output / "status.json"
    status = {"step": "stage_dataset", "original_keras_sha256": original_sha, "config": cfg,
              "independent_test": False, "historical_test_evaluated": False,
              "environment": {"python": platform.python_version(), "tensorflow": tf.__version__,
                              "keras": tf.keras.__version__, "numpy": np.__version__,
                              "matplotlib": matplotlib.__version__, "device": "CPU"}}
    try:
        rows, groups = stage_dataset(history, research, intake, dataset)
        shutil.copyfile(dataset / "manifest.csv", output / "inventario_originales.csv")
        status.update(groups=groups, data_sha256=digest(dataset / "manifest.csv"), generated_augmentations=0)
        train_x, train_y, _ = load_split(dataset, rows, "train")
        val_x, val_y, val_rows = load_split(dataset, rows, "validation")
        train_weights, val_weights = weights(train_y), weights(val_y)
        status["weights"] = {"train": train_weights.tolist(), "validation": val_weights.tolist()}
        model = tf.keras.models.load_model(previous_model, compile=False)
        baseline = tf.keras.models.load_model(previous_model, compile=False)
        if weights_sha256(model) != previous["selection"]["selected_weights_sha256"]:
            raise ValueError("Pesos distintos de la corrida 05.")
        model.compile(optimizer=tf.keras.optimizers.Adam(cfg["learning_rate"]),
                      loss="categorical_crossentropy", metrics=["categorical_accuracy"])
        val_raw = batches(tf, val_x, val_y, cfg)
        # Supplying weights by mapping preserves validation order and avoids training-style shuffling.
        val = dense_labels(tf, val_raw.map(lambda x, y: (x, y, tf.gather(val_weights, y))))
        initial = model.evaluate(val, return_dict=True, verbose=0)["loss"]
        train = dense_labels(tf, batches(tf, train_x, train_y, cfg, weights=train_weights), cfg["label_smoothing"])
        status.update(step="training", initial_balanced_validation_loss=float(initial))
        write_json(status_path, status)
        print(f"Validación inicial balanceada: {initial:.8f}", flush=True)
        epoch_start = 0.0
        epoch_times = []

        def begin(epoch, logs=None):
            nonlocal epoch_start
            epoch_start = perf_counter()

        def end(epoch, logs=None):
            epoch_times.append(perf_counter() - epoch_start)

        clock = tf.keras.callbacks.LambdaCallback(on_epoch_begin=begin, on_epoch_end=end)
        stop = tf.keras.callbacks.EarlyStopping(monitor="val_loss", mode="min",
                                               patience=cfg["patience"], restore_best_weights=True)
        history_values = model.fit(train, validation_data=val, epochs=cfg["epochs"],
                                   callbacks=[clock, stop], verbose=2).history
        best = int(np.argmin(history_values["val_loss"]))
        restored = model.evaluate(val, return_dict=True, verbose=0)["loss"]
        if not np.isclose(restored, history_values["val_loss"][best], atol=1e-6):
            raise ValueError("El checkpoint restaurado no reproduce la pérdida seleccionada.")
        history_values["accuracy"] = history_values["categorical_accuracy"]
        history_values["val_accuracy"] = history_values["val_categorical_accuracy"]
        save_history(output, history_values, plt, epoch_times)

        baseline.compile(loss="sparse_categorical_crossentropy", metrics=["accuracy"])
        model.compile(loss="sparse_categorical_crossentropy", metrics=["accuracy"])
        old, old_scores = test_metrics(baseline, tf, val_x, val_y, cfg)
        new, new_scores = test_metrics(model, tf, val_x, val_y, cfg)
        selected = restored < initial and all(
            new["per_class"][key]["recall"] >= old["per_class"][key]["recall"] for key in LABELS)
        status.update(step="evaluated", epochs_completed=len(epoch_times), best_epoch=best + 1,
                      best_balanced_validation_loss=float(restored), candidate_selected=bool(selected),
                      candidate_weights_sha256=weights_sha256(model))
        write_json(output / "metricas.json", {"split": "validation_exploratory", "independent": False,
                                             "run05": old, "run06_best_checkpoint": new,
                                             "candidate_selected": bool(selected)})
        with (output / "predicciones_validacion.csv").open("x", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(("archivo", "clase", "grupo", "run05_posible_queresa", "run06_posible_queresa"))
            writer.writerows((row["archivo"], row["clase"], row["grupo_origen"], float(a[1]), float(b[1]))
                             for row, a, b in zip(val_rows, old_scores, new_scores, strict=True))
        stem = "cropscan_experimental" if selected else "checkpoint_no_seleccionado"
        target = output / f"{stem}.keras"
        model.save(target)
        status["keras_sha256"] = digest(target)
        status["tflite"] = export_and_smoke_test(tf, model, output, val_x, val_y, val_rows,
                                                cfg["tflite_max_abs_error"])
        lite_path = output / "cropscan_experimental.tflite"
        lite = lite_scores(lite_path.read_bytes(), val_x)
        error = float(np.max(np.abs(lite - new_scores)))
        differences = int(np.count_nonzero(lite.argmax(axis=1) != new_scores.argmax(axis=1)))
        if (not np.isfinite(lite).all() or not np.allclose(lite.sum(axis=1), 1, atol=0.001)
                or error > cfg["tflite_max_abs_error"] or differences):
            raise ValueError("Keras y TFLite difieren en la validación exploratoria.")
        if not selected:
            lite_path.rename(output / f"{stem}.tflite")
        status["archived_checkpoint"] = {"keras": target.name, "tflite": f"{stem}.tflite",
                                         "candidate_selected": bool(selected)}
        status["tflite"]["exploratory_equivalence"] = {"images": len(lite), "class_changes": differences,
                                                      "max_absolute_error": error}
        if digest(previous_model) != original_sha:
            raise ValueError("Cambió el modelo de la corrida 05.")
        status["step"] = "complete"
    except Exception as error:
        status["error"] = {"type": type(error).__name__, "message": str(error)}
        raise
    finally:
        status["total_seconds"] = perf_counter() - start
        write_json(status_path, status)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("history", "research", "intake", "prior", "dataset", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    run(args.history, args.research, args.intake, args.prior, args.dataset, args.output)
