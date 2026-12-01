# CropScan

MVP académico para Android 10 (API 29) o superior. Permite tomar o elegir una foto de una hoja o fruto de palta Naval, revisarla o cambiarla, y analizarla localmente con el modelo de CropScan. El resultado incluye la estimación, la confianza y una orientación. Por debajo del umbral del modelo muestra «No concluyente» y permite repetir la foto. La evaluación es preliminar y el usuario puede consultar a un especialista agrícola.

La ruta de análisis Android usa un intérprete TensorFlow Lite (LiteRT) incluido en el APK. CropScan necesita un modelo de campo y su umbral para emitir un resultado. Si faltan esos archivos, conserva la vista previa y muestra un mensaje de error. El selector de imágenes y la cámara pueden crear archivos temporales en la caché de Android.

## Entrega académica

- APK de CropScan Experimental (custodia privada) y [pruebas del MVP](docs/mvp/INFORME_MVP.md). La versión experimental usa la CNN v1 y se verificó sin Internet en un emulador Android. El estado no concluyente está disponible como simulación.
- [Informe técnico de Machine Learning](model/experiments/INFORME_FINAL_ML.md), [análisis de errores](model/experiments/cnn_900_error_analysis/ANALISIS_ERRORES.md) y [comparación de CNN v1 y v2](model/experiments/cnn_balanced_run_02/COMPARACION_MODELOS.md).
- [Auditoría y manifiestos de los datasets experimentales](model/dataset-queresa/experimentos/README.md).

## Entrenar y empacar el modelo

CropScan mantiene dos clases. `no_visible_signs` (índice 0) requiere una hoja o fruto de palta etiquetado como sano con evidencia suficiente, sin signos visibles de queresa ni daño atribuible a otra plaga o enfermedad. `possible_scale` (índice 1) requiere queresa documentada sobre hoja o fruto de palta. Se prioriza *Hemiberlesia lataniae*. Una especie distinta requiere identificación, hospedero y compatibilidad documentados con el alcance del proyecto. Se excluyen daños inespecíficos, otros organismos y hospederos distintos de *Persea americana*. El estado `pendientes_validacion/` se usa en la ingesta y queda fuera de las clases del modelo. [Criterios y auditoría de fuentes](model/dataset-queresa/INGESTA_BINARIA.md).

Para acreditar el MVP se requieren fotos autorizadas de hojas y frutos de palta Naval de Huaral, con etiquetas revisadas por un especialista y trazabilidad por unidad productiva. El conjunto debe tener al menos 600 imágenes etiquetadas y al menos 90 % con nitidez, encuadre y trazabilidad aprobados. Registra la procedencia, el permiso y la revisión de cada lote en la bitácora de campo.

El CSV de entrenamiento usa las columnas `photo,label,unit,split,quality_ok`. La ruta de cada foto es relativa al CSV. Las etiquetas son `no_visible_signs` y `possible_scale`. Usa el mismo identificador de unidad productiva en todas sus fotos y asigna cada unidad a una sola partición entre `train`, `validation` y `test`, con ambas clases en cada partición. Marca `quality_ok` con `1` cuando la foto aprueba los tres criterios y con `0` en los otros casos. El entrenamiento exige al menos 300 fotos etiquetadas por clase.

Para revisar el lote recopilado, ejecuta la auditoría en un directorio de salida nuevo. Usa las colas CSV para revisar la calidad y documentar la validación agronómica. Rellena el manifiesto de campo con etiquetas del especialista y comprueba su estructura antes de entrenar.

```shell
python model/audit_dataset.py .tooling/dataset-queresa .tooling/auditoria-nueva
python model/train.py <ruta-al-csv-de-campo> --check-only
```

```powershell
python -m pip install "tensorflow==2.20.0" Pillow
python model/train.py <ruta-al-csv> <nuevo-directorio-de-resultados>
```

El script compara dos CNN compactas, selecciona el modelo y el umbral con validación y evalúa el modelo base y el TFLite optimizado en la partición de prueba independiente. El informe `evaluation.json` incluye la matriz de confusión, el recall de queresa, el F1 macro y los resultados no concluyentes. Si ambos modelos superan o igualan los umbrales del DOCX (recall de queresa de 85 % y F1 macro de 0.85), la exportación genera `cropscan.tflite` y `cropscan-model.json`. Para empacar el modelo, coloca ambos en `android/app/src/main/assets/` antes de compilar.

Contrato Android del modelo. Entrada RGB sRGB `float32` NHWC de forma `[1, alto, ancho, 3]`, con valores de 0 a 255 y normalización dentro de la CNN. Android corrige la orientación al decodificar y ajusta la imagen al tamaño del tensor. Salida `float32` de forma `[1, 2]` con probabilidades en el orden `no_visible_signs`, `possible_scale`. El JSON contiene el campo `threshold` de validación de la versión TFLite.

## Compilar y verificar en Android

Instala Flutter 3.50.1, Android SDK Platform 36, Build-Tools 36.0.0, Platform-Tools (`adb`), NDK 28.2.13676358 y un JDK compatible con Gradle, como JDK 21. Comprueba el entorno con `flutter doctor -v`. En Windows, si instalaste Flutter en `.tooling/flutter`, agrega su carpeta `bin` al PATH con `$env:Path = "$(Resolve-Path .tooling/flutter/bin);$env:Path"`. La primera compilación necesita descargar las dependencias. [Archivo de versiones de Flutter](https://docs.flutter.dev/install/archive)

### Compilar e instalar el MVP experimental

Desde la raíz del repositorio, compila el APK `0.2.0` con el punto de entrada experimental. Gradle empaca automáticamente el modelo CNN v1 incluido en el repositorio. Para instalar con `adb`, agrega `platform-tools` al PATH y conecta un teléfono con la depuración USB activada o inicia un emulador.

```powershell
flutter pub get --enforce-lockfile
flutter build apk --release --target lib/main_experimental.dart --dart-define=CROPSCAN_EXPERIMENTAL=true --build-name=0.2.0 --build-number=2
adb install -r build/app/outputs/flutter-apk/app-release.apk
```

Para instalar el MVP experimental, usa la compilación local indicada arriba o un APK autorizado por el equipo. Los binarios previos se conservan con su SHA-256 en custodia.

Abre **CropScan Experimental** (`pe.edu.cropscan.experimental`). Activa el modo avión y comprueba que puedes tomar una foto, cambiarla por una imagen almacenada en el dispositivo y pulsar **Ejecutar inferencia local** para ver ambas probabilidades. Usa **Demostrar el estado no concluyente** para recorrer la simulación. Consulta el [informe del MVP](docs/mvp/INFORME_MVP.md) para ver los casos de prueba y las evidencias.

### Ejecutar e instalar CropScan Campo

Conecta un dispositivo Android 10 o superior, o inicia un emulador. Usa el punto de entrada principal y activa el registro de campo al compilar.

```powershell
flutter pub get --enforce-lockfile
flutter run --dart-define=CROPSCAN_FIELD_DATA=true --dart-define=CROPSCAN_DEMO=true
flutter build apk --release --dart-define=CROPSCAN_FIELD_DATA=true
adb install -r build/app/outputs/flutter-apk/app-release.apk
```

Abre **CropScan Campo** (`pe.edu.cropscan.field`) y pulsa **Registro de campo** en el encabezado. Toma o importa una foto, completa los datos de procedencia y guarda el registro. Usa **Exportar paquete privado** para entregar el ZIP al responsable del dataset por un canal autorizado. El registro funciona sin conexión.

### Preparar el dataset de campo

Ejecuta desde la raíz con Python 3.13. Conserva los insumos y resultados en un directorio privado, por ejemplo `.tooling/field-data-private/`.

```powershell
python -m pip install Pillow==13.0.0
python model/prepare_field_dataset.py
python model/prepare_field_dataset.py .tooling/field-data-private/exportacion.zip --reviews .tooling/field-data-private/revisiones.csv --plan .tooling/field-data-private/protocolo.json --run06 .tooling/field-data-private/inventario_run06.csv --run06-images .tooling/field-data-private/run06
```

El primer comando del pipeline genera un diagnóstico de disponibilidad. Para preparar particiones, el equipo necesita un inventario histórico comprobable, incluido el archivo privado de la corrida 06. Proporciona `--history` si guardas el corpus histórico autorizado fuera de la ruta predeterminada. El pipeline deja las capturas pendientes cuando falta evidencia y solo congela la prueba con `--freeze-req02` cuando cumple el protocolo. [Guía de captura y preparación](model/dataset-queresa/REGISTRO_CAMPO.md) · [Estado y pruebas](model/dataset-queresa/ESTADO_DATASET_CAMPO.md) · [Auditoría de las imágenes públicas](model/dataset-queresa/AUDITORIA_PUBLICACION.md).

### Pruebas de desarrollo

```powershell
flutter analyze
flutter test
python -m pip install numpy Pillow==13.0.0
python -m unittest discover -s model/tests -v
```

El APK usa la clave de depuración del entorno para las pruebas académicas. Para mostrar el flujo con ejemplos simulados de forma explícita, ejecuta `flutter run --dart-define=CROPSCAN_DEMO=true`. Esa ejecución se identifica en pantalla como DEMO.

Para la verificación del MVP, usa un Android objetivo en modo avión, con Wi-Fi y datos desactivados. Prueba una captura de cámara, una imagen guardada en galería y un caso de baja confianza con resultado «No concluyente». Comprueba que se puede reemplazar la foto, reintentar tras un error e iniciar otro análisis.

Mide desde «Analizar foto» hasta el primer fotograma del resultado. El APK registra solo la duración de cada análisis completado, en milisegundos. Usa `adb logcat -v brief -s flutter` y busca `CropScan analysis_ms=`. Registra la versión del APK, el dispositivo y el promedio de al menos 30 inferencias por dispositivo objetivo. El límite es de 5 segundos en promedio.

## Corridas de la CNN

**Fusión C10.** La reproducción verificó F1 macro **0,8661** y recall de queresa **88,89 %** con controles sanos de la misma procedencia, semilla 2026. Con fuentes completas reservadas, el mejor resultado con recall ≥ 85 % fue F1 macro **0,7483** y recall **88,89 %**, con `dino_centro/C1`. La variante C10 de Android se compila aparte. La CNN 05 sigue como respaldo experimental y REQ-02 requiere validación independiente en campo. [Resultados, matrices y compilación](model/experiments/fusion_c10/README.md).

La CNN 05 sigue como referencia experimental. En la misma prueba histórica, obtuvo un F1 macro de 0,3233 y 48 falsos positivos entre 85 sanas. La CNN 07 obtuvo 0,0115 y 85 falsos positivos. REQ-02 sigue pendiente de una evaluación independiente con palta Naval de Huaral. [Corrida 03](model/experiments/cnn_900_github_run_03/INFORME.md) · [Corrida 04](model/experiments/cnn_900_finetuning_run_04/INFORME.md) · [Corrida 05](model/experiments/cnn_900_optimizacion_run_05/INFORME.md) · [Corrida 06](model/experiments/cnn_900_ampliacion_run_06/INFORME.md) · [Corrida 07](model/experiments/cnn_optimizacion_run_07/INFORME.md) · [Inferencia conservadora](model/experiments/inferencia_conservadora/INFORME.md).

La preparación de la corrida 08 incluye lotes privados para revisión agronómica, separación por unidad productiva y código de comparación con MobileNetV3Small. El entrenamiento requiere originales verificados y un acta de prueba congelada. [Preparación de la corrida 08](model/dataset-queresa/PREPARACION_CORRIDA_08.md) · [Protocolo de captura](model/dataset-queresa/PROTOCOLO_CAPTURA_REQ02.md).

## Probar el prototipo visual como app

La variante **CropScan Prototipo** incluye el modelo de marcas visibles de `model/prototype/` y se instala como una app independiente. Puedes tomar una foto o elegirla de la galería y pulsar «Analizar foto», incluso en modo avión. El resultado muestra el puntaje del prototipo. Usa un corte provisional del 60 % para mostrar «No concluyente».

```powershell
flutter build apk --release --dart-define=CROPSCAN_PROTOTYPE=true
adb install -r build/app/outputs/flutter-apk/app-release.apk
```

## Privacidad y custodia

Las fotografías históricas se gestionan en custodia privada. Para repetir sus corridas, configura `CROPSCAN_HISTORICAL_CATALOG` con la ruta autorizada a `snapshot/model/dataset-queresa`. Para Campo usa los parámetros `--history`, `--run06` y `--run06-images`. El catálogo público tiene archivos y hashes distintos. [Datos de referencia](datasets/public_reference/README.md) · [Privacidad y licencias](model/dataset-queresa/PLAN_PRIVACIDAD_LICENCIAS.md).
