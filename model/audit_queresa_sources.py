"""Extend the research catalogue with a protected historical study group."""

import argparse
import hashlib
import io
import json
import re
import shutil
from collections import Counter
from pathlib import Path

from PIL import Image, ImageOps

from curate_queresa_research import FIELDS, dhash, write_rows
from prepare_experimental_dataset import digest, read_rows


HOST = re.compile(r"\b(persea|avocado|palto|palta|aguacate)\b", re.IGNORECASE)
HOST_FIELDS = ("description", "ofvs", "associatedTaxa", "host", "occurrenceRemarks",
               "fieldNotes", "dynamicProperties", "media", "photos")
MOTUPE_METADATA = "https://alicia.concytec.gob.pe/vufind/Record/UPRG_250e423810ef2cbb68b691bf52ea2e2a/Details"
OFFICIAL_MD5 = "b02457fa0fb3d00da433218f2388f3a5"
MOTUPE = (
    (18, 167, 1073, "presencia de H lataniae", "hoja", "campo_documentado"),
    (19, 167, 1077, "H. lataniae afectando el envés", "hoja", "campo_documentado"),
    (20, 167, 1078, "Muestras de infestación de la plaga en hojas", "hoja", "campo_documentado"),
    (21, 167, 1074, "Muestra de queresa presente en", "hoja", "campo_documentado"),
    (23, 167, 1076, "Muestras evaluadas en", "hoja", "pendiente"),
    (24, 168, 1080, "Hoja infestada con H. lataniae", "hoja", "laboratorio_documentado"),
    (31, 169, 1090, "Fruto infestado por H. lataniae", "fruto", "laboratorio_documentado"),
)


def search_catalogues(sources):
    counts, leads = {}, []
    for mode, names in (
        ("inat", ("inat_lat_all.json",)),
        ("gbif", ("gbif_media.json", "gbif_media_300.json", "gbif_media_600.json")),
    ):
        found = {}
        total = None
        for name in names:
            page = json.loads((sources / name).read_text(encoding="utf-8-sig"))
            total = page.get("count", page.get("total_results"))
            for record in page["results"]:
                found[record.get("key") or record["id"]] = record
        if len(found) != total:
            raise ValueError(f"El censo de {mode} no cubre las páginas reportadas.")
        for record_id, record in found.items():
            fields = {key: record[key] for key in HOST_FIELDS if key in record}
            if HOST.search(json.dumps(fields, ensure_ascii=False)):
                photos = record.get("photos", record.get("media", []))
                leads.append({"catalogo": mode, "id": record_id, "grados": record.get("quality_grade"),
                              "descripcion": record.get("description"), "fotos": [
                                  {"id": p.get("id"), "licencia": p.get("license_code", p.get("license"))}
                                  for p in photos]})
        counts[mode] = len(found)
    return counts, leads


def run(sources, pdf, original, dataset, output):
    import pymupdf
    from pypdf import PdfReader

    counts, leads = search_catalogues(sources)
    historical = read_rows(dataset / "manifest.csv")
    if len(historical) != 900:
        raise ValueError("El manifiesto histórico no contiene 900 filas.")
    protected = next(r for r in historical if r["archivo_original"] == "con_queresa/unprg_foto22.jpg")
    if protected["particion"] != "test" or protected["grupo_origen"] != "unprg_motupe":
        raise ValueError("El grupo de prueba de Motupe cambió.")
    prior = read_rows(original / "investigacion" / "manifest.csv")
    old_hashes = {r["sha256"] for r in [*historical, *prior]}
    historical_hashes = {h["sha256"] for h in historical}
    pool = []
    for row in (r for r in historical if r["tipo"] == "original"):
        with Image.open(dataset / row["archivo"]) as image:
            pool.append((row["archivo"], dhash(image)))
    for row in (r for r in prior if r["sha256"] not in historical_hashes):
        with Image.open(original / "investigacion" / row["archivo"]) as image:
            pool.append((row["archivo"], dhash(image)))

    # Reproduce the extractor that was used to create the historical file.
    old_extraction = PdfReader(pdf).pages[167].images
    old_photo = next(img.data for img in old_extraction if img.name == "Image1075.jpg")
    if hashlib.sha256(old_photo).hexdigest() != protected["sha256"]:
        raise ValueError("La foto 22 del PDF no coincide con la positiva de prueba histórica.")
    output.mkdir(parents=True)
    research, pending, field = (output / name for name in ("investigacion", "pendientes_validacion", "req02"))
    for directory in research, pending, field:
        directory.mkdir()
    for row in prior:
        shutil.copyfile(original / "investigacion" / row["archivo"], research / row["archivo"])
    shutil.copyfile(original / "req02" / "manifest.csv", field / "manifest.csv")
    pdf_sha = digest(pdf)
    with pdf.open("rb") as stream:
        official_copy = hashlib.file_digest(stream, "md5").hexdigest() == OFFICIAL_MD5
    admitted, held, review = [], [], []
    with pymupdf.open(pdf) as doc:
        cover = doc[0].get_text()
        if not all(term in cover for term in ("Coronado Tuñoque", "Sandoval Raymundo", "Persea americana")):
            raise ValueError("La portada no corresponde al estudio documentado.")
        for number, page, xref, anchor, organ, status in MOTUPE:
            caption = " ".join(doc[page].get_text().split())
            if f"Foto {number}." not in caption or anchor not in caption:
                raise ValueError(f"No se confirmó el pie de la foto {number}.")
            media = doc.extract_image(xref)
            data = media["image"]
            sha = hashlib.sha256(data).hexdigest()
            name = f"unprg_motupe_foto{number}.{media['ext']}"
            with Image.open(io.BytesIO(data)) as image:
                image.load()
                turns = [image.rotate(angle, expand=True) for angle in (0, 90, 180, 270)]
                fingerprints = [dhash(view) for view in (*turns, *(ImageOps.mirror(v) for v in turns))]
                preview_hash = fingerprints[0]
            near = [{"archivo": reference, "distancia": distance}
                    for reference, value in pool
                    if (distance := min((value ^ f).bit_count() for f in fingerprints)) <= 6]
            exact = sha in old_hashes
            pool.append((name, preview_hash))
            old_hashes.add(sha)
            unresolved = status == "pendiente" or exact or bool(near)
            usage = "pendiente_metadatos_o_duplicado" if unresolved else "referencia_grupo_reservado_no_entrenar"
            notes = "Grupo Motupe, protegido por la foto 22. Sin unidad distinta demostrada."
            notes += " CC BY-SA 4.0 en la ficha institucional."
            if not official_copy:
                notes += " El PDF local no coincide byte a byte con el depósito. Revisar copia antes de redistribuir."
            new = {
                "archivo": name, "clase_modelo": "" if unresolved else "possible_scale",
                "hospedero": "Persea americana", "especie": "" if status == "pendiente" else "Hemiberlesia lataniae",
                "organo": organ, "variedad": "Hass según la ficha histórica del lote",
                "procedencia": "Plantaciones del Sol, Motupe, Lambayeque, Perú",
                "fuente": MOTUPE_METADATA, "evidencia_de_imagen": f"Foto {number}, p. {page - 22}, xref {xref}",
                "autoria": "Luz Madani Coronado Tuñoque; María Belú Sandoval Raymundo",
                "licencia": "CC BY-SA 4.0 (ficha de la tesis)", "sha256": sha,
                "id_origen": f"unprg:9602:foto{number}", "grupo_origen": protected["grupo_origen"],
                "uso": usage, "disposicion": notes, "archivo_fuente_sha256": pdf_sha,
            }
            target = pending if unresolved else research
            (target / name).write_bytes(data)
            (held if unresolved else admitted).append(new)
            review.append({"foto": number, "tipo": status, "sha256": sha, "exacto": exact, "dhash_le6": near})

    write_rows(research / "manifest.csv", FIELDS, prior + admitted)
    write_rows(pending / "manifest.csv", FIELDS, held)
    report = {"censos": counts, "coincidencias_textuales_hospedero": leads,
              "pdf_motupe_sha256": pdf_sha, "pdf_coincide_md5_deposito": official_copy,
              "foto_22_exacta_al_test": True, "revision_por_foto": review,
              "nuevas_referencias_por_tipo": dict(Counter(r["tipo"] for r in review
                                                         if r["sha256"] in {a["sha256"] for a in admitted})),
              "nuevas_sanas": 0, "nuevos_grupos_independientes": 0, "nuevas_entrenables": 0,
              "nuevas_req02": 0}
    (output / "resumen.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("sources", "pdf", "original", "dataset", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    run(args.sources, args.pdf, args.original, args.dataset, args.output)
