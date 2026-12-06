"""Memoria de casos y recuperación vectorial local, sin servicios externos."""
import json
import sqlite3
from pathlib import Path
import numpy as np
from fastembed import TextEmbedding

MODEL = 'sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2'


class SemanticMemory:
    def __init__(self, root: Path, cache: Path, kb_path: Path | None = None):
        root.mkdir(parents=True, exist_ok=True)
        cache.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(root / 'casos.db')
        self.db.row_factory = sqlite3.Row
        self.db.executescript('''
        CREATE TABLE IF NOT EXISTS tickets(
          id TEXT PRIMARY KEY, owner TEXT NOT NULL, session TEXT NOT NULL,
          payload TEXT NOT NULL, vector TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS events(
          request_id TEXT PRIMARY KEY, ticket_id TEXT NOT NULL, payload TEXT NOT NULL);
        ''')
        self.encoder = TextEmbedding(MODEL, cache_dir=str(cache), threads=2)
        kb_path = kb_path or Path(__file__).resolve().parents[1] / 'data' / 'conocimiento.json'
        self.kb = json.loads(kb_path.read_text(encoding='utf-8'))
        self.vectors = np.stack(list(self.encoder.embed([x['texto'] for x in self.kb])))

    def vector(self, text):
        return next(self.encoder.embed([text]))

    @staticmethod
    def similarity(a, b):
        return float(np.dot(a, b) / max(float(np.linalg.norm(a)*np.linalg.norm(b)), 1e-9))

    def search(self, text, owner, current_ticket, service=None):
        q = self.vector(text)
        hits = sorted(
            [dict(item, score=self.similarity(q, vector)) for item, vector in zip(self.kb, self.vectors)
             if not service or item['servicio'] == service],
            key=lambda x: x['score'], reverse=True)[:2]
        cases = []
        for row in self.db.execute('SELECT * FROM tickets WHERE owner=? AND id<>?', (owner, current_ticket)):
            case = json.loads(row['payload'])
            if case['status'] == 'resuelto' and (not service or case['service'] == service):
                score = self.similarity(q, np.array(json.loads(row['vector'])))
                if score >= 0.45:
                    cases.append({'id':row['id'], 'score':score, 'service':case['service'],
                                  'summary':case['summary']})
        return {'knowledge':hits, 'cases':sorted(cases,key=lambda x:x['score'],reverse=True)[:2]}

    def save(self, ticket, request_id, event):
        """Una transacción por turno. Un request_id repetido no duplica escrituras."""
        with self.db:
            exists = self.db.execute('SELECT 1 FROM events WHERE request_id=?',(request_id,)).fetchone()
            if exists:
                return False
            vector = self.vector(ticket['summary']).tolist()
            self.db.execute('INSERT INTO tickets VALUES(?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET '
                            'payload=excluded.payload, vector=excluded.vector',
                            (ticket['id'],ticket['owner'],ticket['session'],json.dumps(ticket,ensure_ascii=False),
                             json.dumps(vector)))
            self.db.execute('INSERT INTO events VALUES(?,?,?)',
                            (request_id,ticket['id'],json.dumps(event,ensure_ascii=False)))
        return True

    def close(self):
        self.db.close()
