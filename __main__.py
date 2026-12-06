import argparse
import json
from .agent import SupportAgent


def main():
    p=argparse.ArgumentParser(description="Agente de soporte interno simulado")
    p.add_argument('command',choices=['ask','chat','demo'])
    p.add_argument('--root',default='runtime')
    p.add_argument('--cache',default='runtime/model_cache')
    p.add_argument('--owner',default='ana_demo')
    p.add_argument('--session',default='caso-1')
    p.add_argument('--message',default='')
    p.add_argument('--service',choices=['correo','vpn','impresora','archivos','seguridad'])
    p.add_argument('--affected',type=int)
    p.add_argument('--security',action='store_true',default=None)
    p.add_argument('--outage',action='store_true',default=None)
    p.add_argument('--resolved',action='store_true')
    p.add_argument('--unavailable',action='store_true')
    p.add_argument('--request-id')
    a=p.parse_args()
    with SupportAgent(a.root,a.cache) as agent:
        if a.command=='demo':
            from .demo import run_demo
            run_demo(agent)
            return
        if a.command=='chat':
            print('Una sesión representa una incidencia. /salir termina. /afectados N actualiza impacto. /resuelto confirma recuperación.')
            affected=a.affected
            while True:
                text=input('Tú: ').strip()
                if text=='/salir': break
                resolved=text=='/resuelto'
                if text.startswith('/afectados '):
                    try: affected=int(text.split()[1])
                    except (ValueError,IndexError):
                        print('Usa /afectados 3'); continue
                try:
                    result=agent.run(a.owner,a.session,text,service=a.service,affected=affected,
                                     security=a.security,outage=a.outage,resolved=resolved)
                    print(result['response'])
                    print('Ticket:',result['ticket_id'],'Prioridad:',result['priority'],'Plan:',result['plan'])
                except ValueError as e: print(e)
            return
        result=agent.run(a.owner,a.session,a.message,service=a.service,affected=a.affected,
                         security=a.security,outage=a.outage,resolved=a.resolved,
                         unavailable=a.unavailable,request_id=a.request_id)
        print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=='__main__': main()
