# CropScan · Corrida experimental 03 desde GitHub

**MODELO EXPERIMENTAL — RESULTADOS NO VALIDADOS**

Se completaron seis épocas con las imágenes de `datasets/experimental_900/`. La corrida 03 reprodujo exactamente los cuatro valores de cada época de la corrida 01, su matriz de prueba y el SHA-256 de su modelo TFLite. El resultado confirma la reproducibilidad del pipeline con el dataset de GitHub.

## Datos e integridad

`git lfs pull` terminó correctamente y `git lfs fsck --objects HEAD` pasó en el commit `7d1b84c9688548898e17820d0074af384e4747cd`. Las 900 imágenes se verificaron por ruta, SHA-256 y decodificación. Se comprobaron 900 hashes únicos y ausencia de archivos faltantes, punteros LFS o grupos que cruzaran particiones. Se usaron los 550 aumentos existentes. Las particiones quedaron como estaban.

| Partición | Sanas originales | Sanas aumentadas | Con queresa originales | Con queresa aumentadas | Total |
| --- | ---: | ---: | ---: | ---: | ---: |
| Entrenamiento | 252 | 106 | 4 | 444 | 806 |
| Validación | 7 | 0 | 1 | 0 | 8 |
| Prueba | 85 | 0 | 1 | 0 | 86 |
| Total | 344 | 106 | 6 | 444 | 900 |

Como el inventario privado completo no está en el directorio padre, el prechequeo cotejó el manifiesto de GitHub con el manifiesto histórico y su SHA-256 registrado en v1. También se comprobaron las etiquetas de origen, variedad y SHA-256 de los 350 originales con los catálogos publicados. Se cruzaron 98 con el inventario del repositorio y 252 con el catálogo de Chapingo. Los aumentos conservan el linaje y los grupos ya verificados en v1. El inventario privado completo solo figura como referencia histórica y queda sin revalidación en esta corrida. Los catálogos respaldan etiquetas de la fuente. La revisión agronómica de Naval de Huaral sigue pendiente. [Registro técnico](status_publico.json) · [Comparación y evidencia LFS](comparacion.json).

## Entrenamiento, tiempos y resultados

CNN de 12 690 parámetros en TensorFlow 2.20.0 y Keras 3.15.1, con Python 3.13.5 y ejecución determinista en CPU. Se usaron imágenes RGB de 160 × 160, normalización interna, semilla 42, lote 16, optimizador Adam con tasa 0,001 y pesos 1,1257 para sanas y 0,8996 para con queresa. La llamada de entrenamiento duró **18,21 s**. El proceso completo tomó **60,33 s**, incluidas verificación, carga, evaluación y exportación. El historial registra el tiempo de cada época.

| Partición | Exactitud | Pérdida |
| --- | ---: | ---: |
| Entrenamiento, época 6 | 100,00 % | 0,00008268 |
| Validación, época 6 | 50,00 % (4/8) | 6,4611 |
| Prueba | 34,88 % (30/86) | 4,7701 |

[Historial de las seis épocas](history.csv) · [Curvas de exactitud y pérdida](curvas.png).

### Matriz de confusión en prueba

| Clase según la fuente | Predicha sin signos visibles | Predicha posible queresa |
| --- | ---: | ---: |
| Sana | 29 | 56 |
| Con queresa | 0 | 1 |

| Clase | Precisión | Recall observado | F1 |
| --- | ---: | ---: | ---: |
| Sana | 100,00 % (29/29) | 34,12 % (29/85) | 0,5088 |
| Con queresa | 1,75 % (1/57) | 1/1 | 0,0345 |

**F1 macro de 0,2716.** Hubo 56 falsos positivos entre 85 sanas y 0 falsos negativos entre una positiva. La única positiva de prueba aporta evidencia insuficiente para estimar la generalización o acreditar la meta de recall de 85 %. El F1 macro observado queda por debajo de la meta de 0,85. El test se usó como referencia histórica, con la clase de mayor puntuación y sin calibrar un umbral.

## Comparación con las corridas anteriores

| Corrida | Exactitud de entrenamiento / validación final | Exactitud en prueba | F1 macro | Falsos positivos / negativos |
| --- | ---: | ---: | ---: | ---: |
| 01 · Dataset local de 900 imágenes | 100 % / 50 % | 34,88 % | 0,2716 | 56 / 0 |
| 02 · Entrenamiento balanceado | 100 % / 50 % | 33,72 % | 0,2647 | 57 / 0 |
| 03 · Dataset de GitHub de 900 imágenes | 100 % / 50 % | 34,88 % | 0,2716 | 56 / 0 |

La brecha final de 50 puntos porcentuales y el aumento de la pérdida de validación de 0,6024 a 6,4611 repiten las señales de sobreajuste de v1. La diferencia de un falso positivo respecto de v2 se observó sobre las mismas fotos ya examinadas. [Corrida 01](../cnn_900_run_01/INFORME.md) · [Corrida 02](../cnn_balanced_run_02/COMPARACION_MODELOS.md) · [Comparación verificable](comparacion.json).

## Exportación y contrato Android

El modelo TensorFlow Lite se exportó con pesos FP16 y su SHA-256 coincidió con el de la corrida 01. Se verificó en CPU una entrada RGB `float32 [1, 160, 160, 3]` en 0–255 y una salida `float32 [1, 2]` en orden `no_visible_signs`, `possible_scale`. Keras y TFLite coincidieron en la clase de las 86 fotos de prueba. La diferencia máxima de puntuación fue 0,000334, dentro de la tolerancia de 0,02. La verificación acredita el contrato de tensores para Android. La corrida 03 no incluyó una nueva prueba en el emulador ni actualizó la aplicación o el APK. El modelo Keras se archivó en el entorno de trabajo. [TFLite de referencia de la corrida 01](../cnn_900_run_01/cropscan_experimental.tflite).

La ejecución registró avisos de Keras sobre el barajado de `fit` y sobre la futura retirada de `tf.lite.Interpreter`. El barajado explícito de `tf.data` y la carga e inferencia del archivo TFLite funcionaron durante la ejecución.

## Reproducción

Usa una copia autorizada del corpus histórico y las evidencias privadas que requiera el comando. Los registros individuales y los archivos nuevos del modelo se conservan en el entorno de trabajo. [Auditoría de redistribución](../../dataset-queresa/AUDITORIA_PUBLICACION.md).

Desde la raíz del repositorio, instala las [dependencias fijadas](../requirements.txt) en el entorno de Python 3.13 y usa un directorio nuevo para la salida.

```powershell
$env:TF_ENABLE_ONEDNN_OPTS = '0'
python model/train_experimental.py .tooling/field-data-private/experimental_900 .tooling/cnn_900_github_repeticion
```
