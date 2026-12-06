"""Agente deliberativo acotado: estado, herramientas y política explícita.

El razonamiento es una política de decisiones auditable, sin LLM generativo.
Una sesión corresponde a una incidencia. Los flags estructurados prevalecen.
"""
import hashlib
import sqlite3
import unicodedata
import uuid
from pathlib import Path
from typing import TypedDict
from langchain_core.tools import tool
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.sqlite import SqliteSaver
from .memory import SemanticMemory

SERVICES = {'correo','vpn','impresora','archivos','seguridad'}


def clean(text):
    return ''.join(c for c in unicodedata.normalize('NFD',text.lower()) if unicodedata.category(c)!='Mn')


class State(TypedDict, total=False):
    owner: str
    session: str
    message: str
    request_id: str
    service: str
    affected: int
    security: bool
    outage: bool
    resolved: bool
    unavailable: bool
    summary: str
    history: list
    turns: int
    ticket_id: str
    retrieval: dict
    action: str
    priority: str
    reason: str
    plan: list
    response: str
    status: str
    trace: list
    completed_request: str


class SupportAgent:
    def __init__(self, root='runtime', cache='runtime/model_cache', *, kb_path=None):
        root = Path(root)
        self.memory = SemanticMemory(root, Path(cache), kb_path)
        self.connection = sqlite3.connect(root/'checkpoints.db',check_same_thread=False)
        self.checkpointer = SqliteSaver(self.connection)

        @tool
        def consultar_contexto(query: str, owner: str, ticket_id: str, service: str) -> dict:
            """Recupera artículos y casos resueltos del mismo solicitante por similitud semántica."""
            return self.memory.search(query, owner, ticket_id, service or None)

        @tool
        def razonar_plan(service: str, affected: int, security: bool, outage: bool,
                         resolved: bool, available: bool, score: float) -> dict:
            """Prioriza y selecciona un plan con reglas de soporte declaradas."""
            priority = 'critica' if security or outage or affected >= 10 else 'alta' if affected >= 3 else 'normal'
            if security or outage or affected >= 10:
                action, reason = 'escalar', 'R1: seguridad, caída declarada o al menos 10 afectados'
            elif resolved:
                action, reason = 'cerrar', 'R2: el solicitante confirmó la recuperación'
            elif affected < 1:
                action, reason = 'preguntar', 'R3: falta número válido de afectados'
            elif not available:
                action, reason = 'escalar', 'R4: la herramienta de consulta está indisponible'
            elif not service or score < 0.45:
                action, reason = 'escalar', 'R5: falta evidencia suficiente en la base de conocimiento'
            else:
                action, reason = 'orientar', 'R6: existe procedimiento pertinente y el impacto es acotado'
            plans = {
                'escalar':['Registrar evidencia','Asignar prioridad','Derivar a especialista','Mantener ticket abierto'],
                'cerrar':['Registrar confirmación','Cerrar ticket','Conservar caso para futuras consultas'],
                'preguntar':['Registrar solicitud','Pedir número de afectados','Esperar respuesta'],
                'orientar':['Consultar procedimiento','Proponer pasos autorizados','Esperar confirmación del usuario']}
            return {'action':action,'priority':priority,'reason':reason,'plan':plans[action]}

        @tool
        def escribir_ticket(ticket: dict, request_id: str, event: dict) -> bool:
            """Crea o actualiza un ticket y deja un evento auditable en SQLite."""
            return self.memory.save(ticket, request_id, event)

        self.tools = {'consulta':consultar_contexto,'razonamiento':razonar_plan,'escritura':escribir_ticket}
        builder = StateGraph(State)
        for name, fn in [('observar',self.observe),('recuperar',self.retrieve),('planificar',self.plan),
                         ('preguntar',self.respond),('orientar',self.respond),('escalar',self.respond),
                         ('cerrar',self.respond),('registrar',self.persist)]:
            builder.add_node(name, fn)
        builder.add_edge(START,'observar')
        builder.add_edge('observar','recuperar')
        builder.add_edge('recuperar','planificar')
        builder.add_conditional_edges('planificar',lambda s:s['action'],
                                     {a:a for a in ['preguntar','orientar','escalar','cerrar']})
        for name in ['preguntar','orientar','escalar','cerrar']:
            builder.add_edge(name,'registrar')
        builder.add_edge('registrar',END)
        self.graph = builder.compile(checkpointer=self.checkpointer)

    def observe(self,s):
        history = (s.get('history',[]) + [{'role':'usuario','text':s['message']}])[-8:]
        # El resumen mantiene la descripción inicial y el último mensaje, sin crecimiento ilimitado.
        initial = s.get('summary','').split('\nActualización:')[0] or s['message']
        return {'history':history,'turns':s.get('turns',0)+1,
                'summary':initial[:400]+'\nActualización: '+s['message'][:400],
                'trace':['observar']}

    def retrieve(self,s):
        if s.get('unavailable'):
            result = {'knowledge':[],'cases':[],'error':'Indisponibilidad simulada'}
        else:
            try:
                result = self.tools['consulta'].invoke({'query':s['summary'],'owner':s['owner'],
                         'ticket_id':s['ticket_id'],'service':s.get('service','')})
            except (OSError, RuntimeError) as e:
                result = {'knowledge':[],'cases':[],'error':type(e).__name__}
        return {'retrieval':result,'trace':s['trace']+['consultar_contexto']}

    def plan(self,s):
        hits = s['retrieval']['knowledge']
        best = hits[0] if hits else None
        service = s.get('service','')
        if not service and best and best['score'] >= 0.45:
            service = best['servicio']
        security = s.get('security',False) or service=='seguridad'
        outcome = self.tools['razonamiento'].invoke({'service':service,'affected':s.get('affected',0),
            'security':security,'outage':s.get('outage',False),'resolved':s.get('resolved',False),
            'available':'error' not in s['retrieval'], 'score':best['score'] if best else 0.0})
        return dict(outcome, service=service, security=security,
                    trace=s['trace']+['razonar_plan'])

    def respond(self,s):
        action = s['action']
        hits = s['retrieval']['knowledge']
        if action == 'preguntar':
            response = '¿Cuántas personas están afectadas? Indica un número mayor que cero.'
            status = 'esperando_datos'
        elif action == 'escalar':
            team = 'seguridad' if s.get('security') else 'soporte especializado'
            response = f"Incidencia derivada a {team}. Prioridad {s['priority']}. Motivo: {s['reason']}."
            if s.get('security'):
                response += ' Deja de interactuar con enlaces o archivos sospechosos y usa el canal oficial de seguridad.'
            status = 'escalado'
        elif action == 'cerrar':
            response = 'Recuperación confirmada por el solicitante. Ticket cerrado.'
            status = 'resuelto'
        else:
            article = hits[0]
            response = f"Procedimiento {article['id']} · {article['titulo']}\n"+'\n'.join(
                f'{n}. {step}' for n,step in enumerate(article['pasos'],1))
            response += '\nConfirma si recuperaste el servicio. El ticket continúa abierto.'
            status = 'esperando_confirmacion'
        if s['retrieval']['cases']:
            response += '\nAntecedentes propios recuperados: '+', '.join(c['id'] for c in s['retrieval']['cases'])
        return {'response':response,'status':status,'history':(s['history']+
                [{'role':'agente','text':response}])[-8:], 'trace':s['trace']+[action]}

    def persist(self,s):
        ticket = {k:s[k] for k in ['owner','session','service','summary','status','priority']}
        ticket['id'] = s['ticket_id']
        event = {k:s[k] for k in ['request_id','action','reason','plan','trace','turns']}
        event['trace'] = event['trace']+['escribir_ticket']
        self.tools['escritura'].invoke({'ticket':ticket,'request_id':s['request_id'],'event':event})
        return {'trace':s['trace']+['escribir_ticket'],'completed_request':s['request_id']}

    def run(self,owner,session,message,*,service=None,affected=None,security=None,outage=None,
            resolved=False,unavailable=False,request_id=None):
        if not owner.strip() or not session.strip() or not message.strip():
            raise ValueError('Solicitante, sesión y mensaje son obligatorios')
        if service is not None and service not in SERVICES:
            raise ValueError('Servicio no válido')
        if affected is not None and (type(affected) is not int or affected < 1):
            raise ValueError('Afectados debe ser un entero mayor que cero')
        key = hashlib.sha256((owner+'\0'+session).encode()).hexdigest()
        config = {'configurable':{'thread_id':key}}
        old = self.graph.get_state(config).values or {}
        request_id = request_id or str(uuid.uuid4())
        if old.get('completed_request') == request_id and old.get('response'):
            return old
        state = {'owner':owner,'session':session,'message':message[:2000],
                 'request_id':request_id,'ticket_id':'T-'+key[:12],
                 'resolved':resolved,'unavailable':unavailable}
        for field,value in [('service',service),('affected',affected),('security',security),('outage',outage)]:
            if value is not None:
                state[field] = value
        return self.graph.invoke(state,config)

    def close(self):
        self.connection.close()
        self.memory.close()

    def __enter__(self):
        return self

    def __exit__(self,*args):
        self.close()
