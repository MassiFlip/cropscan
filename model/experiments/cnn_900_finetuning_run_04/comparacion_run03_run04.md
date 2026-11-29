# Comparación experimental de las corridas 03 y 04

Las dos corridas usan las mismas 86 fotos ya examinadas y la clase con mayor puntuación. El checkpoint de la corrida 04 se eligió antes de inferir sobre prueba, usando solo la pérdida de validación.

| Indicador | Corrida 03 | Corrida 04 · época adicional 2 |
| --- | ---: | ---: |
| Pérdida de validación | 6,461090 | 6,293746 |
| Exactitud de validación | 50 % | 50 % |
| Pérdida de prueba | 4,770127 | 4,576458 |
| Exactitud de prueba | 34,88 % (30/86) | 36,05 % (31/86) |
| F1 macro de prueba | 0,2716 | 0,2784 |
| Falsos positivos | 56/85 | 55/85 |
| Falsos negativos | 0/1 | 0/1 |
| Matriz de confusión (etiqueta real × predicción) | `[[29, 56], [0, 1]]` | `[[30, 55], [0, 1]]` |

En ambas matrices el orden de las clases es sana y con queresa.

| Clase | Precisión 03 → 04 | Recall observado 03 → 04 | F1 03 → 04 |
| --- | ---: | ---: | ---: |
| Sana | 100 % → 100 % | 34,12 % → 35,29 % | 0,5088 → 0,5217 |
| Con queresa | 1,75 % → 1,79 % | 1/1 → 1/1 | 0,0345 → 0,0351 |

La única foto que cambió de clase fue `agro227_24.png`, etiquetada como sana. Su puntuación de posible queresa pasó de 0,57661 a 0,47415. Los otros 55 falsos positivos permanecieron. La mejora neta fue de un acierto y 0,0068 de F1 macro. La validación contiene ocho fotos con una positiva. La prueba contiene otra positiva y ya se usó en comparaciones previas. La mejora de pérdida respalda guardar la corrida 04 como candidata experimental. Para la demostración y el APK se conserva la CNN anterior. El cambio de un caso es insuficiente para afirmar una mejora generalizable o acreditar el objetivo de recall del 85 %.

[Resultados de la corrida 03](../cnn_900_github_run_03/INFORME.md) · [Métricas de las dos corridas](metricas.json) · [Verificación pareada y recarga](verificacion_publica.json) · [Contrato y paridad TFLite](status_publico.json).
