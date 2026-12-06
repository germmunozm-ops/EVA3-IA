# Agente de soporte interno

Proyecto académico de referencia para ISY0101, Evaluación Parcial 2. Organización y solicitudes ficticias. Es una propuesta nueva y no evidencia la continuidad de una EP1 existente: confirmar ese alcance con el docente.

## Qué hace

Un agente basado en reglas consulta procedimientos, razona un plan explícito, escribe tickets y decide si preguntar, orientar, escalar o cerrar. Usa LangGraph para ejecutar el grafo y herramientas `@tool` de LangChain Core. **No utiliza un LLM generativo**. La IA local es un modelo neuronal de embeddings multilingües para recuperación semántica. La autonomía consiste en seleccionar y ejecutar herramientas y rutas según el estado y el impacto declarado.

Servicios: correo, VPN, impresoras, carpetas compartidas y seguridad. El escalamiento se registra en SQLite; no se envían correos ni se integra una mesa de ayuda real. Las instrucciones provienen de una base ficticia que el equipo debe validar.

## Requisitos y preparación

Python 3.12 de 64 bits, internet durante la instalación y primera descarga del modelo. Se probó en Windows con Python 3.12. Use una carpeta local con permisos de escritura. No se requieren claves de API ni GPU. Reserve espacio para dependencias y modelo (varios cientos de MB).

Desde la raíz del proyecto, en PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
.\.venv\Scripts\python.exe -m soporte demo
```

Si usa otro sistema, cree el entorno con `python3.12 -m venv .venv` y ejecute `.venv/bin/python`. El archivo `requirements.txt` contiene las dependencias directas y el lock fija también las transitivas del entorno probado. No copie `work/deps` ni rutas del equipo de autoría.

La primera ejecución descarga el modelo `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`, variante ONNX de Qdrant (~0,22 GB según catálogo FastEmbed). Espere a que termine. FastEmbed deja los archivos en `runtime/model_cache/`. Después puede trabajar localmente con la caché disponible; ensaye la demo sin red antes de exponer. La caché y las bases no están incluidas en el ZIP.

## Demo en vivo

```powershell
.\.venv\Scripts\python.exe -m soporte chat --owner ana_demo --session defensa-01 --service correo
```

Escriba los siguientes turnos:

1. `No puedo entrar a mi correo` → solicita número de afectados.
2. `/afectados 1` → muestra KB-01 y mantiene abierto el ticket.
3. `/afectados 20` → actualiza el mismo ticket a prioridad crítica y escala.
4. `/salir` → termina la consola.

Una sesión representa UNA incidencia. Para otra incidencia use otro `--session`. Los campos de impacto son estructurados: escribir «veinte afectados» en lenguaje natural no sustituye `/afectados 20` ni `--affected 20`. La clasificación del servicio puede inferirse semánticamente si no se proporciona; los indicadores explícitos prevalecen. No hay interpretación general del lenguaje ni ejecución libre de comandos.

La demo automática cubre ocho escenarios y escribe `evidencias/demo-<id>.json`:

```powershell
.\.venv\Scripts\python.exe -m soporte demo
```

El comando `ask` sirve para demostrar continuidad incluso entre procesos:

```powershell
.\.venv\Scripts\python.exe -m soporte ask --owner ana --session correo-01 --message "No puedo entrar al correo" --service correo --affected 1
.\.venv\Scripts\python.exe -m soporte ask --owner ana --session correo-01 --message "Recuperé el servicio" --resolved
.\.venv\Scripts\python.exe -m soporte ask --owner ana --session correo-02 --message "Mi buzón rechaza el acceso" --service correo --affected 1
```

En la tercera consulta, `retrieval.cases` muestra el antecedente resuelto de la primera sesión. El comando devuelve JSON con respuesta, plan, prioridad, fuente, puntuación y traza.

Otros escenarios:

```powershell
.\.venv\Scripts\python.exe -m soporte ask --session seguridad-01 --message "Posible phishing" --security --affected 1
.\.venv\Scripts\python.exe -m soporte ask --session consulta-01 --message "No conecta la VPN" --service vpn --affected 1 --unavailable
.\.venv\Scripts\python.exe -m soporte ask --session desconocido-01 --message "Reservar un hotel" --affected 1
```

`--unavailable` inyecta un fallo de consulta para probar la contingencia. No representa una caída real. `--outage` declara una caída general. Los flags de seguridad y caída permanecen en la incidencia salvo actualización explícita mediante la API Python; estos casos se mantienen escalados para revisión humana. `--resolved` es una confirmación explícita del solicitante, no una verificación técnica del servicio.

## Arquitectura

```mermaid
flowchart TD
 U[Solicitante y campos estructurados] --> O[Observar y actualizar estado]
 O --> C[consultar_contexto]
 C --> K[Base de conocimiento y embeddings]
 C --> M[Casos resueltos del solicitante en SQLite]
 C --> P[razonar_plan]
 P --> D{Condiciones y prioridad}
 D --> Q[Preguntar]
 D --> R[Orientar con fuente]
 D --> E[Escalar a revisión humana]
 D --> F[Cerrar por confirmación]
 Q --> W[escribir_ticket]
 R --> W
 E --> W
 F --> W
 W --> T[(Tickets y eventos SQLite)]
 O -. estado por sesión .-> CP[(Checkpoints SQLite)]
```

Véase `docs/arquitectura.mmd` y `docs/diseno.md`. El código ejecutable es la fuente de verdad. Cada turno sigue observar → recuperar → planificar → una de cuatro acciones → registrar. Los nombres de herramientas aparecen en `trace` y en los eventos.

## Memoria y recuperación

- **Corto plazo:** estado tipado con servicio, impacto, seguridad, ticket, contador de turnos y últimos ocho mensajes. Descripción inicial y última actualización acotadas a 400 caracteres cada una.
- **Continuidad:** `SqliteSaver` conserva checkpoints por clave derivada de solicitante y sesión. El último estado se recupera tras reiniciar el proceso.
- **Largo plazo:** tabla `tickets` en `casos.db`, con resumen y vector del caso. Tabla `events` con plan, regla, ruta y request_id. Solo los casos confirmados como resueltos se ofrecen como antecedentes.
- **Recuperación semántica:** modelo multilingüe local de 384 dimensiones, similitud coseno, top 2 y umbral 0,45. Si existe servicio explícito, filtra los artículos y casos por servicio. Los casos históricos se filtran por solicitante y excluyen el ticket actual.
- Los antecedentes históricos se muestran como contexto, sin convertirlos en procedimientos autorizados. La respuesta usa la base de conocimiento.
- Los checkpoints crecen en disco; no hay borrado por antigüedad. El historial activo acotado no implica retención limitada de datos persistidos.

## Política de decisión

Reglas evaluadas en orden:

| Regla | Condición | Acción |
|---|---|---|
| R1 | Seguridad, caída declarada o al menos diez afectados | Escalar, crítica |
| R2 | Recuperación confirmada y sin condición R1 | Cerrar |
| R3 | Falta número de afectados | Preguntar |
| R4 | Consulta indisponible | Escalar |
| R5 | Sin servicio o similitud menor que 0,45 | Escalar |
| R6 | Procedimiento pertinente e impacto conocido | Orientar |

Prioridad: crítica por R1, alta entre tres y nueve afectados, normal para uno o dos. El impacto declarado se conserva hasta actualizarlo. Cada turno recalcula el plan. No se cierra automáticamente un caso por haber enviado instrucciones. La confirmación de recuperación es una entrada explícita del usuario y no un diagnóstico remoto.

## Pruebas y evidencias

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Las pruebas usan el modelo real, no vectores ficticios. La primera ejecución también puede descargarlo. Cubren continuidad, cambio de impacto, seguridad, consulta indisponible, solicitud desconocida, paráfrasis semántica, casos entre sesiones, aislamiento por solicitante, reinicio, escritura sin duplicar la última petición, historial acotado y validación de entradas. La prueba de historial recorre seis turnos, por lo que no demuestra desempeño de duración ilimitada.

`evidencias/pruebas.txt`, `demo_consola.txt`, `demo-*.json` y `entorno.json` contienen evidencia de una ejecución real. Estos resultados verifican el prototipo y no miden exactitud general, carga concurrente ni seguridad en producción. Si modifican el código, vuelvan a ejecutarlos y sustituyan las evidencias por sus propios resultados. No declaren resultados que no hayan observado.

## Estructura

```text
soporte/agent.py           Grafo, política y herramientas
soporte/memory.py          SQLite y búsqueda semántica
soporte/__main__.py        Consola y CLI
soporte/demo.py            Ocho escenarios automáticos
data/conocimiento.json    Cinco procedimientos ficticios
tests/test_agent.py        Pruebas de integración
docs/                     Arquitectura, informe fuente y defensa
evidencias/               Resultados ejecutados
requirements*.txt         Dependencias
```

## Limitaciones y alcance técnico

Es un prototipo monousuario local, con ejecución secuencial. No tiene autenticación real, autorización organizacional, cifrado de bases, control de concurrencia, clasificación clínica o legal, notificaciones reales ni reparación automática. El aislamiento por `owner` demuestra filtrado lógico, pero cualquier operador local puede elegir otro identificador. Usar únicamente datos ficticios.

La búsqueda recorre linealmente los casos: no se ha validado escalabilidad. El umbral 0,45 es una configuración inicial, no una probabilidad ni un valor optimizado. La base tiene solo cinco entradas. El modelo limita el tamaño de entrada a 128 tokens; descripciones extensas pueden truncarse. No existe un LLM que invente respuestas ni planifique herramientas arbitrarias. La política es deliberadamente acotada.

La operación de ticket y evento es transaccional, pero el checkpoint usa otra base. No existe una transacción distribuida entre ambas. `request_id` evita duplicar eventos al repetir una escritura; la API devuelve el estado guardado al repetir la última petición completada. No se promete recuperación exactamente una vez ante cualquier fallo ni repetición de una petición antigua después de otras nuevas. Use identificadores de petición únicos.

## Repositorio y entrega

El paquete está preparado para crear un repositorio. Todavía **no tiene URL pública**. En GitHub o GitLab cree un repositorio vacío, sin credenciales en los archivos. Desde esta carpeta:

```powershell
git init
git add .
git commit -m "Implementa agente académico de soporte interno"
git branch -M main
git remote add origin URL_REAL_DEL_REPOSITORIO
git push -u origin main
```

Configure su propia identidad de Git si se solicita. Reemplace la URL del informe, confirme acceso del docente y suba informe y enlace a AVA y al correo indicado por el docente. Los comandos son instrucciones para el equipo: no se ha publicado ni enviado nada.

## Autoría y uso de IA

Codex se utilizó para proponer el caso, generar código de referencia, pruebas, documentación y apoyo visual. Los integrantes deben revisar y declarar este alcance real. Las justificaciones, conclusiones y reflexiones personales están reservadas al equipo. La pauta limita el uso de IA y exige ideas y análisis propios: confirmar con el docente la aceptación del código asistido antes de presentarlo como trabajo evaluado. No atribuir al equipo autoría o validación que aún no haya realizado.

## Referencias

Ver `docs/referencias.md` para fuentes en APA y enlaces de documentación oficial. `docs/guia_defensa.md` contiene el reparto de diez minutos y preguntas para ensayar. `docs/matriz_evaluacion.md` relaciona IE1 a IE10 con los entregables y pendientes.

## Personalizar y regenerar el informe

1. Editar `docs/informe_datos.json`: nombres, sección, docente, fecha, URL y textos propios.
2. Instalar el generador: `python -m pip install -r requirements-informe.txt`.
3. Regenerar: `python docs/generar_informe.py --out entrega/Informe_EP2.pdf`.
4. Abrir el PDF, verificar los campos completados y confirmar que no supere cinco páginas. Al ampliar los textos personales, el diseño puede necesitar ajustes en el generador.
5. Editar también nombres, justificaciones y cierre de `entrega/Presentacion_EP2.pptx`. Las notas de las diapositivas incluyen los tiempos y fuentes.

La versión inicial del informe es una base técnica con secciones pendientes del equipo. No enviarla con los marcadores entre corchetes. El paquete contiene el desarrollo y evidencia de referencia, no una garantía de aprobación.
