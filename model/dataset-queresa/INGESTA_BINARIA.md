# CropScan · Ingesta binaria y procedencia

El entrenamiento principal y la evaluación de REQ-02 corresponden a hojas y frutos de palta Naval de Huaral. La curación aplica las dos únicas clases del modelo:

| Índice y etiqueta | Evidencia para aceptar la imagen |
| --- | --- |
| 0 · `no_visible_signs` | Hoja o fruto de *Persea americana*, sanidad documentada y ausencia de daño visible atribuible a patógenos u otras plagas. La categoría comercial `Good`, la ausencia de una única enfermedad y las puntuaciones de la CNN son insuficientes por sí solas. |
| 1 · `possible_scale` | Hoja o fruto de *Persea americana* con identificación documentada de queresa. Prioridad para *Hemiberlesia lataniae*. Otra especie requiere evidencia del hospedero y compatibilidad con el alcance aprobado. |

Las fotos con otros hospederos, plagas o enfermedades se descartan. Las manchas y cicatrices inespecíficas no permiten asignar clase. Los registros dudosos tienen `clase_modelo` vacía y se guardan en `pendientes_validacion/`. Cada foto conservada registra fuente, hospedero, órgano, taxón cuando aplica, licencia, SHA-256, identificador del archivo, grupo de procedencia y unidad productiva si consta. La ausencia de unidad documentada se conserva como dato vacío.

## Resultado de esta ingesta

| Resultado | Archivos | Disposición |
| --- | ---: | --- |
| *H. lataniae* sobre fruto de palta documentado | 3 | Referencias históricas disponibles en el proyecto, fuera de Naval de Huaral. |
| Hojas rotuladas `HEALTHY` por la fuente de Rungwe, Tanzania | 1 796 | Pendientes y sin etiqueta del modelo. |
| Registros del inventario previo con evidencia incompleta para esta ingesta | 10 | Pendientes y sin etiqueta del modelo. |
| Admitidos al entrenamiento principal o a la prueba de campo | 0 | Sin evidencia suficiente de variedad, ubicación y validación de campo. |

El ZIP de Zenodo se descargó y su MD5 coincidió con el depositado por la fuente. Solo se extrajo `HEALTHY`. Las 1 796 imágenes se decodificaron, presentaron transparencia y no tuvieron duplicados exactos por bytes o píxeles intralote. La revisión visual de 16 miniaturas confirmó el recorte de fondo y mostró cambios de color cuya causa queda sin verificar. La fuente describe capturas en campo, pero el ZIP curado no vincula cada imagen a una hoja original, un árbol ni una parcela. No se puede contar este lote como 1 796 muestras independientes. Se mantuvo un grupo de procedencia común. [Zenodo, registro original](https://zenodo.org/records/22645784) · [Licencia CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

Las tres referencias positivas verificadas son `uns_anexo1_C.jpg` (Hass de Casma), `unprg_foto22.jpg` (Hass de Motupe) y `queensland_figura9_1968.png` (fruto joven, variedad sin documentar). Se copiaron con sus bytes originales. Los diez pendientes históricos son dos fotos de *Fiorinia fioriniae* cuya inclusión en el alcance aún requiere confirmación, una foto de Biovision que indica escamas en palta sin identificación específica y siete frutos clasificados como `Good` por Harvard Dataverse. [Anexo 1 de Casma](https://repositorio.uns.edu.pe/bitstream/handle/20.500.14278/4030/52519.pdf) · [Tesis de Motupe](https://repositorio.unprg.edu.pe/handle/20.500.12893/9602?show=full) · [Figura 9 de Queensland](https://era.dpi.qld.gov.au/id/eprint/13249/1/QJAAS_25%5B2%5D_1968_pp39-56_brimblecombe.pdf) · [Catálogo histórico de licencias](README.md).

### Fuentes contrastadas sin incorporación

| Fuente | Evidencia y decisión |
| --- | --- |
| UC IPM | La ficha de David Rosen identifica *H. lataniae* sobre fruto de palta. La política de fotografías exige autorización escrita para reutilizarlas en conjuntos electrónicos. Se conservó el enlace. [Ficha](https://ipm.ucanr.edu/PMG/H/I-HO-HLAT-CD.002.html) · [Política](https://ipm.ucanr.edu/GENERAL/copyright.html). |
| Kondo y Muñoz, figura de Colombia | La figura contiene distintos hospederos y especies, incluida cochinilla harinosa. Los paneles de *H. cyanophylli* documentan escamas sobre palta. Quedan como referencia de otra especie, sin incorporar el montaje. [Figura y leyenda](https://zenodo.org/records/4645811). |
| Wikimedia, observación 63531062 | La ficha identifica *H. lataniae* y tiene CC0. No documenta que el hospedero de esa foto sea palta. [Ficha y licencia](https://commons.wikimedia.org/wiki/File:Hemiberlesia_lataniae_-_inat_63531062.jpg). |
| Catalogación de Arequipa | El estudio reúne palta, olivo y vid. La presencia de la especie en el estudio no acredita el hospedero de cada fotografía de identificación. [Publicación](https://pmc.ncbi.nlm.nih.gov/articles/PMC12587173/). |
| Mendeley, K-Kotagiri | El registro declara 219 muestras sanas en un conjunto mixto. El índice respondió sin archivos utilizables para seleccionar y comprobar esa clase. [Registro de Mendeley](https://data.mendeley.com/datasets/6zy6wxhf2v/1). |
| Avocado-DB | El repositorio describe 342 vistas de 19 frutos y datos de masa. Carece de una etiqueta sanitaria por fruto que sustente la clase sana. [Registro de Mendeley](https://data.mendeley.com/datasets/b2d83zft4s/1). |

## Archivos y reproducción

La salida local está en `.tooling/dataset-binario-curado/` e incluye `manifest.csv`, `resumen.json`, `exclusiones.csv` y las carpetas indicadas. Para reproducir, descargar `AVOCADO-LEAF-DATASET.zip` del [registro de Zenodo](https://zenodo.org/records/22645784), usar Pillow según [las dependencias del proyecto](../experiments/requirements.txt) y ejecutar con una salida nueva.

```powershell
python model/curate_binary_intake.py .tooling/ingesta-binaria/AVOCADO-LEAF-DATASET.zip .tooling/dataset-binario-curado-repeticion
```

Los experimentos previos conservan sus etiquetas, fotos, particiones y métricas como evidencia histórica. Para REQ-02 aún faltan positivos y sanas de Naval de Huaral con revisión agronómica e identificadores de unidades productivas. Las particiones para entrenamiento, validación y la prueba reservada deben definirse por unidad antes de ajustar el modelo. El recall ≥85 % y el F1 macro ≥0,85 siguen pendientes de demostrar.
