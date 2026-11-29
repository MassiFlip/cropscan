# Plan de privacidad y licencias de CropScan

Preparación local del 29 de noviembre de 2026 sobre `b3b3030`. El respaldo y el inventario detallado se mantienen en custodia privada fuera de OneDrive. El inventario registra rutas, blobs Git, identificadores LFS y motivos de intervención. Este informe usa cantidades agregadas y omite las ubicaciones.

## Integridad comprobada

El respaldo incluye un bundle Git, 904 objetos LFS cotejados por SHA-256, un inventario de 7 206 archivos verificados y los tres activos de Releases comprobados con sus hashes de GitHub. Se restauró el bundle en un repositorio local aislado, se comprobaron cinco referencias remotas y pasó `git fsck --full`. El corpus histórico conserva 450 archivos por clase. El pipeline de Campo leyó del respaldo el corpus y el inventario de la corrida 06, sin archivos históricos pendientes de verificación.

`flutter analyze` terminó sin hallazgos y pasaron 19 pruebas Flutter y 8 Python. Los 14 APK y modelos del árbol de trabajo y de las corridas locales cotejados conservaron sus hashes.

## Material afectado

El escaneo de nueve commits y cinco referencias identificó **928 rutas de imágenes que requieren retiro**. Son 802 archivos por permisos y 126 apariciones de las 63 fotos únicas con coordenadas. El conjunto de rutas corresponde a 928 blobs Git, de los cuales 865 son punteros a objetos LFS distintos.

| Referencia consultada | Rutas afectadas en su punta |
| --- | ---: |
| `main` | 928 |
| `dataset-queresa` | 63 |
| `v0.2.0-mvp-experimental` | 928 |
| `v0.2.0-dataset-experimental` | 63 |
| `v0.1.0-prototipo` | 0 |

Las cifras de la tabla cuentan rutas por referencia. Las referencias pueden compartir los mismos objetos. Se comprobaron 87 copias candidatas sin EXIF, XMP o IPTC. El OCR local no señaló texto con patrones de coordenadas en las 87 copias ni en los tres originales ND de Casma.

| Material | Decisión propuesta |
| --- | --- |
| 444 aumentos de Casma | Retirar de las rutas y el historial públicos. Los derivados requieren permiso adicional a la licencia CC BY-NC-ND 3.0 US. Conservar las imágenes y su linaje en custodia. |
| 358 archivos de Chapingo | Retirar 252 originales y 106 aumentos. Falta permiso de redistribución documentado. Conservarlos en custodia. |
| 63 fotos únicas con coordenadas EXIF | Retirar los bytes originales en todas sus rutas. Reemplazarlos con las copias limpias incluidas en el candidato Agrocomputation 227, con atribución y licencia Artistic-2.0. |
| Originales de Casma, Infonet Biovision, Motupe histórico y Queensland | Conservar solo las versiones cuya autorización, atribución y uso permitido estén comprobados. Los originales sujetos a ND deben conservarse sin modificar. |
| Siete fotos de Harvard y fotos adicionales de Motupe | Mantener Harvard pendiente hasta verificar la ficha del depósito. Las adicionales de Motupe quedan en custodia por la diferencia de edición documentada. |
| Figura comparativa con variantes de Casma y Chapingo | Retirar el compuesto y conservar la descripción y los resultados agregados. |
| Galería HTML histórica | Conservar el original en custodia. Sus 85 miniaturas embebidas carecen de bloque EXIF GPS, pero sus identificadores por foto requieren revisión antes de volver a publicarla. |
| Portada, dos referencias de diseño y 12 capturas del MVP | Cotejar la autorización y el contenido visible. La portada también está dentro del APK experimental versionado y en el APK de su Release. Si falta autorización, decidir el retiro por separado y conservar los binarios actuales byte a byte. |
| Código, pruebas, informes agregados, curvas y modelos actuales | Conservar y verificar integridad y funcionamiento. |

[Catálogo fotográfico de referencia](../../datasets/public_reference/README.md) · [Auditoría de fuentes](AUDITORIA_PUBLICACION.md) · [Artistic-2.0](https://opensource.org/license/Artistic-2.0) · [Licencia de Casma](https://creativecommons.org/licenses/by-nc-nd/3.0/us/).

## Operación propuesta

1. Acordar el alcance y la ventana de mantenimiento. Archivar el trabajo sin publicar de los colaboradores y suspender los pushes mientras se prepara el reemplazo. Repetir el censo justo antes de actuar. La consulta inicial encontró dos ramas, tres etiquetas, cero forks visibles y cero PR abiertos o refs de PR visibles.
2. Revisar en privado la lista exacta de rutas, blobs y OID LFS. Ampliarla con la figura compuesta, la galería y los manifiestos con identificadores según el alcance aprobado. Mantener los manifiestos históricos, las particiones, las evidencias y los originales en custodia. El ZIP de reconstrucción publicado tiene cero fotos y contiene manifiestos históricos. Revisar su sustitución por una guía de acceso al custodio o su retiro.
3. Con aprobación, preparar la reescritura en un clon espejo aislado y sin acceso de escritura al remoto. Usar `git-filter-repo --sensitive-data-removal` con todas las rutas históricas aprobadas, incluidos renombres. Comprobar también los blobs Git y los punteros LFS correspondientes en todas las ramas y etiquetas. Ajustar la regla de `datasets/experimental_900/**` si el corpus se retira de la distribución pública. Conservar el respaldo y el repositorio de trabajo.
4. En el clon saneado, verificar que las rutas y objetos aprobados ya no sean alcanzables, cotejar hashes de APK y modelos, comprobar el manifiesto público y ejecutar pruebas Flutter y Python. Ejecutar el pipeline con `--history`, `--run06` y `--run06-images` hacia copias autorizadas en custodia. Registrar el mapeo de commits y etiquetas de referencias técnicas.
5. Autorizar por separado la publicación del historial saneado y los cambios temporales de protección de rama o de etiquetas. Restaurar protecciones y verificar las referencias y Releases remotas. Un commit normal que solo retire las rutas de las puntas reduce su exposición en esas vistas. Los objetos antiguos permanecen en el historial hasta completar el retiro correspondiente.
6. Coordinar con GitHub Support la revisión de cachés, referencias retenidas y objetos LFS huérfanos. La reescritura del historial Git por sí sola no purga LFS en el servidor. Documentar qué puede retirar GitHub para los datos de ubicación y qué debe resolverse con los titulares para las licencias. El borrado o la recreación del repositorio exige una aprobación distinta. [Retiro de datos sensibles](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/removing-sensitive-data-from-a-repository) · [Eliminación de objetos LFS](https://docs.github.com/en/repositories/working-with-files/managing-large-files/removing-files-from-git-large-file-storage).
7. Pedir al equipo que vuelva a clonar la versión limpia. Recuperar trabajo no publicado mediante parches revisados sobre la base nueva. Mantener los clones anteriores bajo custodia para evitar la reintroducción de los objetos retirados.

## Efectos y aprobaciones

Cambiarán los SHA de los commits reescritos y sus descendientes. Pueden verse afectados enlaces, etiquetas, firmas, automatizaciones y diffs de PR. GitHub y el equipo no controlan las descargas previas ni los clones de terceros. [Consecuencias documentadas por GitHub](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/removing-sensitive-data-from-a-repository#side-effects-of-rewriting-history).

Antes de actuar se requiere aprobar el alcance, el retiro de las rutas visibles y la publicación del catálogo en GitHub. La reescritura en el clon aislado y el force push requieren aprobación expresa. También se requiere autorizar los cambios de protecciones y etiquetas, el eventual retiro de activos de Releases y la solicitud a GitHub Support. La posible recreación del repositorio o eliminación de respaldos exige autorización aparte.
