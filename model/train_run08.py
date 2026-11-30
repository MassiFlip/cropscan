"""Prepare and run the prospective CNN versus MobileNetV3 experiment when field data qualify."""

import argparse
import json
import tempfile
from collections import Counter
from pathlib import Path

from prepare_field_dataset import (
    LABELS, MAX_TEST_UNIT_SHARE, RUN08_MINIMA, SHA, key, load_plan, read_csv, sha,
)

SEED = 42
SIZE = 160
TARGET = 0.85
STRATEGIES = {"cnn": 0.001, "mobilenet_v3_small": 0.0003}
IMAGENET_SHA256 = "002803a73df2ab65425267ee2082d1ec213b6aa9716f19ac1a1ed5361239c5f6"


def digest(path):
    return sha(path.read_bytes())


def write_new(path, result):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")


def inventory(root, path, splits):
    rows = read_csv(path)
    identifiers = {name: {} for name in ("grupo", "parcela", "sesion", "origen", "procedencia")}
    hashes, origins = set(), set()
    for row in rows:
        split, label, hash_value = row["particion"], row["etiqueta"], row["sha256"]
        if (split not in splits or label not in LABELS or not SHA.fullmatch(hash_value)
                or row["estado"] != "verificada" or row["tipo"] != "original" or row["motivos"]
                or row["cohorte"] != ("req02" if split == "test" else "development")
                or not key(row["revisor"]) or not key(row["evidencia"])):
            raise ValueError("El manifiesto contiene una foto ajena al conjunto de originales verificados")
        for field, groups in identifiers.items():
            marker = key(row[field])
            if not marker or groups.setdefault(marker, split) != split:
                raise ValueError(f"Identificador vacío o compartido entre particiones: {field}")
        origin = key(row["origen"])
        if hash_value in hashes or origin in origins:
            raise ValueError("SHA-256 u origen repetido. Conserva una captura canónica de cada muestra")
        hashes.add(hash_value)
        origins.add(origin)
        relative = Path(row["archivo"])
        folder = "reserved_req02" if split == "test" else "development"
        expected = (root / folder / "originals").resolve()
        actual = (root / relative).resolve()
        if (relative.parts[:2] != (folder, "originals") or relative.name != f"{hash_value}{relative.suffix}"
                or relative.suffix not in {".png", ".jpg"} or actual != expected / relative.name
                or not actual.is_relative_to(root.resolve()) or digest(actual) != hash_value):
            raise ValueError("Ruta o SHA-256 incompatible con el manifiesto")
        row["photo"] = actual
    return rows


def coverage(rows, splits):
    result, missing = {}, []
    for split in splits:
        result[split] = {}
        minimum, min_groups = RUN08_MINIMA[split]
        for label in LABELS:
            subset = [row for row in rows if row["particion"] == split and row["etiqueta"] == label]
            groups = len({key(row["grupo"]) for row in subset})
            units = Counter(key(row["parcela"]) for row in subset)
            count = len(subset)
            result[split][label] = {"originals": count, "groups": groups, "units": len(units)}
            if count < minimum or min(groups, len(units)) < min_groups:
                missing.append(f"{split}/{label}: {count}/{minimum} originales, {groups}/{min_groups} grupos")
            if split == "test" and count and max(units.values()) > count * MAX_TEST_UNIT_SHARE:
                missing.append(f"{split}/{label}: una unidad supera el 20 %")
    return result, missing


def seal(root, plan_path, receipt):
    plan = load_plan(plan_path)
    if not plan.get("units_by_split"):
        raise ValueError("El protocolo aún no asigna unidades productivas a las tres particiones")
    report = json.loads((root / "estado_dataset.json").read_text(encoding="utf-8"))
    lock_path = root / "frozen_req02.json"
    if (not report["req02_prueba_reservada"] or not lock_path.is_file() or report["inventario_historico_no_verificado"]
            or not report["historial_run07_verificado"]):
        raise ValueError("Sin reserva de prueba congelada o sin cobertura histórica verificada")
    passed = report["calidad"]["calidad_encuadre_trazabilidad_aprobados"]
    total = report["capturas_sha_distintos"]
    if not total or passed / total < 0.90:
        raise ValueError("Falta documentar al menos 90 % de aprobación de calidad, encuadre y trazabilidad")
    development, reserved = root / "development.csv", root / "req02_frozen.csv"
    dev = inventory(root, development, ("train", "validation"))
    test = inventory(root, reserved, ("test",))
    lock = json.loads(lock_path.read_text(encoding="utf-8"))
    protocol_sha = digest(plan_path)
    if (lock["protocol_sha256"] != protocol_sha or set(lock["members"]) != {row["sha256"] for row in test}):
        raise ValueError("La reserva no coincide con el bloqueo y protocolo aprobados")
    for field in ("sha256", "grupo", "parcela", "sesion", "origen", "procedencia"):
        if {key(row[field]) for row in dev} & {key(row[field]) for row in test}:
            raise ValueError(f"Cruce de desarrollo con la reserva: {field}")
    planned = {split: set(map(key, units)) for split, units in plan["units_by_split"].items()}
    eligible = [row for row in dev + test if key(row["parcela"]) not in planned[row["particion"]]]
    if eligible:
        raise ValueError("Las unidades productivas no coinciden con el protocolo")
    counts, blockers = coverage(dev + test, RUN08_MINIMA)
    if blockers:
        raise ValueError("; ".join(blockers))
    for label in LABELS:
        if (counts["test"][label]["originals"] < plan["min_originals"][label]
                or counts["test"][label]["groups"] < plan["min_independent_groups"][label]):
            raise ValueError("La reserva queda por debajo de los mínimos del protocolo aprobado")
    write_new(receipt, {"schema": 1, "coverage": counts, "quality_coverage": passed / total,
                        "development_sha256": digest(development), "protocol_sha256": protocol_sha,
                        "reserved_sha256": digest(reserved), "lock_sha256": digest(lock_path)})


def preflight(root, receipt):
    path = root / "development.csv"
    rows = inventory(root, path, ("train", "validation"))
    counts, blockers = coverage(rows, ("train", "validation"))
    if not receipt or not receipt.is_file():
        blockers.append("falta el acta agregada del custodio para la reserva prospectiva")
    else:
        evidence = json.loads(receipt.read_text(encoding="utf-8"))
        if (evidence["schema"] != 1 or evidence["development_sha256"] != digest(path)
                or any(evidence["coverage"][split] != counts[split] for split in counts)
                or not 0.90 <= evidence["quality_coverage"] <= 1
                or any(not SHA.fullmatch(evidence[name]) for name in (
                    "reserved_sha256", "lock_sha256", "protocol_sha256"))
                or any(evidence["coverage"]["test"][label]["originals"] < RUN08_MINIMA["test"][0]
                       or min(evidence["coverage"]["test"][label][key_name] for key_name in ("groups", "units"))
                       < RUN08_MINIMA["test"][1] for label in LABELS)):
            blockers.append("el acta no corresponde al manifiesto de desarrollo y la reserva requerida")
    return rows, counts, blockers


def build_model(tf, strategy, weights=None):
    if strategy == "cnn":
        from train import build_model as cnn

        return cnn(16)
    layers = tf.keras.layers
    base = tf.keras.applications.MobileNetV3Small(input_shape=(SIZE, SIZE, 3), include_top=False,
                                                   include_preprocessing=True, weights=None)
    if weights is not None:
        base.load_weights(str(weights))
    base.trainable = False
    inputs = layers.Input(shape=(SIZE, SIZE, 3), dtype="float32", name="rgb")
    features = layers.GlobalAveragePooling2D()(base(inputs, training=False))
    outputs = layers.Dense(2, activation="softmax")(layers.Dropout(0.25)(features))
    return tf.keras.Model(inputs, outputs)


def arrays(rows):
    import numpy as np
    from run_07 import photo

    return (np.stack([photo(row["photo"], srgb=True, composite=True) for row in rows]).astype(np.float32),
            np.array([LABELS.index(row["etiqueta"]) for row in rows], dtype=np.int32))


def group_weights(rows):
    import numpy as np

    sizes = Counter((row["etiqueta"], row["grupo"]) for row in rows)
    groups = Counter(label for label, _ in sizes)
    return np.array([len(rows) / (2 * groups[row["etiqueta"]] * sizes[row["etiqueta"], row["grupo"]])
                     for row in rows], dtype=np.float32)


def measure(labels, score, threshold):
    import numpy as np

    predicted = score >= threshold
    matrix = np.zeros((2, 2), dtype=int)
    np.add.at(matrix, (labels, predicted.astype(int)), 1)
    correct, actual, positive = matrix.diagonal(), matrix.sum(axis=1), matrix.sum(axis=0)
    f1 = [float(2 * correct[i] / (actual[i] + positive[i])) if actual[i] + positive[i] else None
          for i in range(2)]
    return {"threshold": float(threshold), "matrix": matrix.tolist(), "accuracy": float(correct.sum() / len(labels)),
            "macro_f1": sum(f1) / 2 if all(value is not None for value in f1) else None,
            "fp": int(matrix[0, 1]), "fn": int(matrix[1, 0]), "predicted": positive.tolist(),
            "by_class": {label: {"precision": float(correct[i] / positive[i]) if positive[i] else None,
                                "recall": float(correct[i] / actual[i]) if actual[i] else None,
                                "f1": f1[i], "support": int(actual[i])} for i, label in enumerate(LABELS)}}


def eligible_threshold(labels, score):
    import numpy as np

    # Cutoffs between adjacent scores avoid selecting a point exactly on a validation score.
    unique = np.unique(np.asarray(score, dtype=np.float64))
    candidates = [measure(labels, score, (lower + upper) / 2) for lower, upper in zip(unique, unique[1:])]
    feasible = [item for item in candidates if all(item["predicted"])
                and item["by_class"][LABELS[1]]["recall"] >= TARGET and item["macro_f1"] >= TARGET]
    return max(feasible, key=selection_key) if feasible else None


def selection_key(item):
    return -item["fp"], item["macro_f1"], item["by_class"][LABELS[1]]["recall"], item["threshold"]


def fit(tf, strategy, weights, train, validation):
    x, y = arrays(train)
    vx, vy = arrays(validation)
    tf.keras.backend.clear_session()
    tf.keras.utils.set_random_seed(SEED)
    model = build_model(tf, strategy, weights if strategy != "cnn" else None)
    layers = tf.keras.layers
    augment = tf.keras.Sequential([layers.RandomFlip("horizontal", seed=SEED),
                                  layers.RandomRotation(0.025, seed=SEED + 1),
                                  layers.RandomContrast(0.08, seed=SEED + 2)])
    stream = tf.data.Dataset.from_tensor_slices((x, y, group_weights(train)))
    stream = stream.shuffle(len(train), seed=SEED).batch(16).map(
        lambda images, labels, weight: (augment(images, training=True), labels, weight))
    validation_set = tf.data.Dataset.from_tensor_slices((vx, vy, group_weights(validation))).batch(16)
    model.compile(optimizer=tf.keras.optimizers.Adam(STRATEGIES[strategy]),
                  loss="sparse_categorical_crossentropy", metrics=["accuracy"])
    history = model.fit(stream, validation_data=validation_set, epochs=20, callbacks=[
        tf.keras.callbacks.EarlyStopping(monitor="val_loss", patience=4, restore_best_weights=True)
    ])
    return model, history.history, vx, vy


def verify_lite(tf, model, images, threshold):
    import numpy as np
    from train import lite_scores

    with tempfile.TemporaryDirectory() as temporary:
        model.export(temporary, input_signature=[tf.TensorSpec((1, SIZE, SIZE, 3), tf.float32, name="rgb")])
        converter = tf.lite.TFLiteConverter.from_saved_model(temporary)
        converter.target_spec.supported_ops = [tf.lite.OpsSet.TFLITE_BUILTINS]
        data = converter.convert()
    interpreter = tf.lite.Interpreter(model_content=data)
    interpreter.allocate_tensors()
    for tensors, shape in ((interpreter.get_input_details(), (1, SIZE, SIZE, 3)),
                           (interpreter.get_output_details(), (1, 2))):
        if len(tensors) != 1 or tuple(tensors[0]["shape"]) != shape or tensors[0]["dtype"] != np.float32:
            raise ValueError("Contrato Android incompatible")
    keras = model.predict(images, batch_size=16, verbose=0)
    lite = lite_scores(data, images)
    delta = float(np.max(np.abs(keras - lite)))
    if (not np.all(np.isfinite(lite)) or not np.allclose(lite.sum(axis=1), 1, atol=1e-5) or delta > 1e-4
            or (threshold is not None and np.any(
                (keras[:, 1].astype("float64") >= threshold) != (lite[:, 1].astype("float64") >= threshold)))):
        raise ValueError("Fallo de paridad Keras y LiteRT")
    return data, delta


def run(args, rows):
    import tensorflow as tf

    weights_sha = digest(args.weights)
    if weights_sha != IMAGENET_SHA256:
        raise ValueError("Los pesos ImageNet locales no coinciden con su SHA-256 registrado")
    args.out.mkdir(parents=True, exist_ok=False)
    tf.config.experimental.enable_op_determinism()
    train = [row for row in rows if row["particion"] == "train"]
    validation = [row for row in rows if row["particion"] == "validation"]
    results, feasible = {}, {}
    for strategy in STRATEGIES:
        model, history, x, labels = fit(tf, strategy, args.weights, train, validation)
        validation_scores = model.predict(x, batch_size=16, verbose=0)[:, 1].astype("float64")
        if not all(0 <= score <= 1 for score in validation_scores):
            raise ValueError("Las puntuaciones de validación no son probabilidades softmax válidas")
        selected = eligible_threshold(labels, validation_scores)
        results[strategy] = {"history": history, "validation_at_0_5": measure(labels, validation_scores, 0.5),
                             "validation_selected": selected}
        if selected:
            model.save(args.out / f"{strategy}.keras")
            feasible[strategy] = selected
    write_new(args.out / "desarrollo.json", {"seed": SEED, "learning_rates": STRATEGIES,
              "receipt_sha256": digest(args.receipt), "imagenet_weights_sha256": weights_sha,
              "tensorflow": tf.__version__, "keras": tf.keras.__version__, "results": results})
    if not feasible:
        print("Sin candidato admisible según validación. La prueba queda cerrada.")
        return
    chosen = max(feasible, key=lambda strategy: selection_key(feasible[strategy]))
    keras = args.out / f"{chosen}.keras"
    threshold = feasible[chosen]["threshold"]
    lite, delta = verify_lite(tf, tf.keras.models.load_model(keras, compile=False), x, threshold)
    (args.out / "candidato.tflite").write_bytes(lite)
    write_new(args.out / "candidato_congelado.json", {"model": chosen, "keras_sha256": digest(keras),
              "tflite_sha256": sha(lite), "receipt_sha256": digest(args.receipt), "threshold": threshold,
              "max_lite_delta": delta, "class_order": LABELS, "input": [1, SIZE, SIZE, 3],
              "output": [1, 2], "dtype": "float32", "input_range": [0, 255]})


def grouped_intervals(rows, labels, scores, threshold):
    import numpy as np

    groups = {}
    for i, row in enumerate(rows):
        groups.setdefault(key(row["grupo"]), []).append(i)
    members = [np.array(indices) for indices in groups.values()]
    rng = np.random.default_rng(SEED)
    results = []
    for _ in range(2000):
        indices = np.concatenate([members[i] for i in rng.integers(len(members), size=len(members))])
        if len(np.unique(labels[indices])) == len(LABELS):
            result = measure(labels[indices], scores[indices], threshold)
            results.append((result["by_class"][LABELS[1]]["recall"], result["macro_f1"]))
    if len(results) < 1900:
        raise ValueError("Demasiadas réplicas sin ambas clases en el intervalo por unidad")
    recall, f1 = np.percentile(results, [2.5, 97.5], axis=0).T.tolist()
    return {"units": len({key(row["parcela"]) for row in rows}), "groups": len(members),
            "valid_replicates": len(results), "recall_scale_95": recall,
            "macro_f1_95": f1}


def evaluate(root, receipt, candidate):
    output = root / "resultado_req02.json"
    if output.exists():
        raise ValueError("El resultado de la evaluación ya existe")
    selection_path = candidate / "candidato_congelado.json"
    selection = json.loads(selection_path.read_text(encoding="utf-8"))
    evidence = json.loads(receipt.read_text(encoding="utf-8"))
    test = root / "req02_frozen.csv"
    lock = root / "frozen_req02.json"
    lite = candidate / "candidato.tflite"
    if (selection["receipt_sha256"] != digest(receipt) or evidence["reserved_sha256"] != digest(test)
            or evidence["lock_sha256"] != digest(lock) or selection["tflite_sha256"] != digest(lite)
            or tuple(selection["class_order"]) != LABELS or not 0 < selection["threshold"] < 1):
        raise ValueError("Cambió el acta, la prueba reservada o el contrato del candidato congelado")
    rows = inventory(root, test, ("test",))
    counts, blockers = coverage(rows, ("test",))
    if blockers or counts["test"] != evidence["coverage"]["test"]:
        raise ValueError("La reserva no coincide con la cobertura aprobada")
    import numpy as np
    from train import lite_scores

    images, labels = arrays(rows)
    raw = lite_scores(lite.read_bytes(), images)
    if raw.shape != (len(rows), 2) or not np.all(np.isfinite(raw)) or not np.allclose(raw.sum(1), 1, atol=1e-5):
        raise ValueError("El TFLite congelado produjo puntuaciones incompatibles")
    scores = raw[:, 1].astype("float64")
    threshold = selection["threshold"]
    result = measure(labels, scores, threshold)
    write_new(output, {"selection_sha256": digest(selection_path), "test_manifest_sha256": digest(test),
                      "metrics": result, "intervals_by_group": grouped_intervals(rows, labels, scores, threshold),
                      "point_targets_met": (result["by_class"][LABELS[1]]["recall"] >= TARGET
                                            and result["macro_f1"] >= TARGET)})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path, help="Directorio de desarrollo o custodia")
    parser.add_argument("--receipt", type=Path, help="Acta agregada de custodia")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--seal", type=Path, metavar="PROTOCOL", help="Verifica la reserva y emite el acta")
    mode.add_argument("--train", action="store_true", help="Autoriza los dos ajustes, tras los controles")
    mode.add_argument("--evaluate", type=Path, metavar="CANDIDATE", help="Custodia evalúa el candidato congelado")
    parser.add_argument("--weights", type=Path, help="Pesos ImageNet locales para MobileNetV3Small sin clasificador")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    try:
        if args.seal:
            if not args.receipt:
                parser.error("--seal requiere --receipt con un destino nuevo")
            seal(args.data, args.seal, args.receipt)
            return
        if args.evaluate:
            if not args.receipt:
                parser.error("--evaluate requiere --receipt")
            evaluate(args.data, args.receipt, args.evaluate)
            return
        rows, counts, blockers = preflight(args.data, args.receipt)
        print(json.dumps({"development": counts, "blockers": blockers}, ensure_ascii=False, indent=2))
        if blockers:
            parser.exit(2, "Corrida 08 bloqueada por datos o por falta de acta de custodia.\n")
        if args.train:
            if not args.weights or not args.out:
                parser.error("--train requiere --weights y --out")
            run(args, rows)
    except (KeyError, TypeError, ValueError, OSError) as error:
        parser.exit(1, f"Operación detenida: {error}\n")


if __name__ == "__main__":
    main()
