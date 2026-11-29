"""Stage documented avocado references and quarantine uncertain photographs."""

import argparse
import csv
import hashlib
import io
import json
import re
from collections import Counter
from pathlib import Path
from zipfile import ZipFile

from PIL import Image, ImageOps

from prepare_experimental_dataset import digest, read_rows


COLLECTION = Path(__file__).resolve().parent / "dataset-queresa"
ZENODO_RECORD = "https://zenodo.org/records/22645784"
ZENODO_MD5 = "89b161b1b97502e5a98e6bd8cc44e280"
HEALTHY_MEMBER = re.compile(r"AVOCADO-LEAF-DATASET/HEALTHY/(HEALTHY_\d+\.png)")
FIELDS = (
    "archivo", "estado", "clase_modelo", "etiqueta_fuente", "hospedero", "organo",
    "especie_queresa_documentada", "variedad", "lugar", "fuente", "autoria", "licencia",
    "sha256", "id_origen", "grupo_origen", "unidad_productiva", "observaciones",
)
LATANIA = {
    "queensland_figura9_1968.png": "queensland_figura9",
    "unprg_foto22.jpg": "unprg_motupe",
}
CASMA_REFERENCE = "uns_anexo1_C.jpg"


def image_hashes(data):
    with Image.open(io.BytesIO(data)) as image:
        rgba = ImageOps.exif_transpose(image).convert("RGBA")
        pixels = hashlib.sha256()
        pixels.update(str(rgba.size).encode("ascii"))
        pixels.update(rgba.tobytes())
        return hashlib.sha256(data).hexdigest(), pixels.hexdigest(), rgba.getchannel("A").getextrema()[0] < 255


def stage_image(output, rows, relative, data, sha256, **metadata):
    target = output / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("xb") as stream:
        stream.write(data)
    if digest(target) != sha256:
        raise ValueError(f"El archivo copiado no coincide con su SHA-256: {relative}")
    rows.append(dict(archivo=relative, sha256=sha256, hospedero="Persea americana", **metadata))


def intake(archive, output):
    with archive.open("rb") as stream:
        if hashlib.file_digest(stream, "md5").hexdigest() != ZENODO_MD5:
            raise ValueError("El archivo ZIP no coincide con el checksum publicado por Zenodo.")
    output.mkdir(parents=True)
    rows = []
    casma_group = next(
        row["grupo_origen"] for row in read_rows(COLLECTION / "experimentos/v1/manifest.csv")
        if row["tipo"] == "original" and row["archivo_original"] == f"con_queresa/{CASMA_REFERENCE}"
    )
    documented_groups = {**LATANIA, CASMA_REFERENCE: casma_group}
    for source in read_rows(COLLECTION / "manifest.csv"):
        original = source["archivo"]
        name = Path(original).name
        if source["clase"] != "con_queresa" and source["etiqueta_fuente"] != "Good":
            continue
        approved = name in documented_groups
        group = documented_groups.get(name)
        if approved:
            if not source["etiqueta_fuente"].startswith("Hemiberlesia lataniae"):
                raise ValueError(f"Especie de referencia incompatible: {original}")
            target = f"referencias_documentadas/possible_scale/{name}"
            reason = "Especie y fruto documentados. Referencia histórica fuera de Naval de Huaral."
        else:
            target = f"pendientes_validacion/inventario_previo/{name}"
            if name.startswith("uns_anexo"):
                group = casma_group
                reason = "Otra especie de queresa identificada. Compatibilidad con el alcance sin confirmar."
            elif name.startswith("biovision"):
                group = "biovision_guia"
                reason = "Queresa sobre fruto de palta. La foto no identifica especie."
            else:
                group = "harvard_lote_good"
                reason = "Good es una categoría visual de calidad. Sin verificación sanitaria suficiente."
        data = (COLLECTION / original).read_bytes()
        sha, _, _ = image_hashes(data)
        if sha != source["sha256"]:
            raise ValueError(f"SHA-256 distinto del catálogo: {original}")
        species = ("Hemiberlesia lataniae" if approved else "Fiorinia fioriniae"
                   if name.startswith("uns_anexo") else "")
        stage_image(output, rows, target, data, sha,
                    estado="referencia_documentada" if approved else "pendiente",
                    clase_modelo="possible_scale" if approved else "",
                    etiqueta_fuente=source["etiqueta_fuente"], organo="fruto",
                    especie_queresa_documentada=species, variedad=source["variedad"], lugar=source["lugar"],
                    fuente=source["fuente"], autoria=source["autores"], licencia=source["licencia"],
                    id_origen=original, grupo_origen=group, observaciones=reason)

    seen_bytes, seen_pixels = {}, {}
    stats = Counter()
    excluded = []
    with ZipFile(archive) as z:
        for member in sorted(z.namelist()):
            match = HEALTHY_MEMBER.fullmatch(member)
            if not match:
                continue
            stats["healthy_listados"] += 1
            data = z.read(member)
            try:
                sha, pixels, alpha = image_hashes(data)
            except (OSError, ValueError):
                stats["corruptos"] += 1
                excluded.append((member, hashlib.sha256(data).hexdigest(), "", "imagen_no_decodificable"))
                continue
            same = seen_bytes.get(sha) or seen_pixels.get(pixels)
            if same:
                stats["duplicados_exactos"] += 1
                excluded.append((member, sha, same, "bytes_o_pixeles_iguales"))
                continue
            seen_bytes[sha] = seen_pixels[pixels] = member
            stats["con_transparencia"] += alpha
            stage_image(output, rows, f"pendientes_validacion/zenodo_rungwe/{match[1]}", data, sha,
                        estado="pendiente", clase_modelo="", etiqueta_fuente="HEALTHY", organo="hoja",
                        lugar="Rungwe, Mbeya, Tanzania", fuente=ZENODO_RECORD, autoria="Cha Tun Mbi",
                        licencia="CC BY 4.0", id_origen=f"zenodo:22645784:{member}",
                        grupo_origen="zenodo_22645784_sin_unidades",
                        observaciones="Lote editado, sin nivel de unidad productiva ni confirmación Naval de Huaral.")
    if not stats["healthy_listados"]:
        raise ValueError("El ZIP no contiene la clase HEALTHY esperada.")
    with (output / "manifest.csv").open("x", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    with (output / "exclusiones.csv").open("x", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(("id_origen", "sha256", "representante_id_origen", "motivo"))
        writer.writerows(excluded)
    summary = {"archivos_por_estado": dict(Counter(r["estado"] for r in rows)), "zenodo": dict(stats),
               "admitidas_entrenamiento_principal": 0, "admitidas_prueba_campo": 0,
               "zip_sha256": digest(archive)}
    (output / "resumen.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("zenodo_zip", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    intake(args.zenodo_zip.resolve(), args.output.resolve())
