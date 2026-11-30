# Protocolo de captura y evaluación de CropScan

Esta propuesta requiere que el encargado del cultivo, el especialista agronómico y el custodio acuerden las unidades productivas, firmen el plan privado y registren la fecha de inicio antes de capturar para la prueba. El trabajo se concentra en palta Naval de Huaral. El especialista debe registrar cualquier otra variedad autorizada para desarrollo. La reserva de REQ-02 se limita a Naval de Huaral.

## Para el encargado del cultivo

1. Coordina primero el acceso a unidades con queresa confirmada o sospecha respaldada por el especialista. Planifica visitas que permitan fotografiar ambas condiciones en la misma unidad y sesión. Haz un piloto con Android físico para verificar cámara, galería, fecha, calidad visual, almacenamiento y exportación en modo avión.
2. Identifica las unidades productivas reales en una bitácora privada y asígnalas a una sola partición según la tabla. En Campo, usa siempre el código de esa **unidad productiva** en `Parcela`. Si la unidad abarca varios lotes, consigna el lote en la bitácora y mantén el código de unidad. Usa códigos de sesión únicos por visita y códigos de origen que identifiquen unidad, árbol y fruto u hoja. Mantén el código del mismo órgano en visitas o tomas repetidas. Registra procedencia, variedad, provincia, fecha local con zona horaria, método de captura y referencia de permiso.
3. En cada visita fotografía frutos sanos y con queresa, y hojas de ambas condiciones cuando correspondan al uso de la app. Recorre diferentes árboles y zonas del cultivo. Alterna condiciones y mantén comparables la cámara, la distancia, el encuadre, el fondo y la iluminación. Incluye luz difusa y condiciones habituales del cultivo en ambas clases. Evita que etiquetas de color, manos, reglas u otros accesorios identifiquen una sola clase. Cubre distintos niveles de infestación que el especialista pueda respaldar.
4. Encuadra el órgano y haz visible la zona examinada. Guarda el JPEG o PNG original. Si necesitas una vista adicional o un acercamiento para documentar la identificación, conserva el mismo código de origen en la evidencia privada. Designa una sola foto canónica por origen antes de la evaluación. Guarda las vistas de apoyo en la bitácora privada sin incorporarlas como nuevas muestras. Repite tomas con reflejos fuertes, desenfoque, recorte excesivo o alertas de la app. Registra los intentos rechazados para poder calcular el porcentaje de aprobación.
5. Exporta por sesión o jornada con **Exportar paquete privado**. Conserva el original y la bitácora en custodia con acceso restringido. El ZIP contiene bytes originales y puede contener EXIF de ubicación. Usa identificadores internos y un canal autorizado para el traslado.

## Para el especialista agronómico

El pipeline prepara lotes por SHA-256 con archivos técnicamente aptos y una planilla de revisión. Revisa sin ver puntuaciones del modelo. Vincula cada decisión con una inspección del órgano o una evidencia diagnóstica documentada. El criterio de etiqueta se mantiene en todas las particiones.

| Etiqueta | Evidencia requerida |
| --- | --- |
| `no_visible_signs` | Fruto u hoja de *Persea americana* con ausencia documentada de signos visibles de queresa y de daños atribuibles a otras plagas o enfermedades. |
| `possible_scale` | Fruto u hoja de *Persea americana* con queresa visible y documentada en la muestra. Priorizar *Hemiberlesia lataniae*. Para otra especie de queresa aprobada, registrar identificación, hospedero, evidencia y referencia del alcance autorizado. |

Anota órgano, resultado de la inspección, especie cuando corresponda, código de revisor, fecha con zona horaria y referencia privada a la evidencia. Verifica encuadre, procedencia y autorización de uso. Mantén pendientes los ejemplares dudosos. Registra el motivo de rechazo si hay otros hospedadores, plagas, daños incompatibles o metadatos incompletos. Resuelve discrepancias con una segunda revisión o conserva el caso fuera del dataset. Devuelve únicamente las filas completadas y guarda las decisiones y rechazos en la bitácora privada.

## Para el custodio del dataset

Estos son mínimos de planificación. Los conteos corresponden a fotografías canónicas aprobadas por clase, con origen único y procedencia comprobada.

| Partición | Sanas | Con queresa | Unidades y grupos mínimos por clase |
| --- | ---: | ---: | ---: |
| Entrenamiento | 180 | 180 | 6 |
| Validación | 40 | 40 | 3 |
| Prueba prospectiva | 80 | 80 | 12 |
| **Total mínimo por clase** | **300** | **300** | Las unidades son disjuntas entre particiones |

- Programa unas **340–360 capturas canónicas por clase** para cubrir rechazos. Amplía el número de unidades si hay pocos positivos, concentración por unidad o demasiadas fotos de los mismos árboles. La prueba admite como máximo el 20 % de una clase por unidad. Procura que cada unidad de prueba aporte ambas clases y reparte los órganos, cámaras y sesiones entre condiciones.
- Convoca unidades completas de prueba antes de entrenar. Guarda el plan privado y firmado con fecha de inicio `eligible_after`, referencia `protocol_ref`, mínimos de originales y grupos por clase, y `units_by_split` con los códigos de las tres particiones. Considera la relación entre unidades cuando comparten material y procedencia. La asistencia técnica debe excluir cualquier puente por árbol, origen, sesión, unidad, procedencia o duplicado antes de aprobar una reserva.
- Separa y registra los intentos inválidos, pendientes y rechazados. Audita los intentos incluyendo los descartados antes de ser guardados por la app. Para iniciar la corrida se exige al menos 90 % de aprobación de calidad, encuadre y trazabilidad, y se verifica este porcentaje sobre los SHA distintos ingresados al pipeline.
- Coteja la prueba con los inventarios privados de las corridas anteriores. Congela la selección de SHA-256, metadatos y revisiones con `--freeze-req02`. Conserva la prueba y el manifiesto completo con acceso exclusivo del custodio. Entrega al equipo ML `development.csv`, `development/originals/` y el acta agregada. Conserva la evidencia privada en carpetas ignoradas por Git o en custodia fuera del repositorio.
- Al recibir el candidato y su umbral congelados, aplica la predicción una sola vez a la reserva. La aceptación requiere recall de queresa ≥ 0,85 y F1 macro ≥ 0,85, con independencia y calidad documentadas. Reporta matriz, conteos, precisión y recall por clase e intervalos del 95 % por remuestreo de grupos completos. El remuestreo mantiene juntas las unidades vinculadas. Indica que la muestra es balanceada por diseño y que sus métricas describen esa población y protocolo. Con intervalos amplios, los conteos propuestos pueden resultar insuficientes para sostener una afirmación de generalización. Confirma el tamaño con el especialista antes de cerrar el plan.

Usa la [guía técnica de CropScan Campo](REGISTRO_CAMPO.md) para exportar, preparar y congelar el dataset. La [preparación posterior a la corrida 07](PREPARACION_CORRIDA_08.md) incluye los comandos para el custodio y el equipo ML.
