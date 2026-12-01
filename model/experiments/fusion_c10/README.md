# CropScan · Fusión C10

Reproducción del commit `16c1bcced09408111dba859f13a59f0ac3391520` del experimento de Fabián. Se verificaron los SHA-256 de 900 archivos históricos, se regeneraron las características y se ejecutó el evaluador original. Las **75 filas** del CSV de calibración coincidieron campo por campo con lo publicado. [Evidencia y versiones](reproduccion.json) · [CSV de calibración](controles_por_repeticion.csv).

| Escenario histórico | Configuración y regla | F1 macro | Recall de queresa | Falsos positivos |
| --- | --- | ---: | ---: | ---: |
| Calibración local, semilla 2026 | `fusion_local/C10`, margen 0,0 y sanas de referencia de la misma procedencia | **0,8661** | **16/18 · 88,89 %** | 9/464 |
| Fuentes completas reservadas | `dino_centro/C1`, `mejor_validacion` con fuentes de calibración separadas | **0,7483** | **16/18 · 88,89 %** | 29/1.376 |

La segunda fila corresponde al mejor resultado publicado con recall ≥ 85 % en ese escenario. Utiliza otro descriptor y otra regla. Los resultados describen dos protocolos distintos. Las 18 evaluaciones positivas son seis originales repetidos tres veces. El experimento histórico carece de una reserva prospectiva de palta Naval de Huaral por unidad productiva. **REQ-02 sigue pendiente.** [Evaluación por fuentes](sin_reentrenar.csv) · [Matrices](matrices.json).

## Reproducir en PC

Prepara los 900 archivos del ZIP de reconstrucción y los originales autorizados en una carpeta privada. Usa los extractores del commit de Fabián para generar `features_900_dinov2_textura.npz` y `features_900_mobilenetv3small_recorte_65.npz`, en el orden del manifiesto. La guía requiere acceso al repositorio del equipo. La reproducción se hizo con Python 3.13.5, scikit-learn 1.9.1, JAX 0.12.1, Keras 3.15.1 y ONNX Runtime 1.32.0. [Guía de extracción original](https://github.com/FabulousFabStar/cropscan-experimentos/blob/16c1bcced09408111dba859f13a59f0ac3391520/model/experiments/recall_pc/README.md).

```powershell
python model/fusion_c10.py $zipReconstruccion $cachePrivado --reproduce
```

El [reproductor del proyecto](../../fusion_c10.py) usa regresión logística `C=10`, `max_iter=1000`, pesos equilibrados por clase, fuente, original y variante, y separación por grupo antes de ajustar cada cabeza. Con margen 0 se considera positiva una foto con puntaje estrictamente superior al máximo de los controles sanos. Las semillas son 42, 1729, 7, 314 y 2026. Los grupos históricos rotan para reproducir la evidencia y ese modo solo imprime matrices.

## Variante Android aislada

La versión `pe.edu.cropscan.fusion` usa MobileNetV3Small en TFLite, DINOv2 con ONNX Runtime 1.32.0 y una cabeza logística en Java. Toma los 16 parches centrales de mayor variación local, el promedio de los 144 parches centrales y el descriptor MobileNet del recorte central del 65 %. Normaliza los tres descriptores, los concatena y vuelve a normalizar antes de aplicar la cabeza. El ajuste móvil excluye del entrenamiento todos los grupos de la prueba histórica reservada y el APK no incorpora controles históricos ni un umbral de campo.

El motor móvil se probó con imágenes RGB preparadas a 160 × 160 de un pliegue histórico, semilla 2026. Con 56 referencias sanas, las **30 decisiones de Android coincidieron con las de PC**. Ambos obtuvieron `[[28,1],[0,1]]`. La diferencia máxima de puntaje fue `6,58 × 10⁻⁶` entre las 86 entradas. El emulador x86_64 con Android API 36 estaba en modo avión y tardó 27,0 s en procesar el lote completo. Queda pendiente comprobar hardware físico y el efecto de la cámara y perfiles de color al capturar imágenes de campo. [Paridad y hashes](paridad_android.json).

Usa un entorno con TensorFlow 2.20.0 para exportar MobileNet. La carpeta `$cachePrivado` debe incluir el ONNX `dinov2-small.onnx` del experimento. `$pesosMobileNet` apunta al H5 oficial sin clasificador. El exportador verifica ambos pesos. Mantén los recursos en `.tooling/` o en custodia autorizada. [Pesos de DINOv2](https://huggingface.co/Xenova/dinov2-small) · [Pesos de MobileNetV3Small](https://storage.googleapis.com/tensorflow/keras-applications/mobilenet_v3/weights_mobilenet_v3_small_224_1.0_float_no_top_v2.h5) · [Runtime Android](https://onnxruntime.ai/docs/install/#install-on-android).

```powershell
$assets = Join-Path $PWD '.tooling/fusion-c10-assets'
python model/fusion_c10.py $zipReconstruccion $cachePrivado --mobile-out $assets --mobile-weights $pesosMobileNet
$env:CROPSCAN_FUSION_ASSETS = $assets
flutter pub get --enforce-lockfile
flutter build apk --release --target lib/main_fusion.dart --dart-define=CROPSCAN_FUSION_C10=true `
  --target-platform android-arm64,android-x64 --build-name=0.2.0 --build-number=3
adb install build/app/outputs/flutter-apk/app-release.apk
```

Abre **CropScan Fusión C10**, confirma la procedencia y agrega fotos sanas distintas, documentadas y del mismo origen. Evalúa otra foto desde cámara o galería. El puntaje es el valor de decisión de la cabeza logística. La interfaz requiere dos referencias como mínimo para aplicar la regla, mientras que el experimento publicado reservó cerca de dos tercios de cada lote sano. Restablece los controles al cambiar de procedencia.

### Repetir la paridad Android

Pon un emulador x86_64 en modo avión con Wi‑Fi y datos móviles desactivados. El comando utiliza Android SDK 36, Build Tools 36.0.0, el directorio `bin` de Java, la caché Gradle con LiteRT y el AAR de ONNX Runtime Android 1.32.0. Usa destinos privados nuevos. El paquete de comprobación contiene imágenes de la custodia y se usa únicamente en el entorno local. [Verificador](../../verify_fusion_android.py).

```powershell
python model/verify_fusion_android.py $zipReconstruccion $cachePrivado $assets `
  $pruebaPrivada $evidenciaJson $sdkAndroid $binJava $cacheGradle $ortAar --device emulator-5554
flutter analyze --no-pub
flutter test --no-pub
python -m unittest discover -s model/tests -q
```

La CNN 05 se conserva como respaldo experimental en custodia. El APK estable del MVP usa CNN v1. La variante de fusión tiene un identificador separado. Los recursos generados, fotografías, pesos ajustados y paquetes privados quedan fuera de Git.

El APK experimental `0.2.0+3` se compiló para ARM64 y x86_64, con Android 10 como mínimo. El manifiesto de Release excluye permisos de red y el paquete contiene los mismos tres recursos verificados en el emulador. Pasaron 20 pruebas Flutter y 17 de Python. El análisis de Flutter quedó sin hallazgos. El APK se conserva como artefacto local. [Ficha del APK](apk_experimental.json).
