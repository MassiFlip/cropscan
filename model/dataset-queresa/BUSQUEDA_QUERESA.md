# CropScan · Búsqueda focalizada de queresa sobre palta

La [ampliación del catálogo](AMPLIACION_QUERESA.md) revisa observaciones de iNaturalist y GBIF, y documenta seis imágenes nuevas vinculadas al grupo de Motupe.

## Resultado

| Categoría | Nuevas sanas | Nuevas con queresa | Grupos nuevos |
| --- | ---: | ---: | --- |
| Referencias documentadas para investigación | 0 | 1 panel de una fotografía publicada | 1 grupo de procedencia documental |
| Fotografías originales admitidas para una nueva corrida | 0 | 0 | 0 |
| Validación de campo REQ-02 | 0 | 0 | 0 unidades productivas verificadas |

No se descargaron nuevos lotes de sanas. La referencia nueva muestra hembras adultas de *Hemiberlesia lataniae* sobre el tejido de un fruto Hass interceptado en Florida. Stocks y Evans identifican especie y hospedero en la leyenda. La revista documenta licencia CC BY-NC 4.0, que se conserva con la atribución y la indicación del recorte. La parcela del espécimen no consta. El panel conserva una flecha y un número editoriales. Se conservó como referencia de investigación no comercial, fuera del entrenamiento y de la validación agronómica. [Artículo y licencia](https://www.jstor.org/stable/26358920) · [Figura subida por un autor](https://www.academia.edu/figures/30588676/figure-1-scale-insects-on-intercepted-hass-avocado-latania) · [Términos CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/).

## Las tres referencias anteriores

| Foto | Evidencia y procedencia | Partición histórica | Motivo para mantenerla fuera de REQ-02 |
| --- | --- | --- | --- |
| `uns_anexo1_C.jpg` | *H. lataniae* en fruto Hass de Casma. CC BY-NC-ND 3.0 US. | Entrenamiento | El original ya se usó para entrenar. La licencia restringe redistribuir derivados. Variedad y localidad fuera del alcance de campo. [Anexo 1](https://repositorio.uns.edu.pe/bitstream/handle/20.500.14278/4030/52519.pdf). |
| `unprg_foto22.jpg` | *H. lataniae* en fruto Hass, Motupe. CC BY-SA 4.0. | Prueba | Es la positiva del test histórico y ya se examinó. Mantiene su partición. [Tesis de Motupe](https://repositorio.unprg.edu.pe/handle/20.500.12893/9602?show=full). |
| `queensland_figura9_1968.png` | *H. lataniae* en fruto joven, Queensland. La ficha histórica registra el vencimiento del copyright estatal. | Entrenamiento | Registro histórico sin identificación de unidad productiva ni confirmación de la variedad Naval. [Figura 9](https://era.dpi.qld.gov.au/id/eprint/13249/1/QJAAS_25%5B2%5D_1968_pp39-56_brimblecombe.pdf). |

La exclusión anterior fue del conjunto de campo. Las tres siguen siendo referencias válidas de especie y hospedero. Ninguna aporta una nueva observación de Naval de Huaral. [Catálogo histórico](README.md) · [Primera ingesta](INGESTA_BINARIA.md).

## Revisión de otras fuentes

| Fuente | Hallazgo | Disposición |
| --- | --- | --- |
| UC IPM, David Rosen | Dos fichas vinculan *H. lataniae* a fruto de aguacate. La política de fotografías exige permiso escrito para su distribución en conjuntos electrónicos. | Referencias enlazadas y pendientes de permiso. [Frutos en árbol](https://ipm.ucanr.edu/PMG/H/I-HO-HLAT-CD.002.html) · [Macro](https://ipm.ucanr.edu/PMG/H/I-HO-HLAT-CO.013.html) · [Política](https://ipm.ucanr.edu/GENERAL/copyright.html). |
| INIA, manejo de escamas en palto | La figura 8-112 identifica la especie en la zona peduncular del fruto. El capítulo incluye otras escamas además de la especie objetivo. | La autorización de uso de la fotografía no se confirmó. Quedó como enlace. [Capítulo de origen](https://www.avocadosource.com/books/ripa2008/Ripa_Chapter_08f.pdf). |
| Universidad Autónoma Chapingo | Se descargó la tesis de Iturbide Silverio sobre *H. lataniae* en Hass y se revisaron visualmente sus 72 páginas escaneadas. | No se encontró una foto de hoja o fruto con identificación individual utilizable. [Registro institucional](https://repositorio.chapingo.edu.mx/items/650f530f-9056-4897-b3c4-1725bafb43ce). |
| Histología de aguacate Hass, INIFAP | Las figuras pertinentes son cortes microscópicos y parte del material se identifica a nivel de género. | Fuera del formato de fotografías de fruto u hoja del MVP. [Publicación](https://cienciasagricolas.inifap.gob.mx/index.php/agricolas/es/article/view/1172). |
| CIREN, ficha de escama latania | La fotografía muestra la especie sobre una ramilla de palmilla. | Hospedero distinto de palta. [Publicación](https://bibliotecadigital.ciren.cl/server/api/core/bitstreams/b5374c0f-c055-4117-84a0-1d4f771cfe2d/content). |
| Investigaciones de México sobre distribución espacial | La figura principal es un mapa de densidades por huerto. Estudiar la plaga en Hass no acredita el contenido de una foto individual. | Evidencia bibliográfica, sin foto incorporada. [Publicación](https://www.scielo.org.mx/scielo.php?pid=S2007-40262021000100033&script=sci_arttext). |

## Archivos y comprobaciones

La salida local está en `.tooling/dataset-queresa-investigacion/`. El manifiesto de `investigacion/` registra tres referencias históricas y el panel nuevo, con etiqueta, hospedero, especie, fuente, autoría, licencia, SHA-256, grupo y uso permitido para esta investigación. `req02/manifest.csv` es el inventario de campo vacío con columnas para unidad, partición y evidencia agronómica. `resumen.json` guarda los resultados verificables de la curación. El conjunto de 900 queda como archivo histórico con sus particiones previas.

Se comprobó el hash de la figura de origen y se aisló el panel 1 sin redimensionar ni generar variantes. Se descartaron los demás paneles del montaje. El SHA-256 del panel no aparece entre los 900 hashes históricos. El cribado dHash con giros y reflejos comparó con los 350 originales históricos. La distancia mínima fue 20 y no hubo candidatos con el criterio de revisión de ≤6 bits. Esta comparación detecta similitud visual aproximada. La ausencia de coincidencias no demuestra independencia por árbol, sesión o parcela. La figura nueva cuenta como un grupo documental y una única captura publicada.

Para reconstruir los catálogos con Pillow según las [dependencias](../experiments/requirements.txt), guardar la [figura original subida por el autor](https://figures.academia-assets.com/78249021/figure_001.jpg) y ejecutar en una carpeta de salida nueva. El script valida la imagen contra el hash de la figura cuya leyenda se comprobó.

```powershell
python model/curate_queresa_research.py .tooling/busqueda-queresa/stocks_figura_autor.jpg .tooling/dataset-binario-curado datasets/experimental_900 .tooling/dataset-queresa-investigacion-repeticion
```

## Base para otra corrida y REQ-02

El único hallazgo nuevo es un recorte editorial. Añadirlo como positivo de entrenamiento podría asociar la flecha, el encuadre macro o el estilo de publicación con la clase. El lote de Tanzania sigue separado y no se usó para compensar ese desbalance. No se inició otro entrenamiento. Para preparar el ajuste experimental con la CNN existente se necesitan originales comparables de ambas clases, positivos de distintos grupos de captura y una validación por grupos que permita separar fuente y clase. La prueba histórica queda reservada como referencia descriptiva de las corridas ya hechas.

REQ-02 sigue pendiente. La validación de campo requiere etiquetas de un especialista y unidades productivas documentadas de palta Naval de Huaral para ambas clases. La prueba por unidades debe quedar reservada hasta cerrar el modelo y sus reglas de decisión. El panel nuevo carece de esa evidencia y no aumenta el soporte del recall objetivo de 85 % ni del F1 macro de 0,85.
