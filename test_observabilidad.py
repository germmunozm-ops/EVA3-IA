import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from observabilidad import ObservedAgent, measure, summarize


class ObservabilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.storage = TemporaryDirectory()
        cls.addClassCleanup(cls.storage.cleanup)
        cache = os.getenv("SUPPORT_MODEL_CACHE", "runtime/model_cache")
        cls.agent = cls.enterClassContext(ObservedAgent(Path(cls.storage.name), cache))

    def test_filtered_trace_and_article_regression(self):
        rows = []
        for i in (1, 2):
            case = {"id": "correo", "group": "Acceso", "input": "No puedo acceder al buzón corporativo",
                    "args": {"affected": 1}, "expected": {"accion": "orientar", "articulo": "KB-01"}}
            row = measure(self.agent, case, i, f"secreto-sesion-{i}", "prueba")
            self.assertTrue(row["coincide"])
            self.assertEqual([n["nodo"] for n in row["nodos"]],
                             ["observar", "recuperar", "planificar", "responder", "registrar"])
            serialized = json.dumps(row, ensure_ascii=False)
            for secret in ("buzón corporativo", "secreto-sesion", "equipo_sintetico", "T-"):
                self.assertNotIn(secret, serialized)
            rows.append(row)
        self.assertEqual(summarize(rows)["consistentes"], 1)

    def test_degradation_and_validation_are_distinct(self):
        degraded = {"id": "red", "group": "Contingencia", "input": "Falla de VPN",
                    "args": {"affected": 1, "service": "vpn", "unavailable": True},
                    "expected": {"accion": "escalar"}}
        invalid = {"id": "datos", "group": "Validación", "input": "Falla de VPN",
                   "args": {"affected": 0}, "expected": {"error": "entrada_invalida"}}
        a = measure(self.agent, degraded, 1, "fallo", "prueba")
        b = measure(self.agent, invalid, 1, "validacion", "prueba")
        self.assertEqual(a["nodos"][1]["resultado"], "consulta_indisponible")
        self.assertEqual(a["regla"], "R4")
        self.assertFalse(b["nodos"])
        s = summarize([a, b])
        self.assertEqual((s["degradados"], s["errores_esperados"], s["errores"]), (1, 1, 0))
