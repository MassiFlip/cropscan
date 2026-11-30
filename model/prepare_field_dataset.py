"""Verify private CropScan Campo exports and prepare a prospective, frozen test."""

import argparse
import csv
import hashlib
import io
import json
import re
import unicodedata
import zipfile
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[1]
HISTORY = ROOT / "datasets/experimental_900/manifest.csv"
RUN06 = ROOT / "model/experiments/cnn_900_ampliacion_run_06/inventario_originales.csv"
RUN06_IMAGES = ROOT / ".tooling/dataset-ampliacion-run06"
RUN07 = ROOT / "model/experiments/cnn_optimizacion_run_07/inventario.csv"
RUN07_INTAKE = ROOT / ".tooling/dataset-binario-curado/manifest.csv"
LABELS = ("no_visible_signs", "possible_scale")
SHA = re.compile(r"[a-f0-9]{64}")
ENTRY = re.compile(r"records/([a-f0-9]{64})/(metadata\.json|photo\.(?:jpg|png))")
GROUP_FIELDS = ("parcel", "session", "origin", "provenance")
REVIEW_FIELDS = ("sha256 label condition host subject species scope_ref reviewer evidence reviewed_at "
                 "captured_at parcel session origin provenance variety location provenance_verified "
                 "authorization authorization_verified authorization_scope cohort history_screened framing_verified").split()
RUN08_MINIMA = {"train": (180, 6), "validation": (40, 3), "test": (80, 12)}
MAX_TEST_UNIT_SHARE = 0.20
MAX_PHOTO = 24 * 1024 * 1024
Image.MAX_IMAGE_PIXELS = 40_000_000


def sha(data):
    return hashlib.sha256(data).hexdigest()


def key(value):
    return " ".join(unicodedata.normalize("NFKC", str(value or "")).casefold().split())


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def time_with_zone(value):
    try:
        parsed = datetime.fromisoformat(value)
        return parsed if parsed.utcoffset() is not None else None
    except (TypeError, ValueError):
        return None


def photo_quality(data, extension):
    with Image.open(io.BytesIO(data)) as image:
        expected = {"jpg": "JPEG", "jpeg": "JPEG", "png": "PNG"}[extension]
        if image.format != expected or getattr(image, "n_frames", 1) != 1:
            raise ValueError("formato_invalido")
        if image.width * image.height > Image.MAX_IMAGE_PIXELS:
            raise ValueError("resolucion_excesiva")
        image.verify()
    with Image.open(io.BytesIO(data)) as image:
        upright = ImageOps.exif_transpose(image)
        width, height = upright.size
        gray = upright.convert("RGB").resize((64, 64), Image.Resampling.BILINEAR).convert("L").get_flattened_data()
    edges = [
        4 * gray[i] - gray[i - 1] - gray[i + 1] - gray[i - 64] - gray[i + 64]
        for i in (y * 64 + x for y in range(1, 63) for x in range(1, 63))
    ]
    brightness = sum(gray) / len(gray)
    mean = sum(edges) / len(edges)
    sharpness = sum((edge - mean) ** 2 for edge in edges) / len(edges)
    visual = 0
    for y in range(8):
        for x in range(8):
            i = (y * 8 + 4) * 64 + x * 7 + 4
            visual = (visual << 1) | (gray[i] > gray[i + 7])
    flags = []
    if min(width, height) < 480 or max(width, height) < 640:
        flags.append("resolucion")
    if brightness < 45:
        flags.append("oscura")
    if brightness > 215:
        flags.append("sobreexpuesta")
    if sharpness < 22:
        flags.append("borrosa")
    return dict(width=width, height=height, brightness=round(brightness, 2),
                sharpness=round(sharpness, 2), dhash=f"{visual:016x}", flags=flags)


def history_index(history, run06, run06_images):
    hashes, visual, tokens, missing = set(), set(), set(), []
    historic_rows = read_csv(history) if history.is_file() else []
    if not historic_rows:
        missing.append("manifest_historico")
    experimental = Counter((row["particion"], row["clase"], row["tipo"]) for row in historic_rows)
    sources = [(history.parent, historic_rows), (run06_images, read_csv(run06) if run06.is_file() else [])]
    if not sources[1][1]:
        missing.append("inventario_run06")
    for directory, rows in sources:
        for row in rows:
            hashes.add(row["sha256"])
            tokens.update(key(row.get(name)) for name in ("grupo_origen", "fuente"))
            file = directory / row["archivo"]
            if not file.is_file():
                missing.append(f"{directory.name}/{row['archivo']}")
                continue
            data = file.read_bytes()
            if sha(data) != row["sha256"]:
                missing.append(f"{directory.name}/{row['archivo']}")
                continue
            if row.get("tipo", "original") != "original":
                continue
            try:
                visual.add(int(photo_quality(data, file.suffix.lower()[1:])["dhash"], 16))
            except (OSError, ValueError, KeyError, Image.DecompressionBombError):
                missing.append(f"{directory.name}/{row['archivo']}")
    tokens.discard("")
    return hashes, visual, tokens, missing, experimental


def add_run07_history(historical, inventory, intake):
    hashes, visual, tokens, missing, _ = historical
    if not inventory.is_file() or not intake.is_file():
        missing.append("inventario_run07_o_ingesta_auxiliar")
        return
    used = read_csv(inventory)
    # Run 07 records 260 development originals and 86 reused historical test originals.
    if len(used) != 346 or len({row["sha256"] for row in used}) != 346:
        missing.append("inventario_run07_incompleto")
        return
    sources = {row["sha256"]: row for row in read_csv(intake)}
    for row in used:
        digest = row["sha256"]
        tokens.add(key(row["grupo"]))
        if digest in hashes:
            continue
        source = sources.get(digest)
        try:
            if not source:
                raise ValueError
            tokens.add(key(source["grupo_origen"]))
            file = (intake.parent / source["archivo"]).resolve()
            if not file.is_relative_to(intake.parent.resolve()):
                raise ValueError
            data = file.read_bytes()
            if sha(data) != digest:
                raise ValueError
            visual.add(int(photo_quality(data, file.suffix.lower()[1:])["dhash"], 16))
            hashes.add(digest)
        except (OSError, ValueError, KeyError, Image.DecompressionBombError):
            missing.append("original_auxiliar_run07_no_verificado")


@dataclass
class Record:
    package: Path
    digest: str
    meta: dict = field(default_factory=dict)
    photo: str = ""
    quality: dict = field(default_factory=dict)
    reasons: set = field(default_factory=set)
    review: dict = field(default_factory=dict)
    group: str = ""
    split: str = ""
    broken: bool = False
    copies: int = 1

    def read_photo(self):
        if self.package.is_dir():
            return (self.package / self.photo).read_bytes()
        with zipfile.ZipFile(self.package) as archive:
            return archive.read(self.photo)


def import_package(path):
    if path.is_dir():
        records = path / "records"
        if not records.is_dir():
            raise ValueError(f"{path.name}: falta records/")
        entries = [file for file in records.glob("*/*") if file.is_file()]
        files = {file.relative_to(path).as_posix(): file.stat().st_size for file in entries}
        def read(name):
            file = path / name
            if file.is_symlink() or file.parent.is_symlink() or records.is_symlink():
                raise ValueError("enlace_no_permitido")
            return file.read_bytes()
        return load_records(path, files, read)
    with zipfile.ZipFile(path) as archive:
        entries = [info for info in archive.infolist() if not info.is_dir()]
        files = {info.filename: info.file_size for info in entries}
        if len(files) != len(entries):
            raise ValueError(f"{path.name}: nombres duplicados dentro del ZIP")
        return load_records(path, files, archive.read)


def load_records(package, files, read):
    folders = defaultdict(dict)
    for name, size in sorted(files.items()):
        match = ENTRY.fullmatch(name)
        if not match:
            raise ValueError(f"{package.name}: entrada no reconocida en el paquete")
        digest, file = match.groups()
        folders[digest][file] = size
    found = []
    for digest, files in sorted(folders.items()):
        record = Record(package, digest)
        found.append(record)
        try:
            photos = [name for name in files if name.startswith("photo.")]
            if (len(photos) != 1 or not 0 < files.get("metadata.json", 0) <= 65536
                    or not 0 < files[photos[0]] <= MAX_PHOTO):
                raise ValueError("archivos_faltantes_o_tamano_invalido")
            photo = photos[0]
            record.photo = f"records/{digest}/{photo}"
            metadata = json.loads(read(f"records/{digest}/metadata.json"))
            if (not isinstance(metadata, dict) or metadata.get("schema") != 1
                    or metadata.get("sha256") != digest or metadata.get("photo") != photo):
                raise ValueError("metadatos_incompatibles")
            record.meta = metadata
            data = read(record.photo)
            if sha(data) != digest:
                raise ValueError("sha256_no_coincide")
            record.quality = photo_quality(data, photo.split(".")[-1])
        except (OSError, ValueError, SyntaxError, Image.DecompressionBombError, zipfile.BadZipFile) as error:
            reason = str(error) if re.fullmatch(r"[a-z_0-9]+", str(error)) else "formato_invalido"
            record.reasons.add(reason)
            record.broken = True
    return found


def registry(path):
    reviews = {}
    for row in read_csv(path) if path else []:
        digest = row.get("sha256", "")
        if not SHA.fullmatch(digest) or digest in reviews:
            raise ValueError("SHA-256 inválido o repetido en el registro de revisión")
        reviews[digest] = row
    return reviews


def verify_review(record, reviews, plan):
    meta, reasons = record.meta, record.reasons
    reasons.update(record.quality["flags"])
    if meta.get("type") != "original":
        reasons.add("no_original")
    if meta.get("proposed_label") not in (None, *LABELS):
        reasons.add("propuesta_fuera_de_alcance")
    if (any(not isinstance(meta.get(name), str) or not key(meta[name]) for name in
            (*GROUP_FIELDS, "variety", "location", "authorization"))
            or meta.get("capture_method") not in {"camera", "gallery"}
            or not time_with_zone(meta.get("recorded_at")) or not time_with_zone(meta.get("captured_at"))):
        reasons.add("trazabilidad_incompleta")
    record.review = review = reviews.get(record.digest, {})
    if not review:
        reasons.add("sin_revision_especializada")
        return
    label = review.get("label")
    expected = {"no_visible_signs": "healthy_reviewed", "possible_scale": "documented_scale"}
    if (label not in LABELS or review.get("condition") != expected.get(label)
            or key(review.get("host")) != "persea americana"
            or review.get("subject") not in {"fruit", "leaf"}
            or not key(review.get("reviewer")) or not key(review.get("evidence"))
            or not time_with_zone(review.get("reviewed_at"))
            or review.get("provenance_verified") != "yes"
            or any(key(review.get(name)) != key(meta.get(name)) for name in (*GROUP_FIELDS, "variety", "location"))):
        reasons.add("revision_insuficiente")
    if plan and "units_by_split" in plan and review.get("framing_verified") != "yes":
        reasons.add("encuadre_sin_verificar")
    if label == "possible_scale":
        species = key(review.get("species"))
        if not species or (species != "hemiberlesia lataniae" and not key(review.get("scope_ref"))):
            reasons.add("queresa_sin_identificacion_o_alcance")
    cohort = review.get("cohort")
    if (review.get("authorization_verified") != "yes"
            or not key(review.get("authorization"))
            or review.get("authorization_scope") not in {cohort, "both"}
            or key(review.get("authorization")) != key(meta.get("authorization"))):
        reasons.add("permiso_sin_verificar")
    if (confirmation := meta.get("confirmation")) is not None:
        if not isinstance(confirmation, dict) or any(
            key(confirmation.get(name)) != key(review.get(name)) for name in ("label", "reviewer", "evidence")
        ):
            reasons.add("revision_local_discrepante")
    captured = time_with_zone(meta.get("captured_at"))
    reviewed = time_with_zone(review.get("reviewed_at"))
    if not captured or not reviewed or (
            captured != time_with_zone(review.get("captured_at")) or reviewed < captured):
        reasons.add("fecha_de_captura_sin_verificar")
    if cohort not in {"development", "req02"}:
        reasons.add("cohorte_sin_asignar")
    if cohort == "req02":
        if (not plan or key(meta.get("variety")) != "naval" or key(meta.get("location")) != "huaral"
                or review.get("history_screened") != "yes" or not captured
                or captured < time_with_zone(plan["eligible_after"])):
            reasons.add("req02_sin_evidencia_prospectiva")


def group_and_check(records, historical):
    hashes, old_visuals, old_tokens, _, _ = historical
    parent = list(range(len(records)))

    def root(index):
        while parent[index] != index:
            index, parent[index] = parent[index], parent[parent[index]]
        return index

    def join(first, other):
        parent[root(other)] = root(first)

    tokens = {}
    current_hashes = []
    for i, row in enumerate(records):
        if not row.quality:
            continue
        digest = int(row.quality["dhash"], 16)
        row_tokens = {key(row.meta.get(name)) for name in GROUP_FIELDS} - {""}
        if (row.digest in hashes or row_tokens & old_tokens
                or any("motupe" in token or "20.500.12893/9602" in token for token in row_tokens)
                or any((digest ^ old).bit_count() <= 4 for old in old_visuals)):
            row.reasons.add("vinculo_o_similitud_historica")
        for token in row_tokens:
            join(tokens.setdefault(token, i), i)
        for j, other in current_hashes:
            if (digest ^ other).bit_count() <= 4:
                join(j, i)
                row.reasons.add("similar")
                records[j].reasons.add("similar")
        current_hashes.append((i, digest))

    groups = defaultdict(list)
    for i, row in enumerate(records):
        groups[root(i)].append(row)
    for group in groups.values():
        identity = sha("\n".join(sorted(row.digest for row in group)).encode())
        exposed = any("vinculo_o_similitud_historica" in row.reasons for row in group)
        cohorts = {row.review.get("cohort") for row in group} - {None, ""}
        for row in group:
            row.group = identity
            if exposed:
                row.reasons.add("grupo_historico")
            if len(cohorts) > 1:
                row.reasons.add("cohortes_en_conflicto")
    return groups


def reserve_development(groups):
    train = [group for group in groups if group]
    counts = Counter(row.review["label"] for group in train for row in group)
    validation = Counter()
    for group in sorted(train, key=lambda rows: rows[0].group):
        candidate = Counter(row.review["label"] for row in group)
        if (any(validation[label] < max(1, round(counts[label] * 0.2)) for label in candidate)
                and all(counts[label] - validation[label] > amount for label, amount in candidate.items())):
            for row in group:
                row.split = "validation"
            validation.update(candidate)
        else:
            for row in group:
                row.split = "train"


def load_plan(path):
    if not path:
        return None
    plan = json.loads(path.read_text(encoding="utf-8-sig"))
    if (not isinstance(plan, dict) or not key(plan.get("protocol_ref"))
            or not time_with_zone(plan.get("eligible_after"))
            or any(not isinstance(plan.get(name), dict)
                   or any(type(plan[name].get(label)) is not int or plan[name][label] < 2 for label in LABELS)
                   for name in ("min_originals", "min_independent_groups"))):
        raise ValueError("Protocolo REQ-02 incompleto: se requieren mínimos por clase y fecha prospectiva")
    if "units_by_split" in plan:
        units = plan["units_by_split"]
        splits = {"train", "validation", "test"}
        if (not isinstance(units, dict) or units.keys() != splits
                or any(not isinstance(group, list) or not group or any(
                    not isinstance(unit, str) or not key(unit) for unit in group) for group in units.values())):
            raise ValueError("Lista de unidades incompleta o inválida")
        all_units = [key(unit) for group in units.values() for unit in group]
        if len(all_units) != len(set(all_units)):
            raise ValueError("Unidad productiva repetida en el protocolo")
        if any(min(plan[name][label] for label in LABELS) < floor for name, floor in zip(
            ("min_originals", "min_independent_groups"), RUN08_MINIMA["test"]
        )):
            raise ValueError("La reserva de la corrida 08 exige al menos 80 originales y 12 grupos por clase")
    return plan


def by_class(rows):
    return {label: sum(row.review.get("label") == label for row in rows) for label in LABELS}


def independent_by_class(rows):
    return {label: len({row.group for row in rows if row.review["label"] == label}) for label in LABELS}


def prepare_review_batch(records, destination):
    """Export pending, technically eligible originals inside a private ZIP."""
    candidates = [row for row in records if row.reasons == {"sin_revision_especializada"}]
    if destination.exists():
        raise ValueError("El lote de revisión ya existe. Usa un nombre nuevo")
    destination.parent.mkdir(parents=True, exist_ok=True)
    table = io.StringIO(newline="")
    writer = csv.DictWriter(table, fieldnames=REVIEW_FIELDS)
    writer.writeheader()
    with zipfile.ZipFile(destination, "x") as archive:
        try:
            for row in sorted(candidates, key=lambda item: item.digest):
                data = row.read_photo()
                if sha(data) != row.digest:
                    raise ValueError("SHA-256 cambió durante la exportación para revisión")
                archive.writestr(f"originales/{row.digest}.{row.photo.rsplit('.', 1)[-1]}", data)
                writer.writerow({"sha256": row.digest, **{name: row.meta[name] for name in (
                    *GROUP_FIELDS, "variety", "location", "authorization", "captured_at")}})
            archive.writestr("revisiones.csv", table.getvalue().encode("utf-8-sig"))
        except BaseException:
            archive.close()
            destination.unlink()
            raise
    return len(candidates)


def reservation(records, path, plan_path, plan, missing_history, freeze):
    candidates = [row for row in records if not row.reasons and row.review["cohort"] == "req02"]
    blockers = []
    if missing_history:
        blockers.append("inventario_historico_incompleto")
    if not plan:
        blockers.append("sin_protocolo_con_muestra_predefinida")
    else:
        for name, counts in (("min_originals", by_class(candidates)),
                             ("min_independent_groups", independent_by_class(candidates))):
            for label in LABELS:
                if counts[label] < plan[name][label]:
                    blockers.append(f"{name}_insuficiente:{label}")
        if "units_by_split" in plan:
            if len({key(row.meta["origin"]) for row in candidates}) != len(candidates):
                blockers.append("origen_repetido_en_prueba")
            for label, size in by_class(candidates).items():
                largest = max(Counter(key(row.meta["parcel"]) for row in candidates
                                      if row.review["label"] == label).values(), default=0)
                if largest > MAX_TEST_UNIT_SHARE * size:
                    blockers.append(f"concentracion_por_unidad:{label}")
    fingerprint = {
        row.digest: sha(json.dumps(
            {"group": row.group, "metadata": row.meta, "review": row.review},
            sort_keys=True).encode())
        for row in candidates
    }
    protocol_hash = sha(plan_path.read_bytes()) if plan_path else None
    if path.exists():
        locked = json.loads(path.read_text(encoding="utf-8"))
        if (missing_history or protocol_hash != locked["protocol_sha256"]
                or any(fingerprint.get(digest) != identity for digest, identity in locked["members"].items())):
            raise ValueError("Cambió la prueba reservada, su grupo, el protocolo o la cobertura histórica")
    elif freeze and not blockers:
        locked = {"protocol_sha256": protocol_hash, "members": fingerprint}
        with path.open("x", encoding="utf-8") as stream:
            json.dump(locked, stream, indent=2, sort_keys=True)
    else:
        locked = {"members": {}}
    for row in candidates:
        row.split = "test" if row.digest in locked["members"] else ""
    if not locked["members"]:
        blockers.append("prueba_aun_no_congelada")
    return candidates, blockers


def build_dataset(args):
    historical = history_index(args.history, args.run06, args.run06_images)
    reviews, plan = registry(args.reviews), load_plan(args.plan)
    history07 = bool((plan and "units_by_split" in plan) or getattr(args, "screen_run07", False))
    if history07:
        add_run07_history(historical, getattr(args, "run07", RUN07), getattr(args, "run07_intake", RUN07_INTAKE))
    imports = defaultdict(list)
    for package in sorted({path.resolve() for path in args.inputs}):
        for row in import_package(package):
            imports[row.digest].append(row)
    records = []
    for versions in imports.values():
        row = next((item for item in versions if not item.broken), versions[0])
        row.copies = len(versions)
        if any((item.broken or item.meta != row.meta) for item in versions) and len(versions) > 1:
            row.reasons.add("duplicado_exacto_con_registros_en_conflicto")
            # Conflicting group identifiers must still block related captures.
            for other in versions:
                if other is not row and other.quality:
                    other.reasons.add("duplicado_exacto_con_registros_en_conflicto")
                    records.append(other)
        if not row.broken:
            verify_review(row, reviews, plan)
        records.append(row)
    groups = group_and_check(records, historical)
    units = {key(unit): split for split, members in (plan or {}).get("units_by_split", {}).items()
             for unit in members}
    if units:
        for group in groups.values():
            planned = {units.get(key(row.meta.get("parcel"))) for row in group}
            for row in group:
                split = units.get(key(row.meta.get("parcel")))
                if not split or len(planned) != 1:
                    row.reasons.add("grupo_fuera_del_plan_o_cruce_entre_particiones")
                elif row.review and (split == "test") != (row.review.get("cohort") == "req02"):
                    row.reasons.add("cohorte_incompatible_con_plan")
    if historical[3]:
        for row in records:
            if not row.broken:
                row.reasons.add("inventario_historico_incompleto")
    args.out.mkdir(parents=True, exist_ok=True)
    reserved, blockers = reservation(records, args.out / "frozen_req02.json", args.plan,
                                     plan, historical[3], args.freeze_req02)
    accepted = [row for row in records if not row.reasons]
    if units:
        for row in accepted:
            if row.review["cohort"] == "development":
                row.split = units[key(row.meta["parcel"])]
    else:
        reserve_development([[row for row in group if not row.reasons and row.review["cohort"] == "development"]
                             for group in groups.values()])
    rows = []
    for row in records:
        materialized = ""
        if row.split:
            folder = "reserved_req02" if row.split == "test" else "development"
            materialized = f"{folder}/originals/{row.digest}.{row.photo.split('.')[-1]}"
            destination = args.out / materialized
            destination.parent.mkdir(parents=True, exist_ok=True)
            data = destination.read_bytes() if destination.exists() else row.read_photo()
            if sha(data) != row.digest:
                raise ValueError("SHA-256 incorrecto al materializar un original")
            if not destination.exists():
                staged = destination.with_suffix(".tmp")
                staged.write_bytes(data)
                staged.replace(destination)
        rows.append(dict(
            sha256=row.digest, tipo=row.meta.get("type", ""), paquete=row.package.name,
            archivo_origen=row.photo, archivo=materialized, particion=row.split,
            estado="integridad_invalida" if row.broken else "pendiente_validacion" if row.reasons else "verificada",
            propuesta=row.meta.get("proposed_label"), etiqueta="" if row.reasons else row.review["label"],
            cohorte=row.review.get("cohort"), grupo=row.group, parcela=row.meta.get("parcel"),
            sesion=row.meta.get("session"), origen=row.meta.get("origin"), variedad=row.meta.get("variety"),
            ubicacion=row.meta.get("location"), captura=row.meta.get("captured_at"),
            procedencia=row.meta.get("provenance"), autorizacion=row.meta.get("authorization"),
            revisor=row.review.get("reviewer"), evidencia=row.review.get("evidence"),
            especie=row.review.get("species"), ancho=row.quality.get("width"),
            alto=row.quality.get("height"), brillo=row.quality.get("brightness"),
            nitidez=row.quality.get("sharpness"), dhash=row.quality.get("dhash"),
            copias_recibidas=row.copies, motivos=";".join(sorted(row.reasons)),
        ))
    columns = ("sha256 tipo paquete archivo_origen archivo particion estado propuesta etiqueta cohorte grupo parcela "
               "sesion origen variedad ubicacion captura procedencia autorizacion revisor evidencia especie ancho "
               "alto brillo nitidez dhash copias_recibidas motivos").split()
    groups_by_split = {split: {row.group for row in accepted if row.split == split}
                       for split in ("train", "validation", "test")}
    if sum(map(len, groups_by_split.values())) != len(set.union(*groups_by_split.values())):
        raise ValueError("Cruce de grupos entre particiones")
    for name, subset in (
        ("manifest.csv", rows),
        ("development.csv", [row for row in rows if row["particion"] in {"train", "validation"}]),
        ("req02_frozen.csv", [row for row in rows if row["particion"] == "test"]),
    ):
        target = args.out / name
        staged = target.with_suffix(".tmp")
        with staged.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=columns)
            writer.writeheader()
            writer.writerows(subset)
        staged.replace(target)
    report = {
        "experimental_historico": [dict(particion=s, clase=c, tipo=t, cantidad=n)
                                  for (s, c, t), n in sorted(historical[4].items())],
        "capturas_sha_distintos": len(imports),
        "copias_exactas_recibidas": sum(len(v) - 1 for v in imports.values()),
        "pendientes_validacion": len({row.digest for row in records if row.reasons and not row.broken}),
        "integridad_invalida": len({row.digest for row in records if row.broken}),
        "originales_etiqueta_verificada": by_class(accepted),
        "grupos_independientes_por_clase": independent_by_class(accepted),
        "parcelas_registradas": len({key(row.meta.get("parcel")) for row in records} - {""}),
        "sesiones_registradas": len({key(row.meta.get("session")) for row in records} - {""}),
        "revisiones_en_registro": len(reviews),
        "revisiones_vinculadas_a_capturas": len(set(reviews) & set(imports)),
        "calidad": {
            "decodificadas": len({row.digest for row in records if row.quality}),
            "sin_alertas_fotograficas": len({
                row.digest for row in records if row.quality and not row.quality["flags"]
            }),
            "alertas": dict(Counter(flag for row in records for flag in row.quality.get("flags", []))),
            "calidad_encuadre_trazabilidad_aprobados": len({
                row.digest for row in accepted if row.review.get("framing_verified") == "yes"
            }),
        },
        "motivos": dict(Counter(reason for row in records for reason in sorted(row.reasons))),
        "particiones": {split: by_class([row for row in accepted if row.split == split])
                        for split in groups_by_split},
        "req02_candidatas_verificadas": by_class(reserved),
        "req02_grupos_candidatos": independent_by_class(reserved),
        "req02_prueba_reservada": not blockers,
        "req02_pendientes": blockers,
        "inventario_historico_no_verificado": historical[3],
        "historial_run07_verificado": history07 and not historical[3],
    }
    if review_out := getattr(args, "review_out", None):
        report["lote_revision_originales"] = prepare_review_batch(records, review_out)
    (args.out / "estado_dataset.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", nargs="*", type=Path, help="ZIP privados o directorios con records/")
    parser.add_argument("--reviews", type=Path, help="CSV del registro de revisión especializada")
    parser.add_argument("--review-out", type=Path, help="Nuevo ZIP privado de originales aptos pendientes")
    parser.add_argument("--plan", type=Path, help="Protocolo prospectivo REQ-02")
    parser.add_argument("--out", type=Path, default=ROOT / ".tooling/field-data-private/prepared")
    parser.add_argument("--history", type=Path, default=HISTORY)
    parser.add_argument("--run06", type=Path, default=RUN06)
    parser.add_argument("--run06-images", type=Path, default=RUN06_IMAGES)
    parser.add_argument("--screen-run07", action="store_true", help="Coteja también el inventario de la corrida 07")
    parser.add_argument("--run07", type=Path, default=RUN07)
    parser.add_argument("--run07-intake", type=Path, default=RUN07_INTAKE)
    parser.add_argument("--freeze-req02", action="store_true")
    try:
        print(json.dumps(build_dataset(parser.parse_args()), ensure_ascii=False, indent=2))
    except (ValueError, OSError, zipfile.BadZipFile) as error:
        parser.exit(1, f"Validación detenida: {error}\n")


if __name__ == "__main__":
    main()
