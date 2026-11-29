# Auditoría y manifiestos experimentales de CropScan

El [resumen de auditoría](auditoria-403.json) registra 403 archivos revisados antes de incorporar el lote adicional de 22 fotos pendientes. Se identificaron 346 sanas según su fuente, seis con queresa y 51 pendientes de revisión. La [plantilla de validación de campo](validacion_campo_plantilla.csv) queda disponible para documentar futuras muestras con autorización y revisión agronómica.

| Corrida | Archivos | Entrenamiento, sanas / con queresa | Evidencias |
| --- | ---: | ---: | --- |
| CNN v1 | 900 | 358 / 448 | Manifiesto (custodia privada) · [Verificación](v1/verificacion.json) |
| CNN v2 | 810 | 358 / 358 | Manifiesto (custodia privada) · [Resumen del balanceo](v2/RESUMEN_BALANCEO.md) |

Ambos manifiestos documentan los archivos usados, su partición, su grupo y el linaje de los aumentos. Sus rutas son relativas a los datasets de trabajo, que se conservan en `.tooling/dataset-queresa/` del equipo de entrenamiento. La [colección de fuentes](../README.md) identifica las fotografías de referencia, sus licencias y la procedencia de las fotos de Chapingo. Las variantes y las fotos pendientes permanecen en el entorno de trabajo.

## Fotografías del experimento v1 disponibles en GitHub

El siguiente desglose describe la primera publicación de originales. Una publicación posterior agregó el corpus de 900 archivos. La revisión actual del contenido público y los permisos pendientes está en la [auditoría de publicación](../AUDITORIA_PUBLICACION.md).

El índice de imágenes (custodia privada) enlaza las 98 originales del experimento v1 con hash verificado en GitHub. Incluye las ocho de validación, las 86 de prueba y cuatro de entrenamiento.

| Situación de los 900 archivos de v1 | Cantidad |
| --- | ---: |
| Originales accesibles en el repositorio | 98 |
| Variantes de Casma con licencia de origen sin derivados | 444 |
| Archivos de Chapingo sin permiso de redistribución documentado en el catálogo del proyecto | 358 |

Los 358 de Chapingo son 252 originales y 106 variantes. Para publicar los 802 restantes deben documentarse los permisos correspondientes. [Licencia CC BY-NC-ND 3.0 US](https://creativecommons.org/licenses/by-nc-nd/3.0/us/) · Catálogo de procedencia de Chapingo (custodia privada).

[Informe técnico consolidado](../../experiments/INFORME_FINAL_ML.md) · [Preparación de v1](../../experiments/cnn_900_run_01/INFORME.md) · [Comparación v1 y v2](../../experiments/cnn_balanced_run_02/COMPARACION_MODELOS.md).
