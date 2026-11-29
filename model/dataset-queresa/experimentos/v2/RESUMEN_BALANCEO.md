# CropScan · Balanceo de entrenamiento

Entrada: dataset_900_experimental. El conjunto tenía 450 archivos por clase en total.
Entrenamiento tenía más positivos por las variantes de la corrida anterior.

| Partición | Sanas antes | Con queresa antes | Sanas después | Con queresa después |
| --- | ---: | ---: | ---: | ---: |
| train | 358 | 448 | 358 | 358 |
| validation | 7 | 1 | 7 | 1 |
| test | 85 | 1 | 85 | 1 |
| Total | 450 | 450 | 450 | 360 |

- Originales etiquetados: 344 sanas y 6 con queresa.
- Originales en entrenamiento: 252 sanas y 4 con queresa.
- Aumentos positivos nuevos: 354. Aumentos sanos previos conservados: 106.
- Duplicaciones exactas nuevas: 0.
- Total de imágenes: 810.

Los 444 aumentos positivos previos quedaron en el dataset anterior. La carpeta nueva
se generó desde tres fotos de Casma con semilla 42. El original histórico de Queensland
se conservó sin generar variantes. Se usaron rotaciones de hasta 10°, volteo horizontal,
brillo y contraste de 0,94 a 1,06, zoom de 0,97 a 1,04 y traslación de hasta 3 % por eje.
El borde se extiende al aplicar la transformación geométrica.

Se verificaron hashes, trazabilidad y decodificación de todas las imágenes. Ningún grupo
cruza particiones. Validación y prueba conservan los mismos originales y una positiva
cada una. El balance de archivos no agrega muestras independientes.

La carpeta contiene train, validation y test. Usar explícitamente el orden de clases
sanas y con_queresa. Las rutas de nombre_archivo son relativas a este directorio y
archivo_fuente es relativo a .tooling/dataset-queresa. Este formato es para un nuevo
experimento. El script de la corrida 01 mantiene su verificación de 900 archivos.
No se ejecutó entrenamiento.
