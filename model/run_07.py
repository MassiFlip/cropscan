"""Run the predeclared CropScan experiment using only verified private inputs."""

import argparse
from collections import Counter
from dataclasses import dataclass
import hashlib
import io
import json
import os
from pathlib import Path
import platform
from time import perf_counter

import numpy as np
from PIL import Image, ImageCms, ImageEnhance, ImageOps, __version__ as pillow_version

from prepare_experimental_dataset import digest, read_rows, write_rows
from train import LABELS, SIZE, build_model


SEED = 42
MAX_EPOCHS = 15
PATIENCE = 4
LABEL_NAMES = tuple(LABELS)
HISTORICAL_LABELS = {"sanas": 0, "con_queresa": 1}
RUNGWE_NAMES = {f"HEALTHY_{n}.png" for n in (1, 1201, 1405, 1507, 500, 806)}
TRIALS = {
    "originales": (1e-3, 0.0, 0.0, False, False),
    "aumento_7e4": (7e-4, 1e-4, 0.04, True, False),
    "aumento_3e4": (3e-4, 1e-4, 0.04, True, False),
    "periferia_7e4": (7e-4, 1e-4, 0.04, True, True),
}
SPLITS = {
    "principal": ({"chapingo", "casma"}, {"rungwe", "queensland"}),
    "invertida": ({"rungwe", "queensland"}, {"chapingo", "casma"}),
}


@dataclass(frozen=True)
class Sample:
    identifier: str
    path: Path
    sha256: str
    label: int
    group: str


def save_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def photo(path, *, srgb=False, composite=False):
    with Image.open(path) as source:
        upright = ImageOps.exif_transpose(source)
        rgb = upright.convert("RGB")
        if srgb and source.info.get("icc_profile"):
            profile = ImageCms.ImageCmsProfile(io.BytesIO(source.info["icc_profile"]))
            rgb = ImageCms.profileToProfile(rgb, profile, ImageCms.createProfile("sRGB"), outputMode="RGB")
        if composite and "A" in upright.getbands():
            rgb = Image.composite(rgb, Image.new("RGB", upright.size), upright.getchannel("A"))
        return np.asarray(rgb.resize((SIZE, SIZE), Image.Resampling.BILINEAR))


def load(samples):
    for sample in samples:
        if digest(sample.path) != sample.sha256:
            raise ValueError(f"SHA-256 inesperado en {sample.identifier}")
    return np.stack([photo(sample.path) for sample in samples]), np.array([sample.label for sample in samples])


def identifier(sha256):
    return f"sha256:{sha256[:16]}"


def data_inventory(root):
    history = root / "datasets/experimental_900"
    experiment = root / "model/experiments/cnn_900_optimizacion_run_05"
    research = root / ".tooling/dataset-queresa-investigacion-v2/investigacion"
    intake = root / ".tooling/dataset-binario-curado"
    catalogue = root / "model/dataset-queresa"
    inputs = (history / "manifest.csv", catalogue / "fuente-chapingo.csv", research / "manifest.csv",
              intake / "manifest.csv")
    previous = json.loads((experiment / "status.json").read_text(encoding="utf-8"))
    if digest(inputs[0]) != previous["data"]["manifest_sha256"]:
        raise ValueError("El manifiesto no coincide con la corrida 05")
    history_rows, chapingo_rows, research_rows, intake_rows = (read_rows(item) for item in inputs)
    chapingo = {entry["sha256"]: entry for entry in chapingo_rows}
    samples = []
    for row in history_rows:
        if (row["tipo"], row["particion"], row["grupo_origen"]) == ("original", "train", "chapingo_lote_estudio"):
            sha = row["sha256"]
            if row["clase"] != "sanas" or chapingo[sha]["etiqueta_fuente"] != "Healthy":
                raise ValueError("La etiqueta de Chapingo difiere del catálogo")
            samples.append(Sample(identifier(sha), history / row["archivo"], sha, 0, "chapingo"))
    for row in intake_rows:
        if Path(row["archivo"]).name in RUNGWE_NAMES:
            if (row["grupo_origen"], row["etiqueta_fuente"], row["hospedero"]) != (
                "zenodo_22645784_sin_unidades", "HEALTHY", "Persea americana"
            ):
                raise ValueError("Etiqueta de hoja auxiliar distinta del protocolo")
            sha = row["sha256"]
            samples.append(Sample(identifier(sha), intake / row["archivo"], sha, 0, "rungwe"))
    historical_hashes = {row["sha256"] for row in history_rows if row["tipo"] == "original"}
    positive_paths = {"uns_anexo1_C.jpg": "casma", "queensland_figura9_1968.png": "queensland"}
    for row in research_rows:
        name = row["archivo"]
        if name in positive_paths:
            sha = row["sha256"]
            if (row["clase_modelo"], row["hospedero"], row["especie"], row["particion_historica"]) != (
                "possible_scale", "Persea americana", "Hemiberlesia lataniae", "train"
            ) or sha not in historical_hashes:
                raise ValueError("Positiva sin respaldo de etiqueta o con exposición inesperada")
            samples.append(Sample(identifier(sha), research / name, sha, 1, positive_paths[name]))
    counts = Counter((s.group, s.label) for s in samples)
    if counts != {("chapingo", 0): 252, ("rungwe", 0): 6, ("casma", 1): 1, ("queensland", 1): 1}:
        raise ValueError("El inventario difiere del protocolo fijado")
    test_rows = [row for row in history_rows if row["particion"] == "test"]
    if any(row["tipo"] != "original" for row in test_rows):
        raise ValueError("El test histórico contiene derivados")
    test = [Sample(identifier(row["sha256"]), history / row["archivo"], row["sha256"],
                   HISTORICAL_LABELS[row["clase"]], row["grupo_origen"]) for row in test_rows]
    if Counter((row.group, row.label) for row in test) != {
        ("agro227_lote_frutos", 0): 85, ("unprg_motupe", 1): 1,
    }:
        raise ValueError("Las clases o grupos históricos difieren del protocolo")
    if len({sample.sha256 for sample in samples + test}) != len(samples) + len(test):
        raise ValueError("Se detectó un SHA-256 que cruza particiones")
    return samples, test, experiment, previous, inputs, history_rows


def scores(model, images):
    return np.concatenate([model(batch.astype(np.float32), training=False).numpy()
                           for batch in np.array_split(images, max(1, (len(images) + 15) // 16))])


def loss_balanced(labels, probabilities):
    assigned = probabilities[np.arange(len(labels)), labels]
    losses = -np.log(np.clip(assigned.astype(np.float64), 1e-7, 1))
    return float(np.mean([losses[labels == label].mean() for label in range(2)]))


def measures(labels, probabilities, threshold, samples):
    predictions = (probabilities[:, 1] >= threshold).astype(int)
    matrix = np.zeros((2, 2), dtype=int)
    np.add.at(matrix, (labels, predictions), 1)
    classes = {}
    for idx, name in enumerate(LABEL_NAMES):
        tp, known, predicted = (int(x) for x in (matrix[idx, idx], matrix[idx].sum(), matrix[:, idx].sum()))
        classes[name] = {"support": known, "precision": tp / predicted if predicted else None,
                         "recall": tp / known, "f1": 2 * tp / (known + predicted)}
    groups = {}
    for name in sorted({s.group for s in samples}):
        subset = np.array([s.group == name for s in samples])
        group_labels, group_predictions = labels[subset], predictions[subset]
        groups[name] = {"support": int(subset.sum()), "accuracy": float((group_labels == group_predictions).mean()),
                        "false_positives": int(((group_labels == 0) & (group_predictions == 1)).sum()),
                        "false_negatives": int(((group_labels == 1) & (group_predictions == 0)).sum())}
    return {"threshold_possible_scale": threshold, "accuracy": float(matrix.trace() / len(labels)),
            "macro_f1": sum(item["f1"] for item in classes.values()) / 2, "per_class": classes,
            "matrix": matrix.tolist(), "false_positives": int(matrix[0, 1]), "false_negatives": int(matrix[1, 0]),
            "balanced_log_loss": loss_balanced(labels, probabilities),
            "brier": float(np.mean((probabilities[:, 1] - labels) ** 2)), "by_origin": groups}


def threshold_on_validation(labels, probabilities):
    values = np.unique(np.r_[0.0, probabilities[:, 1].astype(np.float64), 1.0])
    thresholds = np.unique(np.r_[0.0, 0.5, (values[:-1] + values[1:]) / 2])
    candidates = []
    p = probabilities[:, 1].astype(np.float64)
    for threshold in thresholds:
        selected = p >= threshold
        if selected[labels == 1].mean() >= .85:
            candidates.append((int(selected[labels == 0].sum()), -float(np.abs(p - threshold).min()),
                               abs(threshold - .5), float(threshold)))
    return min(candidates)[-1]


def peripheral_blend(data, strength):
    """Change only the outer rim, which may contain background or fruit in the framing."""
    yy, xx = np.mgrid[0:SIZE, 0:SIZE]
    ramp = np.clip((np.maximum(abs(xx - (SIZE - 1) / 2), abs(yy - (SIZE - 1) / 2)) - SIZE * .39)
                   / (SIZE * .11), 0, 1)[..., None] * strength
    return np.uint8(np.clip(data * (1 - ramp) + 127 * ramp, 0, 255))


def augment(image, rng, altered_border):
    view = Image.fromarray(image)
    view = ImageEnhance.Brightness(view).enhance(rng.uniform(.91, 1.09))
    view = ImageEnhance.Contrast(view).enhance(rng.uniform(.92, 1.08))
    view = view.rotate(rng.uniform(-7, 7), resample=Image.Resampling.BILINEAR,
                       translate=tuple(map(int, rng.integers(-3, 4, size=2))), fillcolor=tuple(
                           map(int, np.median(image[[0, -1]], axis=(0, 1)))))
    if rng.random() < .5:
        view = ImageOps.mirror(view)
    result = np.asarray(view)
    return peripheral_blend(result, rng.uniform(.12, .35)) if altered_border else result


def epoch_batches(train_x, train_y, samples, epoch, augmentation, context, order):
    rng = np.random.default_rng(SEED + 100 + epoch)
    start = epoch * 24 % len(order)
    subset = np.resize(order, len(order) + 24)[start:start + min(24, len(order))]
    positive = np.flatnonzero(train_y == 1)
    entries = {0: [(train_x[i], samples[i].group) for i in subset],
               1: [(train_x[i], samples[i].group) for i in positive]}
    if augmentation:
        for i, variants in [(idx, 1) for idx in subset] + [(idx, 5) for idx in positive]:
            for _ in range(variants):
                entries[train_y[i]].append((augment(train_x[i], rng, context), samples[i].group))
    # Split positives across batches without repeating a view. Use larger negatives-only
    # groups within those batches instead of repeatedly copying the scarce positives.
    count = min(3, len(entries[1]), (len(entries[0]) + 15) // 16)
    partitions = {label: np.array_split(rng.permutation(len(views)), count) for label, views in entries.items()}
    for b in range(count):
        data, labels, weights = [], [], []
        n = sum(len(partitions[label][b]) for label in entries)
        for label, views in entries.items():
            groups = Counter(views[i][1] for i in partitions[label][b])
            for i in partitions[label][b]:
                image, group = views[i]
                data.append(image)
                labels.append(label)
                weights.append(n / (2 * len(groups) * groups[group]))
        shuffle = rng.permutation(n)
        yield (np.stack(data)[shuffle], np.array(labels)[shuffle], np.array(weights, np.float32)[shuffle])


def fit(tf, kind, train_x, train_y, train, val_x, val_y):
    rate, decay, smoothing, augmented, context = TRIALS[kind]
    tf.keras.backend.clear_session()
    tf.keras.utils.set_random_seed(SEED)
    model = build_model(16)
    model.compile(optimizer=tf.keras.optimizers.Adam(learning_rate=rate, weight_decay=decay or None),
                  loss=tf.keras.losses.CategoricalCrossentropy(label_smoothing=smoothing),
                  metrics=["categorical_accuracy"])
    order = np.random.default_rng(SEED).permutation(np.flatnonzero(train_y == 0))
    curve, best_epoch, best_loss, best_params = [], 0, float("inf"), None
    for epoch in range(MAX_EPOCHS):
        started = perf_counter()
        negatives = views = 0
        for images, labels, weights in epoch_batches(train_x, train_y, train, epoch, augmented, context, order):
            negatives += int((labels == 0).sum())
            views += int((labels == 1).sum())
            model.train_on_batch(images.astype(np.float32), tf.one_hot(labels, 2), sample_weight=weights)
        p_train, p_val = scores(model, train_x), scores(model, val_x)
        val_loss = loss_balanced(val_y, p_val)
        curve.append({"epoch": epoch + 1, "train_balanced_loss_originals": loss_balanced(train_y, p_train),
                      "val_balanced_loss": val_loss, "train_accuracy_originals": float((p_train.argmax(1) == train_y).mean()),
                      "val_accuracy_at_0_5": float((p_val.argmax(1) == val_y).mean()),
                      "healthy_views": negatives, "positive_views": views, "seconds": perf_counter() - started})
        if val_loss < best_loss - 1e-6:
            best_loss, best_epoch, best_params = val_loss, epoch + 1, model.get_weights()
        elif epoch + 1 - best_epoch >= PATIENCE:
            break
    model.set_weights(best_params)
    return model, best_epoch, curve


def audit_preprocessing(model, val_x, val):
    base = scores(model, val_x)[:, 1]
    comparisons = {
        "periferia_neutralizada": np.stack([peripheral_blend(image, .70) for image in val_x]),
        "brillo_menos_8_pct": np.stack([np.uint8(image * .92) for image in val_x]),
        "brillo_mas_8_pct": np.stack([np.uint8(np.clip(image * 1.08, 0, 255)) for image in val_x]),
        "perfil_srgb_y_alfa_sobre_negro": np.stack([photo(item.path, srgb=True, composite=True) for item in val]),
    }
    metadata = []
    for sample in val:
        with Image.open(sample.path) as im:
            metadata.append({"id": sample.identifier, "grupo": sample.group, "icc": bool(im.info.get("icc_profile")),
                             "exif_orientation": im.getexif().get(274, 1),
                             "alpha": "A" in im.getbands()})
    return {"metadata": metadata, "cambios_p1": {
        policy: (scores(model, view)[:, 1] - base).astype(float).tolist() for policy, view in comparisons.items()
    }}


def plot(plt, output, histories, historical):
    figure, axes = plt.subplots(1, 2, figsize=(12, 4), layout="constrained")
    for trial, curve in histories.items():
        x = [row["epoch"] for row in curve]
        axes[0].plot(x, [row["val_balanced_loss"] for row in curve], label=trial, marker=".")
        axes[1].plot(x, [row["train_balanced_loss_originals"] for row in curve], label=trial, marker=".")
    for ax, title in zip(axes, ("Validación principal", "Entrenamiento · originales")):
        ax.set(title=title, xlabel="Época", ylabel="Pérdida balanceada")
        ax.legend(fontsize=8)
        ax.grid(alpha=.25)
    figure.savefig(output / "curvas.png", dpi=160)
    plt.close(figure)
    figure, axes = plt.subplots(1, 2, figsize=(8, 4), layout="constrained")
    for ax, key, title in zip(axes, ("cnn05_publicada", "cnn07_con_corte"), ("CNN 05", "CNN 07")):
        matrix = np.asarray(historical[key]["matrix"])
        ax.imshow(matrix, cmap="Blues", vmin=0, vmax=85)
        for i in range(2):
            for j in range(2):
                ax.text(j, i, matrix[i, j], ha="center", va="center", color="white" if matrix[i, j] > 50 else "black")
        ax.set(title=title, xticks=[0, 1], yticks=[0, 1], xticklabels=["Sana", "Queresa"],
               yticklabels=["Sana", "Queresa"], xlabel="Predicha", ylabel="Real")
    figure.savefig(output / "matriz_historica.png", dpi=160)
    plt.close(figure)


def export(tf, output, work, model, images, p_reference, threshold):
    path = output / "cropscan_run07_candidato.tflite"
    temporary = work / "savedmodel"
    model.export(temporary, input_signature=[tf.TensorSpec((1, SIZE, SIZE, 3), tf.float32, name="image")])
    converter = tf.lite.TFLiteConverter.from_saved_model(str(temporary))
    # Float32 keeps the experimental asymmetric boundary stable near close validation scores.
    path.write_bytes(converter.convert())
    interpreter = tf.lite.Interpreter(model_path=str(path), num_threads=2)
    interpreter.allocate_tensors()
    inputs, outputs = interpreter.get_input_details()[0], interpreter.get_output_details()[0]
    if (tuple(inputs["shape"]) != (1, SIZE, SIZE, 3) or inputs["dtype"] != np.float32
            or tuple(outputs["shape"]) != (1, 2) or outputs["dtype"] != np.float32):
        raise ValueError("Contrato TensorFlow Lite inesperado")
    output_values = []
    for image in images:
        interpreter.set_tensor(inputs["index"], image[np.newaxis].astype(np.float32))
        interpreter.invoke()
        output_values.append(interpreter.get_tensor(outputs["index"])[0])
    actual = np.stack(output_values)
    diff = float(np.abs(actual - p_reference).max())
    decisions = int(((actual[:, 1] >= threshold) != (p_reference[:, 1] >= threshold)).sum())
    if not np.allclose(actual.sum(1), 1, atol=1e-5) or diff > 1e-4 or decisions:
        raise ValueError("Keras y TFLite no coinciden al aplicar el corte experimental")
    return {"sha256": digest(path), "bytes": path.stat().st_size, "input": [1, SIZE, SIZE, 3], "output": [1, 2],
            "dtype": "float32", "input_range": [0, 255], "class_order": list(LABEL_NAMES), "samples": len(actual),
            "max_abs_delta": diff, "decision_disagreements": decisions, "positive_cutoff": threshold}


def run(root, output, work):
    os.environ.setdefault("TF_ENABLE_ONEDNN_OPTS", "0")
    import tensorflow as tf
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib import pyplot as plt

    start = perf_counter()
    tf.config.set_visible_devices([], "GPU")
    tf.config.threading.set_inter_op_parallelism_threads(2)
    tf.config.threading.set_intra_op_parallelism_threads(4)
    tf.config.experimental.enable_op_determinism()
    output.mkdir(parents=True, exist_ok=True)
    work.mkdir(parents=True)
    status = output / "estado.json"
    if status.exists() or (output / "seleccion_congelada.json").exists():
        raise FileExistsError("La corrida debe usar directorios nuevos")
    samples, test, previous_dir, previous, inputs, history = data_inventory(root)
    reference = previous_dir / "cropscan_experimental.keras"
    if digest(reference) != previous["keras_sha256"]:
        raise ValueError("El modelo de referencia cambió")
    state = {"estado": "seleccion_en_validacion", "seed": SEED, "max_epochs": MAX_EPOCHS, "patience": PATIENCE,
             "tf": tf.__version__, "keras": tf.keras.__version__, "python": platform.python_version(),
             "numpy": np.__version__, "pillow": pillow_version, "reference_sha256": digest(reference),
             "config": TRIALS, "sha256_inputs": {f"{i}_{p.name}": digest(p) for i, p in enumerate(inputs)}}
    save_json(status, state)
    base_model = tf.keras.models.load_model(reference, compile=False)
    record, curves, evaluation_sets = {}, {}, {}
    for split, (train_groups, val_groups) in SPLITS.items():
        train = [s for s in samples if s.group in train_groups]
        val = [s for s in samples if s.group in val_groups]
        train_x, train_y = load(train)
        val_x, val_y = load(val)
        evaluation_sets[split] = (val_x, val_y, val)
        baseline = scores(base_model, val_x)
        baseline_cut = threshold_on_validation(val_y, baseline)
        record[split] = {
            "cnn05_publicada": measures(val_y, baseline, .5, val),
            "cnn05_ajustada": measures(val_y, baseline, baseline_cut, val), "tratamientos": {},
        }
        for trial in TRIALS:
            model, epoch, curve = fit(tf, trial, train_x, train_y, train, val_x, val_y)
            val_p = scores(model, val_x)
            cut = threshold_on_validation(val_y, val_p)
            record[split]["tratamientos"][trial] = {
                "at_0_5": measures(val_y, val_p, .5, val), "ajustada": measures(val_y, val_p, cut, val),
                "best_epoch": epoch, "epochs_completed": len(curve),
            }
            curves.setdefault(split, {})[trial] = curve
            if split == "principal":
                model.save(work / f"{trial}.keras")
            print(f"{split}/{trial}: {len(curve)} épocas, mejor {epoch}, FP "
                  f"{record[split]['tratamientos'][trial]['ajustada']['false_positives']}, corte {cut:.6f}", flush=True)
    save_json(output / "validacion.json", record)
    save_json(output / "historial.json", curves)
    primary = record["principal"]["tratamientos"]
    inverted = record["invertida"]["tratamientos"]
    chosen = min(TRIALS, key=lambda name: (primary[name]["ajustada"]["false_positives"],
                 inverted[name]["ajustada"]["false_positives"] / 252,
                 primary[name]["ajustada"]["balanced_log_loss"]))
    candidate_file = output / "cropscan_run07_candidato.keras"
    candidate_file.write_bytes((work / f"{chosen}.keras").read_bytes())
    chosen_model = tf.keras.models.load_model(candidate_file, compile=False)
    threshold = primary[chosen]["ajustada"]["threshold_possible_scale"]
    base_cut = record["principal"]["cnn05_ajustada"]["threshold_possible_scale"]
    passes = primary[chosen]["ajustada"]["false_positives"] < record["principal"]["cnn05_publicada"]["false_positives"]
    freeze = {"configuracion": chosen, "sha256_keras": digest(candidate_file), "umbral_cnn07": threshold,
              "umbral_cnn05_validacion": base_cut, "criterio_exportacion": passes,
              "seleccion_solo_validacion": True, "test_historico_leido_antes": False}
    with (output / "seleccion_congelada.json").open("x", encoding="utf-8") as f:
        json.dump(freeze, f, indent=2)
    inventory = [{
        "id": item.identifier, "sha256": item.sha256, "grupo": item.group, "etiqueta": LABEL_NAMES[item.label],
        "principal": "test_historico" if item in test else "train" if item.group in SPLITS["principal"][0] else "validation",
        "invertida": "test_historico" if item in test else "train" if item.group in SPLITS["invertida"][0] else "validation",
    } for item in samples + test]
    write_rows(output / "inventario.csv", inventory, list(inventory[0]))
    val_x, val_y, val = evaluation_sets["principal"]
    audits = {"cnn05": audit_preprocessing(base_model, val_x, val),
              "cnn07": audit_preprocessing(chosen_model, val_x, val)}
    save_json(output / "auditoria_preprocesamiento.json", audits)

    # Historical images are first opened here, after the selected weights and cuts are recorded.
    test_x, test_y = load(test)
    p_old, p_new = scores(base_model, test_x), scores(chosen_model, test_x)
    historical = {"cnn05_publicada": measures(test_y, p_old, .5, test),
                  "cnn05_corte_validacion_07": measures(test_y, p_old, base_cut, test),
                  "cnn07_a_0_5": measures(test_y, p_new, .5, test),
                  "cnn07_con_corte": measures(test_y, p_new, threshold, test)}
    recorded_matrix = json.loads((previous_dir / "metricas.json").read_text(encoding="utf-8"))[
        "selected_test"]["matrix"]["values"]
    if historical["cnn05_publicada"]["matrix"] != recorded_matrix:
        raise ValueError("La reevaluación de la corrida 05 no reproduce su matriz histórica")
    save_json(output / "test_historico_descriptivo.json", historical)
    predictions = [{"id": item.identifier, "grupo": item.group, "real": LABEL_NAMES[item.label],
                    "p_queresa_cnn05": float(pold[1]), "p_queresa_cnn07": float(pnew[1]),
                    "clase_cnn05": LABEL_NAMES[int(pold[1] >= .5)],
                    "clase_cnn07": LABEL_NAMES[int(pnew[1] >= threshold)]}
                   for item, pold, pnew in zip(test, p_old, p_new, strict=True)]
    write_rows(output / "predicciones_historicas.csv", predictions, list(predictions[0]))
    expanded = np.concatenate([val_x, test_x])
    parity = export(tf, output, work, chosen_model, expanded, scores(chosen_model, expanded), threshold) if passes else None
    if parity:
        save_json(output / "contrato_tflite.json", parity)
    plot(plt, output, curves["principal"], historical)
    original_balance = Counter((row["tipo"], row["clase"], row["etiqueta_fuente"])
                               for row in history if row["clase"] == "con_queresa")
    save_json(output / "resultado.json", {"estado": "completado", "segundos": perf_counter() - start,
              "seleccion": freeze, "tflite": parity, "historico_originales_y_derivados_positivos": [
                  {"tipo": item[0], "etiqueta_fuente": item[2], "cantidad": count}
                  for item, count in sorted(original_balance.items())],
              "req02_acreditado": False, "validacion_independiente_de_campo": False,
              "modelo_android_actualizado": False})
    save_json(status, {**state, "estado": "completado"})
    print(json.dumps(historical, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("work", type=Path)
    arguments = parser.parse_args()
    run(arguments.snapshot.resolve(strict=True), arguments.output, arguments.work)
