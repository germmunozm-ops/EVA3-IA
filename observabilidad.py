"""Instrumentación local por turno y por nodo del agente de la EP2."""
import argparse
from collections import Counter, defaultdict
from contextvars import ContextVar
from datetime import datetime, timezone
from functools import wraps
import json
import math
import platform
from pathlib import Path
import tempfile
from time import perf_counter_ns, process_time_ns
from uuid import uuid4

from soporte.agent import SupportAgent

TRACE = ContextVar("trace", default=None)
ROOT = Path(__file__).resolve().parent

def ms(clock, start):
    return round((clock() - start) / 1_000_000, 3)

def span(name, method):
    @wraps(method)
    def measured(state):
        trace = TRACE.get()
        if trace is None:
            return method(state)
        start = perf_counter_ns()
        event = {"nodo": name, "resultado": "ok"}
        try:
            result = method(state)
            if name == "recuperar" and "error" in result["retrieval"]:
                event["resultado"] = "consulta_indisponible"
            return result
        except Exception:
            event["resultado"] = "excepcion"
            raise
        finally:
            event["ms"] = ms(perf_counter_ns, start)
            trace.append(event)
    return measured

class ObservedAgent(SupportAgent):
    def __init__(self, *args, **kwargs):
        for method, node in {
            "observe": "observar", "retrieve": "recuperar",
            "plan": "planificar", "respond": "responder", "persist": "registrar",
        }.items():
            setattr(self, method, span(node, getattr(self, method)))
        super().__init__(*args, **kwargs)

def measure(agent, fixture, repetition, session, run_id):
    spans = []
    token = TRACE.set(spans)
    start, cpu = perf_counter_ns(), process_time_ns()
    output, failure = {}, None
    try:
        output = agent.run("equipo_sintetico", session, fixture["input"], **fixture["args"])
    except Exception as exc:
        failure = "entrada_invalida" if isinstance(exc, ValueError) else "excepcion"
    finally:
        elapsed, cpu_ms = ms(perf_counter_ns, start), ms(process_time_ns, cpu)
        TRACE.reset(token)
    hits = output.get("retrieval", {}).get("knowledge", [])
    actual = {"accion": output.get("action"), "prioridad": output.get("priority"),
              "articulo": hits[0]["id"] if hits and output.get("action") == "orientar" else None,
              "error": failure}
    expected = fixture["expected"]
    return {
        "id": f"{run_id}-{repetition:02d}-{fixture['id']}", "escenario": fixture["id"],
        "categoria": fixture["group"], "repeticion": repetition,
        "resultado": actual, "esperado": expected,
        "coincide": all(actual[key] == value for key, value in expected.items()),
        "regla": output.get("reason", "").split(":")[0] or None,
        "degradado": "error" in output.get("retrieval", {}),
        "score": round(hits[0]["score"], 4) if hits else None,
        "latencia_ms": elapsed, "cpu_ms": cpu_ms, "nodos": spans,
    }

def percentile(values, p):
    values = sorted(values)
    return values[math.ceil(p * len(values)) - 1] if values else None

def summarize(rows):
    valid = [r for r in rows if r["esperado"].get("error") is None]
    groups, nodes = defaultdict(list), defaultdict(list)
    for row in rows:
        groups[row["escenario"]].append(json.dumps(row["resultado"], sort_keys=True))
        for span in row["nodos"]:
            nodes[span["nodo"]].append(span["ms"])
    repeated = [g for g in groups.values() if len(g) > 1]
    stable = sum(len(set(g)) == 1 for g in repeated)
    return {
        "turnos": len(rows), "validos": len(valid),
        "aciertos": sum(r["coincide"] for r in valid),
        "consistentes": stable, "escenarios_repetidos": len(repeated),
        "errores": sum(r["resultado"]["error"] is not None for r in valid),
        "errores_esperados": sum(r["esperado"].get("error") is not None and r["coincide"] for r in rows),
        "degradados": sum(r["degradado"] for r in valid),
        "p50_ms": percentile([r["latencia_ms"] for r in valid], .5),
        "p95_ms": percentile([r["latencia_ms"] for r in valid], .95),
        "cpu_p50_ms": percentile([r["cpu_ms"] for r in valid], .5),
        "reglas": dict(Counter(r["regla"] or "sin_regla" for r in rows)),
        "nodos": {name: {"p50_ms": percentile(times, .5), "p95_ms": percentile(times, .95),
                          "total_ms": round(sum(times), 3)} for name, times in nodes.items()},
    }

def render_dashboard(results, output):
    # Escapa '<' para que el JSON permanezca dentro del bloque script.
    encoded = json.dumps(results, ensure_ascii=False).replace("<", "\\u003c")
    template = (ROOT / "dashboard_template.html").read_text(encoding="utf-8")
    output.write_text(template.replace("__TELEMETRY_DATA__", encoded), encoding="utf-8")

def run_benchmark(cache, out, repetitions, kb_path=None):
    if repetitions < 2:
        raise ValueError("Se necesitan al menos dos repeticiones para evaluar consistencia.")
    fixtures = json.loads((ROOT / "data" / "escenarios_ep3.json").read_text(encoding="utf-8"))
    run_id = uuid4().hex[:10]
    rows = []
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="bench-", dir=out) as temp:
        start = perf_counter_ns()
        with ObservedAgent(temp, cache, kb_path=kb_path) as agent:
            setup_ms = ms(perf_counter_ns, start)
            warmup = measure(agent, fixtures[0], 0, "calentamiento", run_id)
            if warmup["resultado"]["error"] or warmup["degradado"]:
                raise RuntimeError("Falló el calentamiento del agente real.")
            for repetition in range(1, repetitions + 1):
                for fixture in fixtures:
                    session = f"{repetition}-{fixture.get('session', fixture['id'])}"
                    rows.append(measure(agent, fixture, repetition, session, run_id))
    result = {"ejecucion": run_id, "utc": datetime.now(timezone.utc).isoformat(),
              "python": platform.python_version(), "sistema": platform.system(),
              "repeticiones": repetitions, "inicio_ms": setup_ms,
              "base_conocimiento": kb_path.name if kb_path else "conocimiento.json",
              "calentamiento_ms": warmup["latencia_ms"],
              "resumen": summarize(rows), "trazas": rows}
    (out / "metricas.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    (out / "trazas.jsonl").write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
    render_dashboard(result, out / "dashboard.html")
    return result

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=ROOT / "runtime" / "model_cache")
    parser.add_argument("--output", type=Path, default=ROOT / "runtime" / "observabilidad")
    parser.add_argument("--repeticiones", type=int, default=5)
    parser.add_argument("--kb", type=Path, help="Base de conocimiento alternativa para comparar.")
    args = parser.parse_args()
    result = run_benchmark(args.cache, args.output, args.repeticiones, args.kb)
    print(json.dumps(result["resumen"], ensure_ascii=False, indent=2))
