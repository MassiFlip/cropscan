# Estado del dataset de CropScan Campo

Auditoría local del 29 de noviembre de 2026. El informe automático `estado_dataset.json` verifica los hashes de las imágenes inventariadas y distingue el corpus histórico de las capturas nuevas. La auditoría no crea etiquetas ni utiliza los resultados de la CNN para asignarlas.

| Corpus | Sanas originales | Con queresa originales | Aumentos | Uso |
| --- | ---: | ---: | ---: | --- |
| Histórico, entrenamiento | 252 | 4 | 550 | Experimentos previos |
| Histórico, validación | 7 | 1 | 0 | Experimentos previos |
| Histórico, prueba | 85 | 1 | 0 | Referencia histórica ya examinada |
| Nuevas capturas de campo con etiqueta verificada | 0 | 0 | 0 | Pendiente de recopilar y revisar |
| Reserva prospectiva REQ-02 | 0 | 0 | 0 | Sin congelar |

Se cotejaron los 900 archivos del manifiesto histórico (350 originales y 550 aumentados) y las fotos del inventario de la corrida 06. La ejecución de producción del informe se hizo sin paquetes nuevos de campo ni registro especializado. El manifiesto de campo contiene cero capturas pendientes, cero parcelas, cero sesiones y cero grupos de origen independientes nuevos por clase. Los paquetes acotados de prueba técnica se procesan por separado.

La [corrida 05](../experiments/cnn_900_optimizacion_run_05/INFORME.md) sigue como referencia experimental. Su exactitud histórica fue 44,19 %, el F1 macro 0,3233 y hubo 48 falsos positivos sobre 85 sanas. La única positiva histórica aporta una observación. La [corrida 06](../experiments/cnn_900_ampliacion_run_06/INFORME.md) fue exploratoria y no mejoró la validación. El trabajo de campo no inicia una nueva corrida.

## Verificación técnica

| Comprobación | Resultado |
| --- | --- |
| `flutter analyze --no-pub` y `flutter test --no-pub` | Sin hallazgos y 19 pruebas aprobadas |
| `python -B -m unittest discover -s model/tests -q` | 8 pruebas aprobadas. Incluyen integridad, duplicados, similitud, conflicto entre cohortes y bloqueo de la prueba |
| Cámara y galería Android | Captura de 1440 × 1920 e importación de 640 × 480 en emulador, con modo avión, Wi-Fi y datos desactivados |
| Persistencia tras reinicio | El mismo registro, su JPEG y su JSON siguieron disponibles después de cerrar y reabrir la app |
| Exportación e ingestión | Python abrió el ZIP de Android, comprobó el SHA-256 del JPEG y generó una fila `pendiente_validacion` con motivo `sin_revision_especializada`. El registro quedó fuera de todas las particiones |
| Artefactos publicados | Se cotejaron los SHA-256 del APK publicado y de los TFLite de las corridas 01 y 05 |

Las capturas de pantalla y el ZIP de verificación se archivaron en el entorno privado de pruebas. El ZIP contenía una captura del emulador con metadatos ficticios de control. Queda pendiente un piloto con Android físico para comprobar la cámara, los controles fotográficos y el flujo de captura en las condiciones reales de Huaral.

## Evidencia pendiente para REQ-02

1. Acordar el protocolo y la cantidad de originales y unidades productivas independientes necesarias por clase. Establecer el criterio de análisis antes de capturar para evaluación.
2. Conseguir originales de palta Naval de Huaral de ambas clases, con trazabilidad y permiso de uso. Cubrir varias parcelas, árboles o frutos y sesiones. Capturar ambas condiciones con fondos, cámaras e iluminación comparables.
3. Documentar la identificación sanitaria por un especialista y verificar el vínculo de cada revisión con el SHA-256 de la foto. Mantener aparte las fotos dudosas, los rechazos técnicos y cualquier grupo con vínculo histórico, incluido Motupe.
4. Mantener ante el custodio la prueba prospectiva por unidades distintas de las de desarrollo. Congelarla antes de entrenar y utilizarla una vez fijados el modelo y la regla de inferencia.
5. Medir recall de queresa y F1 macro en la prueba congelada y reportar los conteos, la incertidumbre y el alcance del muestreo. El objetivo de recall ≥ 85 % y F1 macro ≥ 0,85 sigue pendiente.

Consulta el [procedimiento de captura, revisión y preparación](REGISTRO_CAMPO.md).
