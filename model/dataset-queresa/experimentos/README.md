# Auditoría y manifiestos experimentales de CropScan

El [resumen de auditoría](auditoria-403.json) registra 403 archivos revisados antes de incorporar el lote adicional de 22 fotos pendientes. Se identificaron 346 sanas según su fuente, seis con queresa y 51 pendientes de revisión. La [plantilla de validación de campo](validacion_campo_plantilla.csv) queda disponible para documentar futuras muestras con autorización y revisión agronómica.

| Corrida | Archivos | Entrenamiento, sanas / con queresa | Evidencias |
| --- | ---: | ---: | --- |
| CNN v1 | 900 | 358 / 448 | Manifiesto (custodia privada) · [Verificación](v1/verificacion.json) |
| CNN v2 | 810 | 358 / 358 | Manifiesto (custodia privada) · [Resumen del balanceo](v2/RESUMEN_BALANCEO.md) |

Ambos manifiestos documentan los archivos usados, su partición, su grupo y el linaje de los aumentos. Sus rutas son relativas a los datasets de trabajo, que se conservan en `.tooling/dataset-queresa/` del equipo de entrenamiento. La [colección de fuentes](../README.md) identifica las fotografías de referencia, sus licencias y la procedencia de las fotos de Chapingo. Las variantes y las fotos pendientes permanecen en el entorno de trabajo.

[Informe técnico consolidado](../../experiments/INFORME_FINAL_ML.md) · [Preparación de v1](../../experiments/cnn_900_run_01/INFORME.md) · [Comparación v1 y v2](../../experiments/cnn_balanced_run_02/COMPARACION_MODELOS.md).
