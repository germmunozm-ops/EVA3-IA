# Guion de defensa EP3

10 minutos de exposición y 10 de preguntas. Abran antes los dos dashboards. La demo divide la participación en tramos de aproximadamente cinco minutos. Completen las recomendaciones, justificaciones y reflexiones con sus propias palabras.

## 1. Observabilidad del agente de soporte interno

**0:00–0:40 · Integrante 1**

Hola, somos [nombres]. Continuamos con el agente de soporte interno de la EP2. Le añadimos observabilidad para medir la salida de cada turno, rastrear sus etapas y comparar los resultados antes y después de una corrección dirigida.

## 2. Qué medimos

**0:40–1:55 · Integrante 1**

Probamos dos versiones con los mismos quince escenarios y cinco repeticiones por escenario. De los setenta y cinco turnos, setenta fueron válidos y cinco se diseñaron para comprobar que el agente rechazara un dato inválido. La exactitud compara la salida con la etiqueta esperada. La consistencia comprueba si esa salida se repite. La latencia mide el tiempo transcurrido, y el CPU mide el tiempo consumido por el proceso, incluidas sus hebras. El modelo se calentó antes de comenzar la medición.

## 3. Trazas por turno

**1:55–3:00 · Integrante 1**

Cada turno incluye un ID de traza, la regla aplicada y los tiempos por nodo. La latencia total incluye trabajo fuera de los nodos. Por ejemplo, el estado del grafo también se recupera y se guarda. El dashboard consume los resultados exportados en JSON, y el JSONL mantiene un registro por turno. Las trazas contienen identificadores sintéticos y estados, y omiten los mensajes y las respuestas.

## 4. C02 · Una derivación repetible

**3:00–4:35 · Integrante 1**

La consulta breve sobre el buzón corporativo debía orientar con el procedimiento KB-01. En la base de la EP2 obtuvo 0,4449, ligeramente por debajo de 0,45. El agente aplicó R5 y escaló las cinco veces. Después de ampliar la descripción indexada de KB-01, aplicó R6 y orientó las cinco veces. El umbral y las reglas se mantuvieron. C10 siguió escalando una solicitud ajena al soporte. La comparación utiliza el mismo conjunto que detectó el caso, así que el resultado corresponde a esta corrección dirigida.

## 5. Demo del dashboard

**4:35–6:45 · Ambos**

[Integrante 1 hasta 5:00] Voy a mostrar cómo llegamos a la evidencia a partir del dashboard. [Entrega la palabra al integrante 2.]

[Integrante 2] En el panel base selecciono C02 y abro una de las trazas. Aquí se observan la regla R5 y la similitud. En el panel ajustado aplico el mismo filtro. La regla es R6 y el artículo recuperado es KB-01. Luego quito el filtro de escenario y selecciono «Consulta degradada». Aparecen cinco trazas de C09. En ellas se ve la indisponibilidad simulada y la salida controlada mediante R4.

## 6. Latencia y costo por etapa

**6:45–7:55 · Integrante 2**

En la ejecución ajustada, la latencia total p95 fue de 25,31 milisegundos. Registrar tuvo un p95 de 11,42 milisegundos y recuperar de 9,00. La escritura incluye codificar un vector y persistir el caso. Hace falta medir esas operaciones por separado para atribuirles el costo. El CPU mediano fue de 46,88 milisegundos y puede superar el tiempo de reloj porque contabiliza varias hebras.

## 7. Privacidad de la telemetría

**7:55–8:55 · Integrante 2**

El exportador registra métricas, códigos de escenario y estados. Los mensajes, las respuestas, la identidad y el ID de ticket quedan fuera de la telemetría exportada. Estas medidas se verifican con datos de prueba. El agente original conserva estado operativo para mantener la sesión. Un entorno productivo requiere validar sus permisos, retención y borrado, además de la autenticación y la revisión de privacidad.

## 8. Mejoras y cierre

**8:55–10:00 · Integrante 2**

[Presenten las recomendaciones que el equipo escribió en el informe. Vinculen una a las trazas de registrar y recuperar, y otra al caso C02 o a la contingencia C09. En cada caso expliquen qué medirían para decidir si funcionó. Cierren con una conclusión propia y una contribución concreta de cada integrante.]

Gracias. Quedamos disponibles para sus preguntas.
