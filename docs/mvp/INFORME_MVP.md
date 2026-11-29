# CropScan · MVP para demostración académica

**Fecha:** 28 de noviembre de 2026
**Estado:** listo para demostrar en el emulador Android verificado. HU-06 se cubre mediante una simulación identificada en pantalla.

## Alcance y cambios

La app Flutter normal ya tenía cámara, galería, vista previa, cambio de foto y pantallas de procesamiento y resultado. Su clasificación y su estado no concluyente dependen del modelo y umbral de campo. El APK experimental anterior permitía escoger una foto de galería, previsualizarla y ejecutar una inferencia local con el TFLite, mostrando sus dos probabilidades y tiempos.

Se completaron la cámara en el APK experimental, el recorrido de permiso denegado y reintento y una opción explícita de demostración para HU-06. El cambio de foto conserva la previa si se cancela y elimina el resultado anterior si se selecciona una nueva. Se conservaron el diseño de la pantalla experimental, la lógica normal, el TFLite original, el entrenamiento y el dataset.

Android registra el canal LiteRT experimental únicamente bajo `pe.edu.cropscan.experimental`. El APK incluye el TFLite de la corrida 01, con el mismo SHA-256. Las pantallas de CropScan mantienen **MODELO EXPERIMENTAL — RESULTADOS NO VALIDADOS** en una banda fija. Android muestra sus propios diálogos al solicitar permisos, abrir la cámara y elegir fotos. En ese momento la pantalla de CropScan queda en segundo plano.

## Cumplimiento de historias

| HU | Estado | Prueba ejecutada | Evidencia |
| --- | --- | --- | --- |
| HU-01 · Tomar una fotografía | Verificada en emulador | Se abrió el diálogo de cámara, se denegó el permiso, se verificó el mensaje, se reintentó y se concedió. Se tomó y confirmó una foto de la escena virtual. La imagen regresó a CropScan. | Permiso (custodia privada) · Denegación (custodia privada) · Cámara abierta (custodia privada) · Confirmación (custodia privada) · Vista previa (custodia privada) |
| HU-02 · Seleccionar una imagen | Verificada en emulador | El selector del sistema concedió acceso a la imagen seleccionada. Se eligió una foto local con el emulador en modo avión. | Selector (custodia privada) · Imagen elegida (custodia privada) |
| HU-03 · Previsualizar y cambiar | Verificada en emulador | Se abrió y canceló la galería. La vista previa conservó la imagen de cámara píxel a píxel en la región de la foto. Al volver a abrir la galería y elegir otra foto, esa región cambió. | Previa de cámara (custodia privada) · Tras cancelar (custodia privada) · Tras reemplazar (custodia privada) |
| HU-04 · Analizar sin Internet | Verificada en emulador | Se ejecutó el TFLite incluido en el APK en modo avión, con Wi-Fi y datos móviles desactivados. El APK de release carece de permiso `INTERNET`. | [Configuración de red](estado-emulador.json) · [Inspección del APK](apk-inspeccion.txt) · Resultado local (custodia privada) |
| HU-05 · Mostrar resultados y probabilidades | Verificada en emulador | Se mostraron las probabilidades de salida en el orden `no_visible_signs`, `possible_scale`, con el aviso visible y sin una decisión sanitaria. | Pantalla de resultado (custodia privada) · Jerarquía Android (custodia privada) |
| HU-06 · Manejar no concluyentes | Demostración verificada | Desde el resultado, la acción **Demostrar el estado no concluyente** presentó una simulación y ocultó las probabilidades. Volver restauró los mismos valores. La pantalla permite cambiar o repetir la foto. La CNN carece de un umbral de abstención validado. | Simulación (custodia privada) · Vuelta al resultado (custodia privada) |

## Pruebas y verificación

- **Dispositivo probado:** emulador Pixel 7, Android API 36, x86_64. ADB solo detectó el emulador. El APK incluye también ABI ARM, pero en esta entrega su instalación, permisos y cámara en un teléfono físico quedan pendientes.
- **Análisis estático:** `flutter analyze --no-pub` completado sin incidencias. **Pruebas automatizadas:** `flutter test --no-pub`, 16 aprobadas. [Análisis](analyze-verificado.log) · [Pruebas](tests-verificado.log)
- **Manejo de errores:** denegación real de cámara y cancelación del selector en Android. Las pruebas de Flutter comprobaron rechazo de una imagen ilegible, respuesta de modelo ausente, reintento, reemplazo y simulación de HU-06. El caso de modelo ausente se probó con un servicio simulado, dado que el APK entregado contiene el modelo.
- **Incidencias resueltas:** el primer intento de compilación detectó un constructor no constante y se corrigió. Una prueba inicial intentaba pulsar un botón que había quedado fuera de la vista y se ajustó el desplazamiento. La compilación final y la suite completa pasaron.
- **Evidencias:** 12 capturas PNG y sus jerarquías XML. Se comprobaron la integridad de las capturas, el aviso en las pantallas de CropScan, la conservación de la foto al cancelar, el cambio de foto y la restauración del resultado después de HU-06. Registro de verificación (custodia privada)
- **APK:** CropScan-MVP-Experimental.apk (custodia privada), paquete `pe.edu.cropscan.experimental`, con SHA-256 `c96e47d937704cd493b8c33f526659559679c5cf6ffae5d6f7d414430cccbe88`. [Registro de compilación](build-final.log)

## Riesgos para Gerencia de Proyectos

| Riesgo o limitación | Impacto en la demostración | Tratamiento |
| --- | --- | --- |
| Las probabilidades pueden interpretarse como diagnóstico | Una puntuación alta puede confundirse con una decisión sanitaria | Aviso permanente, salida de las dos probabilidades y alcance académico explícito. La recopilación y validación agronómica están pospuestas. |
| HU-06 carece de un umbral validado | El público podría asumir que la CNN decidió abstenerse automáticamente | Acción manual, pantalla identificada como simulación y retorno explícito a las probabilidades reales del modelo. |
| Solo se probó API 36 en emulador | Cámara, permisos y selector pueden variar por sistema y fabricante | Usar el entorno verificado para la exposición. Si se cambia a un teléfono físico, verificar allí la instalación del APK, el permiso de cámara, el selector y el modo avión antes de exponer. |
| Una foto que existe solo en la nube puede resultar inaccesible offline | Demora en la selección durante la exposición | Cargar previamente una foto local y conservar el APK experimental a mano. |
| El APK experimental tiene un nombre de paquete distinto | Se puede abrir por error la app normal y presentar otro flujo | Abrir **CropScan Experimental** y comprobar el aviso en la pantalla de inicio. |

**Guion breve de presentación:** iniciar CropScan Experimental en modo avión, tomar una foto y mostrar su vista previa, cambiarla por una foto local de la galería, ejecutar inferencia, mostrar ambas probabilidades y pulsar **Demostrar el estado no concluyente**. Volver a las probabilidades para cerrar el recorrido.

Las capturas, los registros por pantalla y el APK de esta verificación se conservan en custodia privada. Las historias de usuario y los resultados de las pruebas se documentan arriba.
