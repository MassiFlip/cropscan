# CropScan · Auditoría técnica y optimización controlada · Corrida 05

**MODELO EXPERIMENTAL — RESULTADOS NO VALIDADOS**

El candidato redujo los falsos positivos de 55 a 48 sobre las mismas 85 fotos sanas de prueba. Su F1 macro llegó a 0,3233. Se conserva como candidato experimental. REQ-02 sigue sin acreditarse y el modelo integrado en Android quedó intacto.

## 1. Auditoría de implementación y datos

| Componente | Comprobación | Resultado |
| --- | --- | --- |
| Etiquetas y salida | Se contrastaron el manifiesto, el mapa de Python, los nombres de salida y el orden que interpretan Kotlin y Flutter. | El índice 0 corresponde a `no_visible_signs` y el 1 a `possible_scale`. No se observó inversión de clases. |
| Decodificación y normalización | Python corrige EXIF, convierte a RGB y redimensiona con Pillow bilineal. Kotlin usa `ImageDecoder`, pide sRGB y dimensiona para el tensor antes de escribir R, G y B como `float32` en 0–255. | Ambos entregan RGB en el rango previsto. La normalización 1/255 está dentro de la red. Se verificó al recargar Keras. Las diferencias entre decodificadores, tratamientos de color y redimensionamiento pueden cambiar los píxeles. La paridad píxel a píxel queda pendiente para Android. El error ya existe en Keras, así que este desajuste potencial no lo explica por sí solo. |
| Pesos por clase | Se verificó el cálculo a partir de 358 sanas y 448 positivas de entrenamiento. Solo se ponderan los ejemplos de entrenamiento. | Los pesos de 1,1257 y 0,8996 dan a cada clase un peso agregado de 403. Eso equilibra archivos, pero 444 de los 448 positivos son variantes de tres originales del mismo grupo. La ponderación no corrige esa concentración ni el sesgo por fuente. |
| Exportación de la corrida 04 | Se revisó la paridad registrada y se reprodujo la matriz en Keras. | Las 94 predicciones de clase coincidieron en Keras y TFLite en la comprobación anterior de la corrida 04. Los 55 falsos positivos se reprodujeron en Keras con el mismo dataset. |
| Integridad y procedencia | Pasó `git lfs fsck --objects HEAD`. El verificador comprobó rutas, hashes únicos, decodificación y trazabilidad contra el manifiesto histórico y los catálogos publicados. | 900 archivos en 806 entrenamiento, 8 validación y 86 prueba. Los siete grupos de procedencia y los originales con sus variantes se mantienen en una sola partición. Validación y prueba contienen solo originales. |
| Prechequeo de campo | Se ejecutó `model/train.py … --check-only` con el manifiesto de 900. | Salida 2 esperada. El CSV experimental carece de las columnas de campo `label, photo, quality_ok, split, unit`. No se cambió ese control. |

Un riesgo corregible antes de una futura integración es añadir una comprobación de equivalencia de entrada entre Pillow y Android sobre los mismos bytes. En la ruta experimental examinada no se encontró un defecto de indexación, ponderación o exportación que explique los errores de la CNN. [Entrenamiento](../../train_experimental.py) · [Modelo y requisitos de campo](../../train.py) · [Decodificación Android](../../../android/app/src/main/kotlin/pe/edu/cropscan/CropClassifier.kt) · [Paridad de la corrida 04](../cnn_900_finetuning_run_04/status_publico.json).

### Los 55 falsos positivos de la corrida 04

La auditoría reprodujo los 55 casos y los cruzó con las categorías de fondo registradas previamente. Entre los falsos positivos, 24 tenían fondo neutro claro, 22 cartón dominante, 6 panel oscuro con superficie clara y 3 empaques. Las 30 sanas acertadas estaban en la categoría de fondo neutro claro. La luma media del tensor tuvo una mediana de 132,63/255 en los errores y 159,64/255 en las sanas acertadas. La puntuación positiva mediana de los errores fue 0,99943 y 44 fueron ≥0,99.

En entrenamiento, 236 de 252 sanas originales y 72 de 106 aumentos sanos tenían más de 65 % de píxeles con luma ≥243/255. Ninguno de los 448 archivos positivos cumplió esa condición. Las sanas originales de entrenamiento provienen de Chapingo. Las positivas provienen de tres fotos del mismo grupo de Casma y un original de Queensland. Las 85 sanas de prueba son de un solo lote de Agrocomputation y la única positiva es de Motupe. Los conteos respaldan la hipótesis de dependencia de fondo, iluminación o procedencia. No permiten atribuir los errores a un factor específico. Estas etiquetas y predicciones de prueba se usaron para diagnóstico después de registrar la selección.

[Auditoría agregada](auditoria_falsos_positivos.json).

## 2. Intervención y selección

Se ejecutó una sola prueba de suavizado de etiquetas (0,05) partiendo del archivo Keras de la corrida 04. Para la pérdida de entrenamiento se usó el objetivo 0,975/0,025. El manifiesto, la arquitectura, los pesos iniciales, las imágenes y el umbral de decisión permanecieron como estaban. Validación y prueba conservaron etiquetas duras. Adam se inicializó con tasa 0,00001, los lotes fueron de 16 y la semilla fue 42. El suavizado busca moderar salidas extremas. Una reducción de pérdida por sí sola aporta evidencia limitada sobre las decisiones. [Estudio sobre suavizado de etiquetas](https://proceedings.neurips.cc/paper_files/paper/2019/hash/f1748d6b0fd9d439f71450117eba2725-Abstract.html).

Se ejecutaron cinco épocas, el máximo fijado, con parada temprana activa y paciencia 2. La pérdida de validación mejoró en cada época, de 6,293746 antes del ajuste a **4,601735** en la quinta, una reducción de **26,9 %**. La exactitud de validación quedó en 50 % (4/8) y se conservó el acierto de la única positiva de validación. El checkpoint de la quinta época pasó los tres criterios del protocolo y se registró antes de la inferencia de prueba. La exactitud de entrenamiento quedó en 100 %. La brecha de 50 puntos porcentuales continúa. La pérdida de entrenamiento suavizada se mide sobre objetivos distintos de los de la corrida 04.

[Protocolo previo](PROTOCOLO.md) · [Historial](history.csv) · [Curvas](curvas.png) · [Entorno, hashes y selección](status_publico.json).

## 3. Comparación en la prueba histórica

Las matrices tienen filas reales y columnas predichas, con sana primero y queresa después. Se usó la clase de mayor puntuación en las tres corridas.

| Corrida | Exactitud | F1 macro | Falsos positivos | Falsos negativos | Matriz |
| --- | ---: | ---: | ---: | ---: | --- |
| 03 | 34,88 % (30/86) | 0,2716 | 56 | 0 | `[[29, 56], [0, 1]]` |
| 04 | 36,05 % (31/86) | 0,2784 | 55 | 0 | `[[30, 55], [0, 1]]` |
| 05 | 44,19 % (38/86) | 0,3233 | 48 | 0 | `[[37, 48], [0, 1]]` |

| Clase en la corrida 05 | Precisión | Recall observado | F1 |
| --- | ---: | ---: | ---: |
| Sana | 100,00 % (37/37) | 43,53 % (37/85) | 0,6066 |
| Con queresa | 2,04 % (1/49) | 1/1 | 0,0400 |

Se corrigieron siete falsos positivos de la corrida 04, todos con fondo neutro claro. No aparecieron falsos positivos nuevos y la única positiva mantuvo su clase. La mediana de puntuación de los 48 errores restantes fue 0,99659 y 38 conservaron una puntuación ≥0,99. Estos valores son puntuaciones softmax. El procedimiento no estimó calibración. [Métricas completas](metricas.json) · [Matriz JSON](matriz_confusion.json) · [Comprobaciones y cambios](verificacion_final.json).

## 4. Qué impide acreditar REQ-02

- **Recall de queresa ≥0,85.** Las pruebas contienen una sola positiva. Un acierto entre una foto carece de información suficiente para estimar recall en unidades nuevas. Se necesitan positivos agronómicamente verificados, de unidades productivas distintas, con un tamaño de prueba definido de antemano para obtener una estimación con precisión útil.
- **F1 macro ≥0,85.** El valor descriptivo fue 0,3233. La baja precisión positiva y la concentración de las 85 sanas en un lote impiden demostrar esa meta. Hace falta una prueba representativa de ambas clases y de las condiciones de captura de palta Naval de Huaral.
- **Independencia.** Los grupos de procedencia registrados son disjuntos. El inventario no permite verificar unidades productivas, frutos o parcelas para todas las fotos ni respalda etiquetas agronómicas del proyecto. Faltan identificadores de unidad productiva y etiquetas revisadas, además de una partición de prueba reservada que se evalúe después de congelar el modelo y su regla de decisión. El conjunto histórico ya se usó en las corridas 01–04 y en el análisis de errores e inferencia conservadora.

[Requisitos de datos del proyecto](../../../README.md) · [Historial de comparaciones](../cnn_900_finetuning_run_04/comparacion_run03_run04.md) · [Evaluación de inferencia conservadora](../inferencia_conservadora/INFORME.md).

## 5. Modelo candidato y reproducción

El modelo mantiene la arquitectura al recargar Keras y el TFLite cumple el contrato de tensores: RGB `float32 [1,160,160,3]`, rango 0–255 y escalado 1/255 interno, con salida `float32 [1,2]` en orden `no_visible_signs`, `possible_scale`. En CPU, Keras y TFLite coincidieron en las 94 clases predichas. Las diferencias absolutas máximas de puntuación fueron 0,000261 en validación y 0,001961 en prueba. Se verificó el SHA-256 del modelo anterior y del APK. La prueba del nuevo binario en Android queda pendiente.

[Verificación de recarga](verificacion_final.json).

Ejecuta desde la raíz con Python 3.13. Se requiere una copia autorizada del corpus histórico, la salida privada completa de la corrida 04 y una carpeta nueva para los resultados. [Dependencias](../requirements.txt) · [Auditoría de redistribución](../../dataset-queresa/AUDITORIA_PUBLICACION.md).

```powershell
$env:TF_ENABLE_ONEDNN_OPTS = '0'
python model/optimize_experimental.py .tooling/field-data-private/experimental_900 model/experiments/cnn_900_finetuning_run_04 model/experiments/cnn_900_optimizacion_repeticion
```
