import json
import uuid
from pathlib import Path


def run_demo(agent):
    tag=uuid.uuid4().hex[:8]
    cases=[
      ('Datos incompletos', 'a', 'No puedo entrar a mi correo', {'service':'correo'}),
      ('Continuidad del caso', 'a', 'Solo yo estoy afectada', {'affected':1}),
      ('Confirmación de recuperación', 'a', 'Recuperé mi correo', {'resolved':True}),
      ('Recuperación de memoria entre sesiones', 'b', 'No puedo acceder a mi buzón', {'service':'correo','affected':1}),
      ('Cambio de impacto', 'b', 'Ahora afecta a veinte personas', {'affected':20}),
      ('Incidente de seguridad', 'c', 'Llegó un enlace sospechoso de phishing', {'security':True,'affected':1}),
      ('Consulta indisponible', 'd', 'No puedo conectarme a la VPN', {'service':'vpn','affected':1,'unavailable':True}),
      ('Sin evidencia suficiente', 'e', 'Necesito reservar alojamiento para un viaje', {'affected':1})
    ]
    evidence=[]
    for title,session,message,options in cases:
        r=agent.run('ana_demo',tag+'-'+session,message,**options)
        row={'scenario':title,'message':message,**{k:r[k] for k in
             ['ticket_id','action','priority','reason','status','plan','trace','response','retrieval']}}
        evidence.append(row)
        print('\n'+title.upper())
        print(r['response'])
        print('Acción:',r['action'],'Prioridad:',r['priority'],'Ruta:', ' > '.join(r['trace']))
    out=Path('evidencias'); out.mkdir(exist_ok=True)
    target=out/('demo-'+tag+'.json')
    target.write_text(json.dumps(evidence,ensure_ascii=False,indent=2),encoding='utf-8')
    print('\nEvidencia escrita en',target)
