"""Summarize the frozen experiment without opening its historical images."""
import argparse
from collections import defaultdict
import json
import math
import os
from pathlib import Path

import numpy as np

from prepare_experimental_dataset import digest, read_rows
from run_07 import SPLITS, data_inventory, fit, identifier, load, save_json, scores, threshold_on_validation


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def describe(values):
    return {"min": float(np.min(values)), "median": float(np.median(values)), "max": float(np.max(values))}


def audit(snapshot, output):
    predictions = read_rows(output / "predicciones_historicas.csv")
    manifest = read_rows(snapshot / "datasets/experimental_900/manifest.csv")
    paths = {row["archivo"]: identifier(row["sha256"]) for row in manifest if row["particion"] == "test"}
    backgrounds = read_rows(snapshot / "model/experiments/cnn_900_error_analysis/revision_fondos.csv")
    labels = {paths[row["archivo"]]: row["fondo"] for row in backgrounds}
    healthy = [row for row in predictions if row["real"] == "no_visible_signs"]
    assert len(healthy) == len(labels) == 85 and {row["id"] for row in healthy} == set(labels)
    totals = defaultdict(list)
    for row in healthy:
        totals[labels[row["id"]]].append(row)
    by_background = [{
        "fondo": group, "total": len(items),
        "fp05": sum(row["clase_cnn05"] == "possible_scale" for row in items),
        "fp07": sum(row["clase_cnn07"] == "possible_scale" for row in items),
        "mediana_p05": float(np.median([float(row["p_queresa_cnn05"]) for row in items])),
    } for group, items in sorted(totals.items())]
    prior_fp = [float(row["p_queresa_cnn05"]) for row in healthy if row["clase_cnn05"] == "possible_scale"]
    audits = read(output / "auditoria_preprocesamiento.json")
    changes = {}
    for model, item in audits.items():
        # These are input perturbations, not labels or a simulation of Android's decoder.
        changes[model] = {
            policy: {"variacion_absoluta": describe(np.abs(deltas)),
                     "por_origen": {group: describe(np.abs([delta for delta, row in zip(deltas, item["metadata"])
                                                              if row["grupo"] == group]))
                                    for group in sorted({row["grupo"] for row in item["metadata"]})}}
            for policy, deltas in item["cambios_p1"].items()
        }
    z, n, p = 1.959963984540054, 80, 75 / 80
    lower = (p + z * z / (2 * n) - z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / (1 + z * z / n)
    summary = {
        "fondo_test_archivado": by_background,
        "falsos_positivos_05": {"p1": describe(prior_fp), "p1_mayor_o_igual_0_99": sum(p >= .99 for p in prior_fp)},
        "puntuaciones_historicas": {name: describe([float(row[name]) for row in predictions])
                                   for name in ("p_queresa_cnn05", "p_queresa_cnn07")},
        "perturbaciones_validacion_principal": changes,
        "ejemplo_intervalo_recall": {"aciertos": 75, "positivos_independientes": n, "wilson_inferior_95": lower},
    }
    save_json(output / "diagnostico_fondos.json", summary)
    print(json.dumps(summary, indent=2, ensure_ascii=False))


def repeat_validation(snapshot, output):
    os.environ.setdefault("TF_ENABLE_ONEDNN_OPTS", "0")
    import tensorflow as tf

    tf.config.set_visible_devices([], "GPU")
    tf.config.threading.set_inter_op_parallelism_threads(2)
    tf.config.threading.set_intra_op_parallelism_threads(4)
    tf.config.experimental.enable_op_determinism()
    frozen = read(output / "seleccion_congelada.json")
    original = output / "cropscan_run07_candidato.keras"
    assert digest(original) == frozen["sha256_keras"]
    samples, _, previous, original_status, _, _ = data_inventory(snapshot)
    for filename, expected in (("cropscan_experimental.keras", original_status["keras_sha256"]),
                               ("cropscan_experimental.tflite", original_status["tflite"]["sha256"])):
        assert digest(previous / filename) == expected
    train_groups, val_groups = SPLITS["principal"]
    train = [s for s in samples if s.group in train_groups]
    val = [s for s in samples if s.group in val_groups]
    xt, yt = load(train)
    xv, yv = load(val)
    replay, epoch, curve = fit(tf, frozen["configuracion"], xt, yt, train, xv, yv)
    original_model = tf.keras.models.load_model(original, compile=False)
    weight_match = all(np.array_equal(a, b) for a, b in zip(replay.get_weights(), original_model.get_weights(), strict=True))
    delta = float(np.abs(scores(replay, xv) - scores(original_model, xv)).max())
    cut = threshold_on_validation(yv, scores(replay, xv))
    previous_result = read(output / "validacion.json")["principal"]["tratamientos"][frozen["configuracion"]]
    assert weight_match and delta <= 1e-7 and cut == frozen["umbral_cnn07"]
    assert (epoch, len(curve)) == (previous_result["best_epoch"], previous_result["epochs_completed"])
    measures = {"peso_identico": weight_match, "diferencia_maxima_validacion": delta, "umbral_identico": True,
                "epoca_seleccionada": epoch, "epocas_ejecutadas": len(curve),
                "cnn05_hashes_verificados": True, "imagenes_de_test_reabiertas": False}
    save_json(output / "reproducibilidad.json", measures)
    print(json.dumps(measures, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--repeat-validation", action="store_true")
    arguments = parser.parse_args()
    if arguments.repeat_validation:
        repeat_validation(arguments.snapshot, arguments.output)
    else:
        audit(arguments.snapshot, arguments.output)
