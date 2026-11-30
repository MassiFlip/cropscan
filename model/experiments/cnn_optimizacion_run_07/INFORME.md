# CropScan · Corrida experimental 07

**Decisión.** Conservar la CNN 05 como referencia. La corrida 07 terminó ocho ajustes en CPU. Todos los ajustes mantuvieron seis falsos positivos de seis al preservar el único positivo de validación principal. En la comparación histórica con el corte congelado, la CNN 07 pasó de los 48 falsos positivos de la referencia a 85. El modelo Keras queda archivado para reproducibilidad. La condición de exportación a TFLite no se alcanzó. [Protocolo](PROTOCOLO.md) · [Selección congelada](seleccion_congelada.json).

## Datos y controles

Se reconstruyó en memoria el conjunto de trabajo desde los archivos privados y sus manifiestos verificados por SHA-256. Se recuperaron **258 originales sanos y 2 con queresa documentada** para los ajustes. La partición principal entró con 252 sanas de Chapingo y un positivo de Casma. Validó con seis hojas sanas de Rungwe y un positivo de Queensland. La prueba de sensibilidad invirtió ambos pares. Los cuatro grupos se trataron como grupos completos de procedencia porque faltan unidades productivas documentadas. La separación por grupo y los hashes distintos se comprobaron. El inventario por fotografía se conserva en custodia privada.

El conteo histórico contiene 350 originales y 550 aumentos. Los **444 aumentos positivos** proceden de tres fotografías de Casma. **296** corresponden a dos originales de *Fiorinia fioriniae*, cuya compatibilidad con el alcance quedó pendiente. Se excluyeron del 07. Los otros 148 proceden del original de Casma C. También quedaron fuera los positivos sin especie individual documentada, la imagen con anotación editorial y las etiquetas comerciales *Good*. El grupo Motupe y el lote sano Agrocomputation quedaron fuera de ajustes y calibración. El test histórico de 86 originales se abrió después de congelar el modelo, su hash y los cortes. Sus resultados se declaran descriptivos porque ya se examinaron en corridas anteriores y contienen una única positiva. [Conteos y ejecución](resultado.json).

## Entrenamiento y validación

Se usó la CNN compacta de ancho 16, con pesos nuevos, semilla 42, RGB de 160 × 160 y escalado interno 1/255. Se equilibró la pérdida por clase y grupo en cada lote. El muestreo rotó hasta 24 sanas originales por época. Los tratamientos aumentados generaron en memoria hasta cinco variantes por positivo, con cambios suaves de brillo, contraste, encuadre y rotación. Se probaron decaimiento de pesos, suavizado de etiquetas, dos tasas con aumentos y una intervención adicional en la periferia. Las ocho ejecuciones restauraron la primera época tras cinco épocas ejecutadas. [Parámetros y versiones](estado.json) · [Historial por época](historial.json) · [Curvas](curvas.png).

| Tratamiento | Falsos positivos en principal (6 sanas) | Falsos positivos en invertida (252 sanas) |
| --- | ---: | ---: |
| Originales · Adam 0,001 | 6 | 252 |
| Aumentos · Adam 0,0007 | 6 | 0 |
| Aumentos · Adam 0,0003 | 6 | 0 |
| Aumentos y periferia · Adam 0,0007 | 6 | 0 |

Los cortes de la tabla conservan el único positivo de cada validación. En la invertida, los aumentos permitieron separar el único positivo de Casma de las sanas de Chapingo. Ese resultado depende de la combinación de fuentes. La intervención de periferia tampoco redujo los falsos positivos de la principal. El desempate fijado seleccionó **aumentos con Adam 0,0003**. En la principal, tanto la CNN 05 como cualquier tratamiento de la 07 clasificaron las siete fotos como queresa bajo sus cortes de retención. En la CNN 07, el corte elegido fue 0,0. Un corte así es un diagnóstico de falta de separación útil. [Métricas de validación](validacion.json).

La pérdida balanceada del tratamiento elegido bajó de 0,6927 a 0,6911 en originales de entrenamiento y subió de 0,6935 a 0,6946 en validación. Su exactitud de entrenamiento llegó al 100 % desde la segunda época y la de validación quedó en 14,29 %. Las curvas confirman una brecha en esos grupos. El contraste entre particiones indica que el rendimiento depende de la procedencia. Estos datos no permiten atribuir esa dependencia a una limitación de la arquitectura.

## Comparación histórica descriptiva

Filas de la matriz en orden real sana y queresa. Columnas en el mismo orden para las clases predichas.

| Métrica | CNN 05 a 0,5 | CNN 07 con el corte congelado |
| --- | ---: | ---: |
| Exactitud | 44,19 % | 1,16 % |
| Precisión sana | 100,00 % | Indefinida |
| Recall sana | 43,53 % | 0,00 % |
| F1 sana | 0,6066 | 0,0000 |
| Precisión queresa | 2,04 % | 1,16 % |
| Recall queresa | 1/1 | 1/1 |
| F1 queresa | 0,0400 | 0,0230 |
| **F1 macro** | **0,3233** | **0,0115** |
| Falsos positivos / falsos negativos | 48 / 0 | 85 / 0 |
| Matriz | `[[37, 48], [0, 1]]` | `[[0, 85], [0, 1]]` |

Los 85 falsos positivos de la 07 pertenecen al lote Agrocomputation. La única positiva pertenece a Motupe. Usar 0,5 como corte de la 07 en esta comparación descriptiva dio la misma matriz. El intervalo de puntuaciones positivas de la 07 para las 86 fotos fue 0,50029–0,50082. Su pérdida balanceada histórica quedó cerca de `ln(2)`, coherente con puntuaciones casi constantes y discriminación insuficiente al corte congelado. Reajustar solo el corte de la 05 sobre la validación 07 también dio 85 falsos positivos en la comparación histórica. [Métricas, matrices y resultados por origen](test_historico_descriptivo.json) · [Figura de matrices](matriz_historica.png).

## Qué explica la evidencia

- **Procedencia y fondo.** La clase y la procedencia están confundidas en la muestra disponible. En el test histórico, la 05 se equivocó en 22/22 sanas con cartón dominante, 3/3 con empaques, 6/6 con panel oscuro y 17/54 con fondo neutro claro. El fruto, el órgano, la procedencia y el fondo cambian juntos. Estas asociaciones sirven para planificar capturas cruzadas. El ensayo de neutralización del anillo periférico no aisló un efecto que explique esos errores. [Diagnóstico por fondo](diagnostico_fondos.json).
- **Iluminación y decodificación.** Ajustar ±8 % el brillo, atenuar el borde o convertir el perfil a sRGB y componer el canal alfa en la validación principal tuvo efectos pequeños. La variación máxima observada en la puntuación de la 05 fue 0,0030 con brillo. La prueba con sRGB y alfa cambió la salida de la 05 en como máximo 0,00000012. La revisión del código confirmó el orden de clases, entrada RGB 0–255 y una sola normalización en el modelo. Se reprodujo exactamente la matriz histórica de la 05 en CPU. La equivalencia píxel a píxel entre Pillow y Android queda sin medir. [Pruebas de preprocesamiento](auditoria_preprocesamiento.json).
- **Calibración.** La mediana de las puntuaciones de los 48 falsos positivos históricos de la 05 fue 0,9966. Treinta y ocho superaron o igualaron 0,99. La validación principal tiene evidencia insuficiente para estimar calibración o fijar un corte de campo. El orden de puntuaciones y las ganancias de la partición invertida son específicos de esta prueba.
- **Aumentos y generalización.** El 07 redujo el uso de derivados y excluyó material fuera del alcance, con una mejora de separación limitada a la partición invertida. El contraste entre ambas particiones no justifica aumentar épocas ni cambiar la arquitectura con estos resultados.

## Entregables, verificación y siguiente muestra

El candidato `cropscan_run07_candidato.keras` está archivado en custodia privada con SHA-256 `20cd1eb927fd9c2ed01d8bc6b9787cbfb66446a81fe647902f830f6121219d81`. Se repitió la configuración congelada en CPU con pesos idénticos, el mismo umbral y diferencia máxima **0** en las puntuaciones de validación. Se verificaron los hashes Keras y TFLite de la CNN 05 en custodia. Pasaron **11 pruebas Python**. El modelo de la app y el APK se conservaron. [Prueba de repetición](reproducibilidad.json).

**Estado de las metas.** El recall de queresa del 85 % sigue sin acreditarse con un único positivo histórico. El F1 macro de 0,85 no se alcanzó en la comparación histórica y la evaluación de campo independiente sigue pendiente. REQ-02 requiere un conjunto Naval de Huaral con etiquetas verificadas y separación por unidad productiva.

El inventario de Campo tiene **0 originales verificados por clase**. El proyecto exige al menos **300 etiquetadas por clase** y al menos **90 % de calidad aprobada**. Una planificación inicial dentro de ese cupo sería 180 para entrenamiento, 40 para validación y 80 para prueba por clase. Se deben reservar unidades productivas completas antes de entrenar y ampliar el cupo si la correlación por parcela reduce la cantidad efectiva de muestras. Como referencia de precisión, 75 aciertos sobre 80 positivos independientes darían un recall de 93,75 % y un límite inferior Wilson del 95 % de 86,19 %. La cifra es un ejemplo de planificación para recall. El intervalo de F1 debe estimarse con las dos clases y considerando los grupos de muestreo.

Las capturas prioritarias son frutos sanos y con queresa documentada, y hojas de ambas condiciones si entran en el flujo de la app, dentro de las mismas parcelas y con iluminación, cámara, encuadre y fondo comparables. Registrar parcela, árbol, fruto, sesión, fecha, variedad, permiso y evidencia del especialista. Repartir los fondos tanto dentro de cada clase como entre clases. Variar parcelas, fechas y cámaras. Los aumentos pueden complementar el entrenamiento una vez cubiertos estos grupos.

## Reproducción

Desde la raíz del proyecto, con Python 3.13, las dependencias de [requirements.txt](../requirements.txt) y el acceso autorizado a la custodia. Los directorios de salida y de trabajo deben ser nuevos.

```powershell
$snapshot = Join-Path $env:LOCALAPPDATA 'CropScan/Custodia/b3b3030-20261129/snapshot'
$env:TF_ENABLE_ONEDNN_OPTS = '0'
python model/run_07.py $snapshot .tooling/run07-repeticion .tooling/run07-repeticion-trabajo
python model/run_07_diagnostics.py $snapshot .tooling/run07-repeticion
python model/run_07_diagnostics.py $snapshot .tooling/run07-repeticion --repeat-validation
python -m unittest discover -s model/tests -v
```
