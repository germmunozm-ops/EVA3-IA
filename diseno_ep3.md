# Diseño y protocolo de observabilidad

## Flujo

```text
Fixture sintético con etiqueta esperada
          |
          v
Medición del turno completo (reloj monotónico y CPU)
          |
          +-- observar > recuperar > planificar > responder > registrar
          |        Cada nodo almacena su tiempo y estado en la traza
          v
JSONL de trazas + JSON de métricas
          |
          v
Dashboard HTML local con filtros de categoría, escenario y resultado
```

## Protocolo

Un proceso y una sesión del modelo ya calibrada con un turno de calentamiento. Se mide una secuencia de 15 escenarios cinco veces en sesiones separadas por repetición. C04–C06 y C11–C12 comparten sesión dentro de cada repetición. La inicialización y el calentamiento se registran por separado. La prueba no estima confiabilidad poblacional ni desempeño bajo concurrencia. El orden es fijo. La base SQLite es temporal para cada ejecución.

Exactitud = coincidencia de acción, prioridad y artículo cuando se etiquetan, sobre turnos de entrada válida. Consistencia = escenarios repetidos con salida idéntica en todas sus repeticiones. Incluye validación. El desacierto puede ser consistente. Frecuencia de errores no esperados = excepciones en turnos válidos / turnos válidos. Consultas degradadas = recuperación con señal de error / turnos válidos. Los rechazos esperados quedan aparte. La latencia reporta p50/p95 por rango más cercano. Se mide el CPU del proceso, que puede superar la latencia por uso de varias hebras.

C02 se usó para identificar y ajustar la cobertura del artículo KB-01. Su reevaluación verifica la corrección dirigida en el mismo conjunto. Para evaluar generalización se requiere un conjunto independiente de paráfrasis y negativos. Los resultados y tiempos varían con el equipo y el estado del sistema.

## Datos y privacidad

El registro JSONL exporta ID aleatorio de ejecución, códigos de escenario, regla, métricas y estados de salida. El exportador usa una lista explícita de campos y omite mensajes, respuestas, identidad, sesión, ID del ticket y trazas de excepción. El dashboard funciona localmente sin CDN ni telemetría externa. El modelo puede descargarse en la primera ejecución. La prueba genera y elimina almacenamiento temporal con entradas ficticias. No ejecutes esta prueba con tickets reales.

El agente base guarda resúmenes y conversación en SQLite para operar. La minimización del exportador no cubre esos archivos. En un despliegue real habría que definir acceso por rol, retención y borrado de ambas clases de datos, y comprobar autenticación, auditoría, cifrado y base normativa con responsables de seguridad y privacidad antes de incluir usuarios.
