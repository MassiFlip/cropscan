# CropScan · Inferencia experimental con el modelo congelado

**MODELO EXPERIMENTAL — RESULTADOS NO VALIDADOS**

**Decisión.** Se conserva el flujo original de Android. Ninguna alternativa mostró una mejora confiable. La regla conservadora convirtió tres falsos positivos en abstenciones, pero también dejó sin respuesta 12 fotos sanas que el original acertaba. El recorte manual empeoró su comparación pareada. El laboratorio Python queda disponible para repetir el análisis offline.

## Evidencia y método

Se verificaron los SHA-256 y la decodificación de las 900 imágenes de `datasets/experimental_900/`. Las inferencias usaron solo los originales de validación (7 sanas y 1 positiva) y prueba (85 sanas y 1 positiva). Se preservaron las particiones y se aplicaron las reglas descritas en el [protocolo](PROTOCOLO.md). Las vistas se construyeron en memoria. Se conservó el modelo TFLite de v1 con SHA-256 `90feb048c071a71e9de693b30915121d90d153fc310d7f71e16eba6e48a9c0d0`. La evaluación y verificación se completaron en 34,71 s en el equipo de trabajo. Ese tiempo abarca el lote, la carga y la verificación.

El test ya había sido examinado. Se aplicaron reglas fijas, sin búsqueda de umbrales, selección de vistas ni cambios de reglas después de ver las nuevas predicciones. La prueba sigue siendo una referencia histórica. El recorte manual se registró antes de las nuevas inferencias, sobre miniaturas sin puntuaciones ni etiquetas. Hubo un solo operador. Las coordenadas y las trazas por foto se conservan en el entorno de trabajo.

## Por qué hay errores con puntuación alta

El TFLite original reprodujo 56 falsos positivos. Su puntuación de posible queresa tuvo una mediana de **0,99943**. Entre esos errores, **48** alcanzaron ≥0,90, **46** alcanzaron ≥0,99 y **33** alcanzaron ≥0,999. El mayor valor erróneo fue 0,99999952. Los 46 falsos positivos con ≥0,99 sobrevivieron también al consenso. La puntuación softmax refleja la diferencia que hace la red entre sus dos clases, y solo una evaluación de calibración representativa permitiría relacionarla con la frecuencia de aciertos. [Calibración de redes neuronales](https://proceedings.mlr.press/v70/guo17a.html).

El análisis de errores previo encontró diferencias de origen, fondo e iluminación. Por ejemplo, las 22 sanas de prueba con cartón dominante fueron falsos positivos y 236 de 252 sanas originales de entrenamiento tenían fondo muy claro según la medida del encuadre, frente a ninguna de las 448 positivas de entrenamiento. Los aumentos positivos partieron de tres fotos del mismo grupo, por lo que se repiten características de captura junto con señales visibles del fruto. La CNN pudo aprender señales de fondo, exposición o textura asociadas a la fuente. Las observaciones no permiten aislar cuál usa ni atribuir un error a una causa concreta. Los mismos errores ya aparecían en Keras, antes de exportar a TFLite. [Análisis previo y evidencia por fondo](../cnn_900_error_analysis/ANALISIS_ERRORES.md).

## Comparación en las 86 fotos de prueba

| Regla | Falsos positivos | Falsos negativos | Cobertura | No concluyente | Precisión sana / queresa | F1 macro total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Original | 56 | 0 | 100 % | 0/86 (0 %) | 100 % / 1,75 % | 0,2716 |
| Calidad | 56 | 0 | 100 % | 0/86 (0 %) | 100 % / 1,75 % | 0,2716 |
| Consistencia | 53 | 0 | 82,56 % | 15/86 (17,44 %) | 100 % / 1,85 % | 0,1848 |
| Corte softmax de 0,90 | 48 | 0 | 74,42 % | 22/86 (25,58 %) | 100 % / 2,04 % | 0,1700 |
| Conservadora · calidad y consistencia | 53 | 0 | 82,56 % | 15/86 (17,44 %) | 100 % / 1,85 % | 0,1848 |

El F1 macro total penaliza las abstenciones como pérdida de recall de la clase real. El F1 macro entre las respuestas emitidas fue 0,2136 para la regla conservadora y 0,2123 para el corte softmax. La precisión de posible queresa pasó de 1/57 a 1/54 y 1/49 respectivamente. Los cambios se explican por abstenciones. La regla conservadora dejó de dar 12 aciertos sanos y el corte softmax dejó de dar 14. La prueba mantuvo una única positiva acertada y emitida con todas las reglas. [Matrices completas, métricas por clase y transiciones](metricas.json).

**Recorte manual.** En las 17 fotos preseleccionadas de prueba, el original tuvo 12 falsos positivos y el recorte tuvo 16, sin falsos negativos ni abstenciones. La cobertura fue 100 % en los dos casos. La precisión positiva pasó de 1/13 a 1/17 y el F1 macro de 0,2714 a 0,0556. El recorte clasificó todas las fotos como posible queresa, por lo que su precisión para sana queda sin valor. Es una prueba limitada a un conjunto pareado y a un operador, sin atribuir el empeoramiento a un solo factor.

**Validación.** Original, calidad, consistencia, corte y conservadora mantuvieron cuatro falsos positivos y cero falsos negativos. La consistencia y la combinación se abstuvieron en dos sanas acertadas por la original (75 % de cobertura). El corte se abstuvo en una (87,5 % de cobertura). El recorte produjo siete falsos positivos sobre siete sanas y mantuvo la única positiva. El filtro de calidad no activó en ninguna de las 94 fotos. Sirve para detectar casos técnicos extremos en el prototipo. Queda pendiente su evaluación con defectos fotográficos reales que no están representados aquí.

**Única positiva de prueba.** `unprg_foto22.jpg` conservó la clase positiva en todas las variantes. Su puntuación original fue 0,999525, el intervalo entre las cuatro vistas fue 0,998672–0,999712 y el valor del recorte manual fue 0,999499. Un acierto entre una muestra positiva carece de soporte para acreditar recall de 85 %, precisión fiable o desempeño sobre frutos Naval de Huaral.

## Implementación y verificación

La estrategia conservadora combina controles técnicos y consenso de cuatro vistas. Produce «No concluyente» ante baja calidad, empate o desacuerdo, y explica el motivo en la salida de la prueba individual. Usa el modelo original local, sin entrenar ni calibrar pesos. Las advertencias describen las salidas como puntuaciones sin calibrar. Diferentes vistas comparten la escena y los sesgos del modelo. El consenso puede preservar un error común a todas las vistas. [Agregación de vistas en inferencia](https://openaccess.thecvf.com/content/ICCV2021/html/Shanmugam_Better_Aggregation_in_Test-Time_Augmentation_ICCV_2021_paper.html) · [Clasificación selectiva y cobertura](https://papers.neurips.cc/paper_files/paper/2017/hash/4a8423d5e91fda00bb7e46540e2b0cf1-Abstract.html).

Pasaron cinco pruebas automatizadas de consenso, casos de empate y calidad, recorte manual y métricas de abstención. Se ejecutó además una inferencia individual con un falso positivo histórico que pasó a «No concluyente» por discrepancia de vistas. Se comprobó el aviso y el motivo mostrado. El APK conservó su SHA-256 `c96e47d937704cd493b8c33f526659559679c5cf6ffae5d6f7d414430cccbe88`. El flujo Android offline previamente verificado sigue disponible. La política alternativa se comprobó en Python y queda fuera del APK. [Prueba Android existente](../ANDROID_EXPERIMENTAL.md).

### Reproducción

Usa una copia autorizada del corpus histórico y las evidencias privadas que requiera el comando. Los registros individuales y los archivos nuevos del modelo se conservan en el entorno de trabajo. [Auditoría de redistribución](../../dataset-queresa/AUDITORIA_PUBLICACION.md).

Desde la raíz, con las [dependencias del proyecto](../requirements.txt) ya instaladas. La evaluación escribe en un directorio nuevo.

```powershell
$modelo = 'model/experiments/cnn_900_run_01/cropscan_experimental.tflite'
$data = '.tooling/field-data-private/experimental_900'
$roi = '.tooling/field-data-private/roi_manual.csv'
python model/infer_conservative.py $modelo evaluate $data $roi .tooling/repeticion-inferencia
python model/infer_conservative.py $modelo photo "$data/con_queresa/test/unprg_foto22.jpg" --roi 1 2 7 6
python -m unittest discover -s model/tests -v
```
