# CropScan Campo y preparación del dataset

La variante Android **CropScan Campo** registra fotografías originales, metadatos y revisiones en el almacenamiento privado de la app. Usa el icono **Registro de campo** en la pantalla de inicio. El análisis de CropScan conserva su flujo. La variante Campo tiene el identificador `pe.edu.cropscan.field` y se instala por separado.

```powershell
flutter build apk --release --dart-define=CROPSCAN_FIELD_DATA=true
```

Para probar el registro y la navegación con el modo DEMO, añade `--dart-define=CROPSCAN_DEMO=true`. El APK de demostración experimental publicado se conserva como artefacto de las corridas anteriores.

## Captura y revisión

1. Toma una foto o impórtala de la galería como JPEG o PNG. La app registra la hora de ingreso en UTC. En cámara propone la hora actual de captura. En galería ingresa la fecha original con la zona horaria si está documentada.
2. Usa códigos consistentes de parcela, sesión y árbol, fruto o muestra. Una foto repetida del mismo fruto conserva el código de origen. Usa identificadores de sesión y origen únicos entre unidades productivas. Registra variedad, provincia, referencia de procedencia específica de la captura y referencia de autorización. Usa códigos internos en lugar de nombres, DNI o números de contacto.
3. Si se indica un defecto, repite la foto o selecciona otra. Los controles operativos verifican formato, tamaño mínimo de 640 × 480 en cualquier orientación, iluminación media, nitidez y similitud visual. La puntuación de nitidez usa la varianza del Laplaciano de una vista de 64 × 64. Se señalan huellas dHash de hasta cuatro bits de diferencia. Los valores son heurísticos, pueden omitir duplicados o señalar fotos distintas y deben revisarse en capturas de campo. Un rechazo técnico no informa la condición sanitaria.
4. Guarda la foto como `pendiente_validacion`. Puedes proponer una de las dos clases. Una vez que el especialista haya revisado la muestra, abre el registro y anota la etiqueta confirmada, el código del revisor y la referencia a la evidencia. El pipeline comprueba esa revisión contra el registro externo de especialistas.
5. Exporta el ZIP a una carpeta local con **Exportar paquete privado**. El ZIP contiene los bytes originales y puede conservar metadatos EXIF, incluida ubicación si la cámara los agregó. Transfiérelo únicamente por un canal autorizado. Conserva una copia privada antes de desinstalar la app o borrar sus datos.

## Preparación en Python

Utiliza Python 3.13 y Pillow 13.0.0 (versión fijada en `model/experiments/requirements.txt`). El script solo prepara datos. Los resultados predeterminados están en `.tooling/field-data-private/prepared/`.

```powershell
python -m pip install Pillow==13.0.0
python model/prepare_field_dataset.py
python model/prepare_field_dataset.py .tooling/field-data-private/exportacion.zip --reviews .tooling/field-data-private/revisiones.csv --plan .tooling/field-data-private/protocolo.json
```

En un clon público, usa `--run06` y `--run06-images` para señalar el inventario y los originales históricos bajo custodia privada. `--history` acepta la ruta al manifiesto histórico junto a su copia autorizada del corpus. El pipeline genera un diagnóstico incluso si faltan referencias, y detiene la admisión de capturas cuando no puede comprobar la cobertura histórica. [Auditoría del corpus público](AUDITORIA_PUBLICACION.md).

Se admiten varios ZIP o directorios con `records/`. Para repetir una exportación tras registrar una revisión, usa la versión más reciente del mismo registro. Si entregas dos copias con los mismos bytes y metadatos contradictorios, se busca el conflicto y se conservan pendientes. Si quieres cambiar la etiqueta propuesta, el registro especializado puede confirmar una etiqueta distinta con la evidencia correspondiente.

`--review-out` crea un ZIP privado nuevo con los originales que superaron los filtros y cuyo único pendiente es la revisión especializada. Incluye `revisiones.csv` con SHA-256 y metadatos de campo. Los campos de decisión quedan en blanco. El especialista devuelve al custodio únicamente las filas completadas. El manifiesto de ingesta conserva los estados y motivos de todas las capturas. Consulta el flujo con controles de la [corrida 08](PREPARACION_CORRIDA_08.md).

### Registro especializado

Usa una fila por SHA-256. El responsable debe cotejar físicamente la autorización y la evidencia original del especialista antes de completar este CSV. Las referencias son códigos verificables mediante documentación privada.

```csv
sha256,label,condition,host,subject,species,scope_ref,reviewer,evidence,reviewed_at,captured_at,parcel,session,origin,provenance,variety,location,provenance_verified,authorization,authorization_verified,authorization_scope,cohort,history_screened,framing_verified
```

- Las etiquetas válidas son `no_visible_signs` con `healthy_reviewed` y `possible_scale` con `documented_scale`. El especialista confirma el hospedero `Persea americana` y el órgano `fruit` o `leaf`. Para queresa registra la especie con evidencia. Si difiere de *Hemiberlesia lataniae*, adjunta la referencia de aprobación de alcance en `scope_ref`. En sana se requiere descartar signos visibles de otras plagas o daños incompatibles.
- Completa las fechas con zona horaria y coteja variedad, ubicación, origen, parcela, sesión y procedencia. Marca `provenance_verified` y `authorization_verified` con `yes` después de verificar las pruebas. Usa `development`, `req02` o `both` para `authorization_scope`, según el alcance de uso autorizado.
- Asigna `cohort` como `development` o `req02` antes de entrenar. Para REQ-02, el responsable comprueba la independencia respecto a todo lo usado anteriormente, incluyendo las unidades productivas y las imágenes cercanas. Registra ese cotejo en la evidencia y usa `history_screened=yes`. Las coincidencias de SHA, similitudes, procedencia y grupo con inventarios históricos provocan exclusión conservadora.
- Para la corrida 08 anota `framing_verified=yes` si el órgano y la zona examinada tienen encuadre suficiente. Usa `parcel` como código de la unidad productiva completa. El `protocolo.json` aprobado debe incluir `units_by_split` con los códigos de `train`, `validation` y `test`. El pipeline respeta esa asignación, comprueba que la cohorte coincida y coteja también el material de la 07. [Protocolo de captura y evaluación](PROTOCOLO_CAPTURA_REQ02.md).

### Separación de la prueba

`protocolo.json` requiere una referencia al plan aprobado (`protocol_ref`), una fecha mínima de captura prospectiva con zona horaria (`eligible_after`), y dos mapas `min_originals` y `min_independent_groups`, cada uno con ambas etiquetas como claves y su mínimo aprobado como entero. El equipo debe calcular y justificar esos mínimos antes de capturar para evaluación. El script comprueba variedad Naval y provincia Huaral para esta cohorte.

El pipeline forma grupos conectados por parcela, sesión, origen, procedencia y similitud. Los grupos vinculados a ambos propósitos o al material histórico, incluido Motupe, quedan pendientes. En desarrollo, asigna grupos completos intentando conservar ambas clases en entrenamiento y en validación cuando los datos lo permiten. Solo materializa originales aceptados. Los aumentos del corpus experimental histórico se cuentan por separado.

Usa `--freeze-req02` cuando se cumpla el plan. Se registra en `frozen_req02.json` el hash del protocolo más los hashes de las fotos seleccionadas y sus huellas de metadatos, revisión y grupo. Las ejecuciones posteriores verifican contenido y pertenencia al grupo, y mantienen ese conjunto. Si cambia alguna evidencia, se detienen. Una nueva foto de una unidad ya reservada requiere resolver el conflicto fuera del entrenamiento. El custodio debe conservar en privado el protocolo, la reserva y el acceso al conjunto de prueba.

| Salida privada | Uso |
| --- | --- |
| `manifest.csv` | Auditoría de originales verificados, pendientes, inválidos y excluidos |
| `development.csv` y `development/originals/` | Entrenamiento y validación con grupos separados |
| `req02_frozen.csv` y `reserved_req02/originals/` | Material reservado para evaluación una vez congelado |
| `estado_dataset.json` | Conteos, motivos, calidad, grupos y bloqueos |

Para entrenamiento futuro se entrega al equipo de ML solamente el CSV de desarrollo y su carpeta. El custodio conserva el manifiesto completo y la prueba. Usa el manifiesto como lista de inclusión. No recorras carpetas a ciegas. Conserva una copia versionada y de solo lectura del bloqueo con el custodio antes de entrenar. El bloqueo local detecta cambios durante el uso normal y no sustituye los controles de acceso.

En un clon público, proporciona el manifiesto histórico autorizado con `--history`. Sin el manifiesto o sin los archivos requeridos, se genera un diagnóstico y se conserva el bloqueo de admisión y reserva.
