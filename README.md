# EP3 · Observabilidad del agente de soporte interno

Continuación del agente de la EP2. Mide turnos y nodos del grafo sobre casos ficticios. El dashboard es interactivo, se abre como archivo HTML y funciona sin servidor ni dependencias del navegador.

## Revisión rápida

- Abre `evidencias/ep3/final/dashboard.html` en el navegador. Usa el filtro C02 y despliega las etapas. Contrástalo con `evidencias/ep3/base/dashboard.html`.
- `evidencias/ep3/{base,final}/metricas.json` contiene resumen, entorno y trazas. Cada JSONL contiene una traza por línea. `evidencias/ep3/pruebas.txt` contiene la salida de las pruebas.
- Consulta `docs/diseno_ep3.md` para el esquema, las definiciones, el alcance de medición y la política de datos. Las etiquetas y las entradas de prueba están en `data/escenarios_ep3.json`.

## Reproducir en Windows

Desde la carpeta que contiene este README, con Python 3.12 instalado:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
.\.venv\Scripts\python.exe observabilidad.py --kb data/conocimiento_ep2.json --output runtime/ep3/base
.\.venv\Scripts\python.exe observabilidad.py --output runtime/ep3/final
Start-Process .\runtime\ep3\final\dashboard.html
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

En macOS o Linux, crea el entorno con `python3.12 -m venv .venv`, usa `.venv/bin/python` y abre el HTML desde el explorador. La primera ejecución descarga el modelo. Si ya está en caché, pasa `--cache RUTA` al script y define `SUPPORT_MODEL_CACHE` con esa ruta para las pruebas. El panel generado incluye una copia local de la telemetría.

Para probar el agente por separado, ejecuta `python -m soporte chat --owner ana_demo --session prueba-nueva --service correo` con el Python de tu entorno.

## Entrega

Sube el contenido de esta carpeta a la raíz de tu repositorio de GitHub o GitLab. Conserva `evidencias` y el `README.md`. Excluye `runtime`, `.venv`, `.env` y `__pycache__` si haces una carga manual. Agrega la URL publicada al informe y comprueba el acceso del docente. Consulta la pauta para enviar informe y enlace por AVA y por el correo del docente.
