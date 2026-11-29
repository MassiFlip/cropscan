# CropScan · Ampliación exploratoria con Motupe · Corrida 06

**MODELO EXPERIMENTAL — RESULTADOS NO VALIDADOS**

Se incorporaron cinco fotos nuevas de Motupe y se trasladó la foto 22 a entrenamiento únicamente en el dataset de la corrida 06. El mejor checkpoint no mejoró la validación frente a la corrida 05. Se conserva la CNN 05 como referencia y se archiva el checkpoint descartado para auditoría. REQ-02 sigue pendiente.

## Evidencia de Motupe y separaciones

Se verificaron los SHA-256 y la decodificación de las imágenes seleccionadas. Los pies de foto y la revisión visual permitieron usar las fotos 18, 19, 20 y 21 de hojas en campo, además de la 24, una hoja documentada en laboratorio sin borde óptico circular. Se excluyó la foto 31, aunque tiene identificación de *Hemiberlesia lataniae*, porque el campo circular del estereoscopio puede convertirse en una señal espuria. La foto 23 conserva el estado de pendiente por etiqueta individual insuficiente. El archivo 22 muestra fruto y se incorporó como parte del mismo grupo. La ficha institucional registra CC BY-SA 4.0. La copia local no coincidió byte a byte con el depósito en la auditoría previa, por lo que las imágenes nuevas se usaron localmente y su redistribución queda sin confirmar. [Revisión por foto](revision_motupe.csv) · [Auditoría de procedencia](../../dataset-queresa/AMPLIACION_QUERESA.md) · [Ficha institucional](https://alicia.concytec.gob.pe/vufind/Record/UPRG_250e423810ef2cbb68b691bf52ea2e2a/Details).

| Partición | Grupo | Sanas | Con queresa |
| --- | --- | ---: | ---: |
| Entrenamiento | Chapingo | 252 | 0 |
| Entrenamiento | Motupe | 0 | 6 |
| Entrenamiento | Casma, panel C | 0 | 1 |
| Validación exploratoria | Rungwe, Tanzania | 6 | 0 |
| Validación exploratoria | Queensland | 0 | 1 |
| Prueba nueva | Vacía | 0 | 0 |

Se usaron **266 archivos**, con cero aumentos preexistentes o generados. Se conservaron las dos clases `no_visible_signs` y `possible_scale`. Los grupos son disjuntos entre entrenamiento y validación en esta corrida. Las seis hojas de Rungwe proceden del lote ya descargado bajo CC BY 4.0, están etiquetadas HEALTHY por la fuente y se cribaron visualmente antes de inferir. Se usaron como controles auxiliares. Tienen fondo recortado y forman un único grupo de captura sin unidades individuales. La foto positiva de Queensland se había utilizado para entrenar el modelo inicial, así que tampoco ofrece evaluación independiente. La prueba histórica se conservó en su ubicación anterior. La única lectura de una foto de esa prueba para la corrida 06 fue la importación de la foto 22 a entrenamiento. No se evaluó sobre las 86 fotos históricas. Esa prueba ya no es adecuada para comparar la generalización de la CNN 06. [Distribución de grupos y configuración](status_publico.json) · [Protocolo](PROTOCOLO.md) · [Fuente de Rungwe](https://zenodo.org/records/22645784).

## Entrenamiento y evaluación exploratoria

El ajuste partió de los pesos verificados de la corrida 05. Se conservó la arquitectura y la misma receta de ajuste: Adam con tasa 0,00001, semilla 42, lote 16 y suavizado 0,05 solo en entrenamiento. Se igualó el aporte total por clase en las pérdidas de entrenamiento y validación con pesos, sin duplicar archivos. Dada la proporción de 252:7, el peso por archivo positivo de entrenamiento fue 18,5 y el de sana 0,5139. Los positivos aún se concentran en Motupe.

Se ejecutaron **tres épocas** y la parada temprana restauró la primera. La pérdida balanceada de validación fue 6,931938 en ese checkpoint frente a 6,913963 de la CNN 05 en el mismo conjunto. Las épocas 2 y 3 subieron a 6,947574 y 6,968652. La exactitud de entrenamiento fue 99,61 % en las tres épocas y la de validación fue 14,29 %. La caída de pérdida en entrenamiento de 0,30255 a 0,28503 no se trasladó a validación. [Historial](history.csv) · [Curvas](curvas.png).

| Métrica sobre las mismas siete fotos de validación | CNN 05 | Mejor checkpoint 06 |
| --- | ---: | ---: |
| Pérdida balanceada | 6,913963 | 6,931938 |
| Exactitud | 14,29 % (1/7) | 14,29 % (1/7) |
| F1 macro | 0,1250 | 0,1250 |
| Precisión de queresa | 14,29 % (1/7) | 14,29 % (1/7) |
| Recall de queresa observado | 1/1 | 1/1 |
| Falsos positivos / falsos negativos | 6 / 0 | 6 / 0 |
| Matriz real × predicha (sana, queresa) | `[[0, 6], [0, 1]]` | `[[0, 6], [0, 1]]` |

Los dos modelos clasificaron como posible queresa todas las hojas sanas auxiliares. La precisión de sana queda indefinida porque ninguno predijo esa clase. La corrida 06 no pasó el criterio de pérdida fijado de antemano. El resultado dice cómo se comportaron ambos modelos sobre estos archivos concretos. No permite atribuir los errores al fondo o al órgano de la planta ni medir qué ocurriría en campo. [Métricas por clase](metricas.json).

## Checkpoint y REQ-02

Una repetición de la configuración reprodujo el hash de los pesos y los archivos de métricas y predicciones. Se archivaron los binarios de ese checkpoint como **no seleccionado**. TFLite conservó entrada RGB `float32 [1,160,160,3]` en 0–255 con normalización interna, salida `float32 [1,2]` y orden `no_visible_signs`, `possible_scale`. En CPU coincidió con Keras en las siete clases de validación. La diferencia máxima de puntuación fue 0,00000609. El checkpoint se mantiene fuera de Android y los modelos previos y el APK se conservaron. [Verificación de reproducción y contrato](verificacion_publica.json).

Para acreditar recall ≥0,85 y F1 macro ≥0,85 falta una prueba representativa de palta Naval de Huaral, con ambas clases, suficientes positivos de unidades productivas distintas y etiquetas agronómicas verificadas. Las unidades deben mantenerse fuera de entrenamiento, selección y validación hasta congelar el modelo y su regla de decisión. Las nuevas tomas de Motupe son del mismo grupo y el único positivo de esta validación ya había sido visto por la CNN inicial. Estos datos no permiten verificar los criterios de campo.
