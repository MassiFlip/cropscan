# CropScan · Segunda búsqueda de queresa documentada

## Resultado

| Uso | Sanas nuevas | Imágenes nuevas con queresa | Grupos independientes nuevos |
| --- | ---: | ---: | ---: |
| Referencia de investigación | 0 | 6, cuatro de campo y dos de laboratorio | 0 |
| Entrenamiento experimental | 0 | 0 | 0 |
| Validación de campo REQ-02 | 0 | 0 | 0 |

Las seis fotos son nuevas en el catálogo, pero proceden del **mismo grupo Motupe que contiene la única positiva de la prueba histórica**. Se conservaron como referencias documentadas excluidas del entrenamiento y de cualquier evaluación nueva. Una séptima foto quedó en `pendientes_validacion/` sin etiqueta del modelo. No se descargaron nuevos lotes de sanas.

## Las referencias anteriores

Casma y Queensland ya estaban en entrenamiento y la foto 22 de Motupe estaba en prueba. El hospedero y la especie están documentados, pero las referencias no corresponden a Naval de Huaral con evaluación agronómica verificable por unidad. Casma conserva la licencia CC BY-NC-ND 3.0 US y no se redistribuyen derivados. Queensland se mantiene como referencia histórica. Motupe conserva su partición histórica. El catálogo conserva además el panel de Stocks y Evans bajo CC BY-NC 4.0, como referencia editorial de Florida. [Primera búsqueda y fuentes](BUSQUEDA_QUERESA.md).

## Tesis de Motupe

Se comprobaron la portada, la entidad hospedera, los pies de foto y las posiciones de las imágenes en las páginas 145–147. La foto 22 de la copia local, extraída con el procedimiento histórico, tiene el mismo SHA-256 que la positiva de prueba. Las otras imágenes fueron extraídas de los elementos incrustados en el PDF a sus dimensiones, sin generar aumentos.

| Fotos | Evidencia | Disposición |
| --- | --- | --- |
| 18, 19, 20, 21 | Hojas y recolección en campo en el anexo dedicado a *Hemiberlesia lataniae*. La foto 21 muestra el envés en campo. | Referencias del grupo protegido `unprg_motupe`. |
| 24, 31 | Hoja y fruto con *H. lataniae* documentados en laboratorio. | Referencias de laboratorio del mismo grupo. |
| 23 | Muestras de hojas evaluadas en laboratorio. El pie no identifica individualmente las muestras. | Pendiente, con etiqueta del modelo vacía. |

La ficha institucional declara **CC BY-SA 4.0**. Se conserva esa atribución en el manifiesto junto a la salvedad de que el PDF local es una copia con un hash distinto del depósito institucional. La edición exacta no pudo cotejarse descargando el depósito durante esta búsqueda. Los archivos quedaron en el espacio local. [Metadatos, autoría y licencia de UNPRG](https://alicia.concytec.gob.pe/vufind/Record/UPRG_250e423810ef2cbb68b691bf52ea2e2a/Details).

Para las siete imágenes se verificaron decodificación y SHA-256. Se compararon contra los 900 hashes históricos, las cuatro referencias inventariadas y las demás imágenes nuevas. El cribado de similitud con dHash (hasta seis bits de diferencia, con giros y reflejos) comparó con los 350 originales históricos, el panel de Florida y las imágenes nuevas ya procesadas. No se hallaron coincidencias exactas ni candidatos en ese cribado. Los pies de foto carecen de identificadores individuales de fecha, sesión, hoja, árbol o bloque suficientes para separar adquisiciones. Se retuvo el único grupo de estudio compartido como control de fuga.

## Fuentes adicionales revisadas

- **iNaturalist.** Se recorrieron las 31 observaciones con fotos devueltas para el taxón [*H. lataniae*](https://www.inaturalist.org/taxa/330222-Hemiberlesia-lataniae). El filtro de texto local encontró una mención explícita de una hoja de aguacate. El registro 113095799 tiene grado casual y la foto 191186298 figura con derechos reservados, sin licencia abierta. Quedó como pista de metadatos, sin importar la foto. [Registro](https://www.inaturalist.org/observations/113095799).
- **GBIF.** Se recorrieron las tres páginas con 680 registros de imagen para el [taxón 2083970](https://api.gbif.org/v1/species/2083970). No se encontró una mención de palta en los campos de hospedero, notas de observación o metadatos multimedia revisados. Este cribado se limita a los campos disponibles en la respuesta y no descarta que otras colecciones tengan fotos válidas.
- **UNSA, Majes.** La tesis documenta trabajo de campo en el fundo Pampa Baja. El repositorio no entregó el PDF durante las comprobaciones. La ficha registra CC BY-NC-ND 2.5 PE. Se conserva como pista de un grupo potencialmente distinto, sin foto verificada. [Registro de Caso Ticona](https://alicia.concytec.gob.pe/vufind/Record/UNSA_66d633462051d874b94190e0c55aa913/Details).
- **INIA, Chile.** La ficha de manejo identifica *H. lataniae* en fruto y pedúnculo, pero los derechos de reutilización de esa foto no se confirmaron. Se conservó la referencia. [Ficha agrícola](https://biblioteca.inia.cl/server/api/core/bitstreams/4437d528-87b2-4a57-aaee-e49b110c42f6/content).
- **Hort Innovation, Australia.** La imagen de la especie corresponde a lichi en el manual especializado. Se excluyó por hospedero. [Manual](https://era.dpi.qld.gov.au/id/eprint/9527/1/final-report--ly20001.pdf).

## Separación de conjuntos y próxima corrida

`.tooling/dataset-queresa-investigacion-v2/investigacion/manifest.csv` reúne **diez referencias positivas** de cuatro grupos documentales. Las seis nuevas son del grupo ya existente de Motupe. `pendientes_validacion/manifest.csv` registra la foto 23. `req02/manifest.csv` se conservó vacío. El archivo `resumen.json` registra el censo, las licencias observadas, los hashes y las comprobaciones por foto.

No se preparó otro ajuste de la CNN con estas fotos porque incorporaría un grupo ligado a la prueba ya utilizada. Para un ajuste exploratorio con la CNN existente hacen falta originales con licencia clara, capturas de ambas clases en condiciones comparables y grupos nuevos que permitan reservar validación sin reutilizar Motupe. **REQ-02 sigue pendiente** de positivos y sanas de palta Naval de Huaral con identificación de unidad productiva, etiqueta agronómica verificable y un test reservado ajeno al ajuste. No se alteraron la prueba histórica, el modelo ni sus métricas.
