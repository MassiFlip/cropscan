# Protocolo de inferencia experimental

Estas reglas se fijaron antes de ejecutar las nuevas inferencias. El conjunto de prueba ya se había examinado en corridas anteriores. Se usa como referencia histórica y no interviene en la definición de umbrales, vistas, regiones o elección de una regla para la app. Tampoco se ajustan parámetros con las ocho fotos de validación.

| Variante | Regla fijada |
| --- | --- |
| Original | Argmax de las dos salidas sobre el encuadre completo. |
| Calidad | Regla original con abstención por lado menor inferior a 160 px, desviación estándar de luma inferior a 5/255 o al menos 98 % de los píxeles de luma ≤ 5 o ≥ 250. Se mide en la entrada de 160 × 160. Son controles técnicos ilustrativos para archivos pequeños o cuadros casi uniformes. |
| Recorte manual | Un operador delimita el fruto visible con una rejilla de octavos sobre la foto orientada. Usa la caja más ajustada que cubra el fruto sin cortar partes visibles. Si la foto ya está ceñida, usa el cuadro completo. Se compara argmax con el original sobre el mismo subconjunto. |
| Consistencia de vistas | Consenso unánime por argmax entre la vista original, el reflejo horizontal, un giro de 90° y un recorte central de 85 % por eje. Un desacuerdo o empate genera «No concluyente». No se promedian puntuaciones para forzar una clase. |
| Corte softmax | Abstención con puntuación máxima inferior a 0,90. Es un contraste ilustrativo y su valor no se interpreta como probabilidad calibrada de acertar. |
| Conservadora | Calidad seguida del consenso de vistas. Una foto dudosa o vistas discordantes dan «No concluyente» sin emitir un resultado sanitario. |

Se evalúan original, calidad, consistencia, corte softmax y conservadora en las ocho fotos de validación y las 86 de prueba. Para el recorte manual se incluyen las ocho de validación, la única positiva de prueba y 16 sanas de prueba seleccionadas por orden del SHA-256 de la ruta. El operador ve miniaturas con códigos, sin etiquetas ni salidas del modelo. Todas las transformaciones se hacen en memoria para inferencia.

Se registra la matriz con una columna adicional para abstenciones. La cobertura usa el total de fotos. Los falsos negativos cuentan únicamente predicciones de sana sobre positivas y las abstenciones en positivas se informan aparte. Se calcula F1 macro sobre el total con abstenciones como falta de recuperación de la clase real. Si alguna clase carece de una decisión emitida sobre ejemplos reales de esa clase, se omite F1 macro entre respuestas emitidas. Se informa precisión por clase con denominador y se deja sin valor cuando esa clase nunca fue predicha.

**Criterio de adopción.** Para cambiar el flujo Android se requeriría validación independiente, con positivos de distintos grupos, evidencia de reducción de errores de ambas clases y cobertura útil por clase. Las pruebas actuales pueden mostrar mecanismos de fallo y verificar el software. La única positiva de cada partición es insuficiente para justificar un cambio en la app.
