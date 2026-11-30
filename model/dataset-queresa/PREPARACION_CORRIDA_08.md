# Preparación de CropScan después de la corrida 07

**Estado al 29 de noviembre de 2026.** CropScan Campo está listo para un piloto de captura. La corrida 08 sigue bloqueada. Faltan originales de ambas clases, unidades productivas documentadas, revisiones agronómicas y una reserva de prueba congelada.

## Inventario disponible

| Clase | Originales históricos del corpus de 900 | Originales de campo con etiqueta verificada | Faltan para la meta de campo |
| --- | ---: | ---: | ---: |
| `no_visible_signs` | 344 | 0 | 300 |
| `possible_scale` | 6 | 0 | 300 |

La custodia histórica conserva 350 originales y 550 aumentos. Se verificaron los SHA-256 de los 900 archivos y se cotejaron los inventarios de las corridas 06 y 07. Se revisaron por separado el registro de Campo y el ZIP técnico del emulador, que contiene una captura de demostración pendiente de revisión. El registro real tiene cero expedientes agronómicos, unidades o grupos de campo verificados.

Los grupos históricos son grupos de **procedencia**. Los 900 archivos incluyen originales sanos de Chapingo (252), Agrocomputation (85) y Harvard rotulado `Good` (7), y positivos rotulados en el manifiesto de Casma (3), Queensland (1), Motupe (1) y Biovision (1). La corrida 07 usó seis originales sanos auxiliares de Rungwe y solo un positivo de Casma y otro de Queensland para ajustes. Agrocomputation y Motupe formaron la prueba histórica. Las fotos adicionales de la tesis de Motupe comparten esa procedencia. Este inventario carece de la evidencia de independencia por unidad productiva, variedad objetivo, etiqueta y autorización necesarias para contabilizar originales de campo. [Inventario y resultados de la corrida 07](../experiments/cnn_optimizacion_run_07/INFORME.md).

La CNN 05 conserva su papel de referencia experimental. Su F1 macro histórico fue 0,3233, con 48 falsos positivos entre 85 sanas. La corrida 07 clasificó esas 85 sanas como queresa y obtuvo un F1 macro de 0,0115. La comparación histórica incluyó una sola positiva. Ambos indicadores de REQ-02 quedan pendientes. [Corrida 05](../experiments/cnn_900_optimizacion_run_05/INFORME.md).

## Qué está listo en Campo

| Etapa | Estado |
| --- | --- |
| Captura y galería | Flujo offline en el emulador y pruebas Flutter. Falta piloto en Android físico en el cultivo. |
| Registro de procedencia | Fecha con zona horaria, variedad, ubicación, sesión, unidad, origen y autorización. Usa los códigos del protocolo. |
| Filtros técnicos | SHA-256, formato, resolución, desenfoque, iluminación y dHash. Los casos señalados quedan pendientes para revisión o nueva captura. |
| Lote privado para el agrónomo | `--review-out` entrega originales aptos por SHA-256 en un nuevo ZIP y una planilla con identificación de la captura y campos de decisión en blanco. |
| Revisión e ingreso | El especialista registra condición, hospedero, órgano, especie, evidencia, autorización y encuadre. Python concilia el CSV, conserva motivos pendientes y agrupa los expedientes relacionados. |
| Reserva por unidad | El plan privado asigna cada unidad conocida a una sola partición. Los puentes detectados quedan fuera. El custodio sella la reserva y emite un acta agregada para ML. |

## Conjunto y permisos

El plan privado para la corrida 08 debe incluir `units_by_split` con listas `train`, `validation` y `test` que contengan los códigos asignados. `min_originals` y `min_independent_groups` emplean las dos etiquetas internas como claves. Los mínimos de prueba son 80 originales y 12 grupos por clase. El custodio define `eligible_after` con zona horaria y una `protocol_ref` comprobable de la aprobación. El repositorio no contiene un plan firmado con unidades reales. [Protocolo de captura y evaluación](PROTOCOLO_CAPTURA_REQ02.md) · [Guía de Campo](REGISTRO_CAMPO.md).

Completa esta plantilla en custodia con la referencia aprobada, una fecha ISO 8601 con zona horaria y los códigos de unidad. El control rechaza los valores vacíos.

```json
{
  "protocol_ref": "",
  "eligible_after": "",
  "min_originals": {"no_visible_signs": 80, "possible_scale": 80},
  "min_independent_groups": {"no_visible_signs": 12, "possible_scale": 12},
  "units_by_split": {"train": [], "validation": [], "test": []}
}
```

En el entorno actual, el archivo histórico de entrada se obtiene de una copia bajo custodia. Define `$priv` como la carpeta privada de trabajo y `$hist` como la ruta privada a `datasets/experimental_900/manifest.csv` con sus imágenes contiguas. Los tiempos y rutas de cada lote se guardan en la bitácora privada. Los comandos se ejecutan desde la raíz del proyecto con Python 3.13.

```powershell
# Custodio. Exportar un lote nuevo, sin etiquetas automáticas.
python model/prepare_field_dataset.py "$priv/sesion.zip" --history $hist --screen-run07 `
  --review-out "$priv/lote-para-agronomia.zip" --out "$priv/ingesta"

# Custodio. Tras reunir todos los paquetes y revisiones, nombra también los demás ZIP de captura.
python model/prepare_field_dataset.py "$priv/sesion.zip" --history $hist `
  --reviews "$priv/revisiones.csv" --plan "$priv/protocolo-aprobado.json" `
  --out "$priv/prepared" --freeze-req02
python model/train_run08.py "$priv/prepared" --seal "$priv/protocolo-aprobado.json" `
  --receipt "$priv/acta-run08.json"
```

Usa `--run06`, `--run06-images`, `--run07` y `--run07-intake` si esos inventarios y sus archivos están fuera de las rutas predeterminadas. El custodio conserva `req02_frozen.csv`, `reserved_req02/originals/`, `frozen_req02.json` y el inventario completo con permisos restringidos. El equipo ML recibe solo `development.csv`, `development/originals/` y el acta agregada con el SHA-256 del manifiesto. Conserva copias de solo lectura de las aprobaciones y del acta. Los hashes detectan cambios, mientras que el control de acceso separa a los responsables.

## Comparación preparada

El [código de la corrida 08](../train_run08.py) compara la CNN de ancho 16 que usa CropScan y MobileNetV3Small con base ImageNet congelada y una nueva salida de dos clases. Usa 160 × 160 RGB `float32` entre 0 y 255 con normalización en el modelo. Ambas variantes usan los mismos originales y particiones, semilla 42, pesos por clase y grupo, aumentos moderados en memoria solo en entrenamiento, Adam y parada temprana en la pérdida de validación. La CNN usa 0,001 y la cabeza de MobileNetV3 usa 0,0003. La hipótesis a comprobar es si las representaciones preentrenadas ayudan a generalizar entre unidades. [MobileNetV3 en Keras](https://keras.io/api/applications/mobilenet/) · [Transferencia de aprendizaje en Keras](https://keras.io/guides/transfer_learning/).

El control selecciona usando exclusivamente validación. Exige recall de queresa ≥ 0,85, F1 macro ≥ 0,85 y predicciones de ambas clases. Elige el menor número de falsos positivos entre las opciones admisibles y desempata con F1 macro, recall y el corte. Si ningún resultado es admisible, la prueba permanece cerrada. Un candidato admisible se congela con el corte, el orden de clases y los hashes del acta y de los modelos. Se verifica la paridad de decisiones Keras y LiteRT en CPU utilizando validación. [Conversión a LiteRT](https://developers.google.com/edge/litert/conversion/tensorflow/convert_tf).

```powershell
# Equipo ML. Comprueba disponibilidad sin iniciar TensorFlow ni entrenar.
python model/train_run08.py "$priv/ml" --receipt "$priv/ml/acta-run08.json"

# Equipo ML. Solo después de superar el control y aprobar el inicio.
python model/train_run08.py "$priv/ml" --receipt "$priv/ml/acta-run08.json" --train `
  --weights $weights --out "$priv/cnn_run08"

# Custodio. Una vez elegido y congelado el candidato, ejecuta la evaluación reservada.
python model/train_run08.py "$priv/prepared" --receipt "$priv/acta-run08.json" `
  --evaluate "$priv/cnn_run08"
```

La evaluación escribe `resultado_req02.json` en la carpeta de custodia `prepared`. Si ya existe, se detiene.

Usa las dependencias fijadas en `model/experiments/requirements.txt`. `$weights` apunta a los pesos oficiales ImageNet de MobileNetV3Small, alpha 1.0, sin clasificador. El script carga el archivo local y exige el SHA-256 `002803a73df2ab65425267ee2082d1ec213b6aa9716f19ac1a1ed5361239c5f6`. El entrenamiento requiere `--train` y un directorio de salida nuevo. El corte experimental solo se aplica en este procedimiento. [Dependencias](../experiments/requirements.txt) · [Pesos oficiales](https://storage.googleapis.com/tensorflow/keras-applications/mobilenet_v3/weights_mobilenet_v3_small_224_1.0_float_no_top_v2.h5).

## Comprobaciones ejecutadas

- `flutter analyze --no-pub` sin hallazgos, 19 pruebas Flutter y 17 pruebas Python aprobadas.
- El lote privado de prueba incluyó el original del emulador con byte, SHA-256 y campos de revisión verificados. Quedó pendiente y fuera de entrenamiento, validación y prueba.
- Conversión e inferencia LiteRT en CPU con cuatro tensores sintéticos por modelo. CNN, 55.220 bytes y diferencia máxima de puntuación `2,98 × 10⁻⁸`. MobileNetV3Small con pesos ImageNet, 3.733.372 bytes y diferencia máxima `2,98 × 10⁻⁷`. Ambas conservaron entrada `[1,160,160,3]` y salida `[1,2]` en `float32`. Las salidas de la prueba técnica se descartaron. La paridad de decodificación y el rendimiento en Android físico quedan para el futuro candidato entrenado.
- El prechequeo con `--train` y el manifiesto real vacío devolvió código 2. El script se detuvo antes de cargar TensorFlow y no creó una carpeta de corrida.

## Condiciones para comenzar la corrida 08

1. Completar el piloto con Android físico y aprobar el protocolo con el custodio y el especialista.
2. Reunir como mínimo **300 originales aceptados por clase** y **90 % de calidad, encuadre y trazabilidad aprobados**. Alcanzar las cuotas de entrenamiento, validación y prueba por unidad y por clase del protocolo.
3. Confirmar evidencia y permisos por SHA-256, identificar casos fuera de alcance y resolver similitudes y conflictos de procedencia antes de cerrar la reserva.
4. Congelar la prueba Naval de Huaral y emitir el acta aprobada. El prechequeo debe aceptar ambos manifiestos sin exponer la reserva al equipo que entrena.
5. Registrar la versión del código y los pesos ImageNet oficiales, y ejecutar exclusivamente la comparación descrita. Evaluar una única candidata preseleccionada en la prueba prospectiva.
