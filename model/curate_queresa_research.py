"""Build a research supplement while keeping the REQ-02 field manifest separate."""

import argparse
import csv
import json
import shutil
from pathlib import Path

from PIL import Image, ImageOps

from prepare_experimental_dataset import digest, read_rows


FIGURE_SHA256 = "0e77881e0b3a0dbb701ab68ca036c04ceae607cc727f80655eba9f50c69f9b8d"
PANEL = (28, 30, 855, 439)
FIELDS = (
    "archivo", "clase_modelo", "hospedero", "especie", "organo", "variedad", "procedencia",
    "fuente", "evidencia_de_imagen", "autoria", "licencia", "sha256", "id_origen", "grupo_origen",
    "unidad_productiva", "particion_historica", "uso", "disposicion", "archivo_fuente_sha256",
)


def write_rows(path, fields, rows):
    with path.open("x", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def dhash(image):
    values = (ImageOps.exif_transpose(image).convert("L")
              .resize((9, 8), Image.Resampling.LANCZOS).get_flattened_data())
    return sum((values[y * 9 + x] > values[y * 9 + x + 1]) << (y * 8 + x)
               for y in range(8) for x in range(8))


def curate(figure, intake, historical, output):
    if digest(figure) != FIGURE_SHA256:
        raise ValueError("La figura descargada difiere de la figura cuya leyenda se verificó.")
    history = read_rows(historical / "manifest.csv")
    if len(history) != 900 or len({row["sha256"] for row in history}) != 900:
        raise ValueError("El inventario histórico no tiene los 900 hashes esperados.")
    originals = [r for r in history if r["tipo"] == "original"]
    if len(originals) != 350:
        raise ValueError("Número de originales históricos incompatible.")
    history_by_hash = {row["sha256"]: row for row in history}
    references = [r for r in read_rows(intake / "manifest.csv") if r["estado"] == "referencia_documentada"]
    if len(references) != 3:
        raise ValueError("El inventario anterior debe aportar las tres referencias documentadas.")
    for reference in references:
        old = history_by_hash.get(reference["sha256"])
        if (old is None or old["tipo"] != "original" or old["clase"] != "con_queresa"
                or reference["hospedero"] != "Persea americana"
                or reference["especie_queresa_documentada"] != "Hemiberlesia lataniae"
                or digest(intake / reference["archivo"]) != reference["sha256"]):
            raise ValueError(f"Referencia histórica incompatible: {reference['id_origen']}")
    # The source figure is a montage. Only the top-left panel is latania on avocado.
    with Image.open(figure) as image:
        panel = image.crop(PANEL).convert("RGB")
    rotated = [panel.rotate(angle, expand=True) for angle in (0, 90, 180, 270)]
    fingerprint = [dhash(view) for view in (*rotated, *(ImageOps.mirror(view) for view in rotated))]
    distances = []
    for row in originals:
        with Image.open(historical / row["archivo"]) as image:
            reference = dhash(image)
        distances.append((min((reference ^ value).bit_count() for value in fingerprint), row["archivo"]))
    near = [{"distancia_dhash": distance, "archivo": name}
            for distance, name in sorted(distances) if distance <= 6]

    output.mkdir(parents=True)
    research = output / "investigacion"
    research.mkdir()
    field = output / "req02"
    field.mkdir()
    rows = []
    for reference in references:
        name = Path(reference["archivo"]).name
        row = history_by_hash[reference["sha256"]]
        shutil.copyfile(intake / reference["archivo"], research / name)
        rows.append({
            "archivo": name, "clase_modelo": "possible_scale", "hospedero": reference["hospedero"],
            "especie": reference["especie_queresa_documentada"], "organo": "fruto",
            "variedad": reference["variedad"], "procedencia": reference["lugar"],
            "fuente": reference["fuente"], "evidencia_de_imagen": "Referencia documentada del inventario histórico",
            "autoria": reference["autoria"], "licencia": reference["licencia"],
            "sha256": reference["sha256"], "id_origen": reference["id_origen"],
            "grupo_origen": row["grupo_origen"], "particion_historica": row["particion"],
            "uso": "referencia_histórica", "disposicion": "Ya incluida en la corrida histórica. No mueve de partición.",
        })
    name = "stocks_evans_2017_panel_1.png"
    panel_path = research / name
    panel.save(panel_path)
    panel_sha = digest(panel_path)
    if panel_sha in history_by_hash or near:
        folder = output / "pendientes_validacion"
        folder.mkdir()
        panel_path.rename(folder / name)
        disposition = "Posible repetición del inventario, sin contar como nueva referencia."
    else:
        rows.append({
            "archivo": name, "clase_modelo": "possible_scale", "hospedero": "Persea americana",
            "especie": "Hemiberlesia lataniae", "organo": "fruto", "variedad": "Hass",
            "procedencia": "Intercepción en Florida, EE. UU.; unidad productiva sin identificar",
            "fuente": "https://www.jstor.org/stable/26358920",
            "evidencia_de_imagen": "https://www.academia.edu/figures/30588676/figure-1-scale-insects-on-intercepted-hass-avocado-latania",
            "autoria": "Ian C. Stocks; Gregory A. Evans", "licencia": "CC BY-NC 4.0",
            "sha256": panel_sha, "id_origen": "doi:10.1653/024.100.0244:panel1",
            "grupo_origen": "stocks_evans_2017_intercepcion_florida_panel1",
            "uso": "referencia_documentada_no_entrenar",
            "disposicion": "Recorte del montaje al panel 1; flecha y número editoriales, macro del pedúnculo.",
            "archivo_fuente_sha256": FIGURE_SHA256,
        })
        disposition = rows[-1]["disposicion"]
    write_rows(research / "manifest.csv", FIELDS, rows)
    write_rows(field / "manifest.csv", ("photo", "label", "unit", "split", "quality_ok",
                                        "sha256", "variedad", "lugar", "validacion_agronomica"), [])
    result = {
        "originales_históricos_comparados_dhash": len(distances),
        "hashes_históricos_comparados": len(history_by_hash),
        "coincidencia_sha256": panel_sha in history_by_hash,
        "posibles_duplicados_dhash_6": near,
        "distancia_dhash_minima": min(distance for distance, _ in distances),
        "referencias_positivas_nuevas": len(rows) - len(references),
        "nuevas_sanas": 0, "nuevas_entrenables": 0, "muestras_req02": 0,
        "grupos_de_fuente_nuevos": len(rows) - len(references),
        "unidades_productivas_nuevas_verificadas": 0,
        "panel_sha256": panel_sha, "fuente_sha256": FIGURE_SHA256, "panel_xyxy": PANEL,
        "disposicion": disposition,
    }
    (output / "resumen.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                                        encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("figure", "intake", "historical", "output"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    curate(args.figure, args.intake, args.historical, args.output)
