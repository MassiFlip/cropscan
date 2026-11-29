# CropScan · Ajuste fino de la corrida 03

**MODELO EXPERIMENTAL — RESULTADOS NO VALIDADOS**

Se continuó el entrenamiento de la CNN existente durante cuatro épocas. La pérdida de validación bajó de **6,461090 a 6,293746** en la segunda época adicional. El entrenamiento se detuvo tras dos épocas sin mejorar y restauró la segunda. El ajuste redujo los falsos positivos de 56 a 55 en la prueba histórica. Se conservó el modelo actual de Android como referencia de la aplicación.

## Datos y punto de partida

- Se verificaron los 900 objetos de imagen materializados por Git LFS, sus SHA-256 y su decodificación. Las 806 imágenes de entrenamiento, 8 de validación y 86 de prueba conservaron las etiquetas y particiones originales. Los 550 aumentos existentes pertenecen a entrenamiento y ningún grupo se comparte entre particiones.
- El archivo Keras inicial se comprobó contra el SHA-256 de la corrida 03. Se cargaron sus pesos sin restaurar el estado del optimizador. Compilar con el nuevo Adam dejó intacta la huella de los tensores. La pérdida de validación inicial reprodujo el valor de la corrida 03.
- Se mantuvo la CNN de 12 690 parámetros, imágenes RGB de 160 × 160, semilla 42, lote 16 y pesos por clase de 1,1257 para sanas y 0,8996 para la clase con queresa. El Adam nuevo usó una tasa de aprendizaje de 0,00001. El máximo fue de cinco épocas adicionales, con `EarlyStopping` sobre `val_loss`, paciencia 2 y restauración del mejor peso. Se ejecutó en CPU con TensorFlow 2.20.0 y Keras 3.15.1.

[Configuración, versiones y hashes](status_publico.json).

## Validación y selección

| Época adicional | Pérdida de entrenamiento | Pérdida de validación | Exactitud de validación |
| --- | ---: | ---: | ---: |
| 0 · modelo inicial | — | 6,461090 | 50 % |
| 1 | 0,00006594 | 6,349181 | 50 % |
| 2 · pesos seleccionados | 0,00005931 | **6,293746** | 50 % |
| 3 | 0,00005515 | 6,342446 | 50 % |
| 4 | 0,00005135 | 6,399876 | 50 % |

La reducción de pérdida entre el modelo inicial y el seleccionado fue de 0,167344 (2,59 %). La exactitud de validación siguió en 4/8 y la de entrenamiento fue del 100 % durante todo el ajuste. La separación entre ambas persistió. El ajuste duró 11,86 s y la corrida completa 45,22 s. La elección de la segunda época se registró antes de cargar imágenes de prueba para evaluación. [Historial CSV](history.csv) · [Curvas](curvas.png).

## Prueba descriptiva y exportación

El checkpoint obtuvo 31 aciertos de 86 (36,05 %), un F1 macro de 0,2784 y una matriz de confusión `[[30, 55], [0, 1]]`. Las filas son etiquetas de origen y las columnas son predicciones, en orden sana y con queresa. El recall positivo observado fue 1/1. La prueba es histórica y hay una sola positiva de origen, por lo que los resultados carecen de soporte para acreditar el recall de 85 % o el desempeño agronómico.

Al recargar los archivos Keras se verificaron la arquitectura, los hashes de los tensores y la capa de normalización. El TFLite recibe un tensor RGB `float32 [1, 160, 160, 3]` en rango 0–255 y aplica el escalado 1/255 internamente. Devuelve dos probabilidades `float32 [1, 2]` en orden `no_visible_signs`, `possible_scale`. Usa pesos FP16 y coincide con Keras en las clases de las 94 fotos de validación y prueba. La diferencia máxima de puntuación fue 0,0003741. La comprobación se ejecutó en CPU. La prueba en Android del nuevo binario queda pendiente.

[Métricas](metricas.json) · [Matriz de confusión](matriz_confusion.json) · [Comparación 03/04](comparacion_run03_run04.md) · [Paridad de los modelos](verificacion_publica.json).

## Reproducción

Usa Python 3.13 de 64 bits con las dependencias fijadas, la copia autorizada del corpus histórico y el checkpoint privado de la corrida 03. El ajuste usa operaciones deterministas en CPU y requiere un directorio nuevo para la salida. [Dependencias](../requirements.txt) · [Auditoría de redistribución](../../dataset-queresa/AUDITORIA_PUBLICACION.md).

```powershell
$env:TF_ENABLE_ONEDNN_OPTS = '0'
python model/finetune_experimental.py .tooling/field-data-private/experimental_900 model/experiments/cnn_900_github_run_03/cropscan_experimental.keras model/experiments/cnn_900_finetuning_repeticion
```
