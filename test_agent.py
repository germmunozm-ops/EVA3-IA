import os
import tempfile
import unittest
from pathlib import Path
from soporte.agent import SupportAgent


class AgentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.root=Path(cls.tmp.name)
        cls.agent=SupportAgent(cls.root,os.environ.get('SUPPORT_MODEL_CACHE','runtime/model_cache'))

    @classmethod
    def tearDownClass(cls):
        cls.agent.close()
        cls.tmp.cleanup()

    def test_01_missing_data_and_continuity(self):
        r=self.agent.run('ana','continuidad','Mi correo no abre',service='correo')
        self.assertEqual(r['action'],'preguntar')
        tid=r['ticket_id']
        r=self.agent.run('ana','continuidad','Solo me afecta a mí',affected=1)
        self.assertEqual(r['action'],'orientar')
        self.assertEqual(r['service'],'correo')
        self.assertEqual(r['ticket_id'],tid)
        self.assertEqual(r['turns'],2)

    def test_02_adaptive_priority(self):
        r=self.agent.run('ana','impacto','La VPN no conecta',service='vpn',affected=1)
        self.assertEqual(r['priority'],'normal')
        r=self.agent.run('ana','impacto','Ahora afecta al área completa',affected=20)
        self.assertEqual((r['action'],r['priority']),('escalar','critica'))

    def test_03_security(self):
        r=self.agent.run('ana','seguridad','Posible robo de cuenta',security=True,affected=1)
        self.assertEqual((r['action'],r['priority']),('escalar','critica'))

    def test_04_unavailable(self):
        r=self.agent.run('ana','caida','No conecta VPN',service='vpn',affected=1,unavailable=True)
        self.assertEqual(r['action'],'escalar')
        self.assertIn('R4',r['reason'])

    def test_05_unknown_request(self):
        r=self.agent.run('ana','desconocido','Reserva un hotel en la playa',affected=1)
        self.assertEqual(r['action'],'escalar')
        self.assertIn('R5',r['reason'])

    def test_06_semantic_paraphrase(self):
        hits=self.agent.memory.search('Mi buzón electrónico me impide iniciar sesión','ana','otro')['knowledge']
        self.assertEqual(hits[0]['id'],'KB-01')
        self.assertGreaterEqual(hits[0]['score'],0.45)

    def test_07_long_term_and_privacy(self):
        self.agent.run('ana','previo','No puedo acceder a mi correo',service='correo',affected=1)
        solved=self.agent.run('ana','previo','Ya recuperé el acceso al correo',resolved=True)
        self.assertEqual(solved['status'],'resuelto')
        r=self.agent.run('ana','nuevo','No puedo entrar a mi correo',service='correo',affected=1)
        self.assertIn(solved['ticket_id'],[c['id'] for c in r['retrieval']['cases']])
        r=self.agent.run('otro','nuevo','No puedo entrar a mi correo',service='correo',affected=1)
        self.assertEqual(r['retrieval']['cases'],[])

    def test_08_restart(self):
        path=self.root/'restart'
        with SupportAgent(path,os.environ.get('SUPPORT_MODEL_CACHE','runtime/model_cache')) as a:
            first=a.run('ana','persistente','Mi impresora no imprime',service='impresora',affected=1)
        with SupportAgent(path,os.environ.get('SUPPORT_MODEL_CACHE','runtime/model_cache')) as a:
            r=a.run('ana','persistente','Sigue igual')
            self.assertEqual(r['ticket_id'],first['ticket_id'])
            self.assertEqual(r['turns'],2)
            self.assertEqual(r['service'],'impresora')

    def test_09_repeated_request(self):
        self.agent.run('ana','retry','No imprime',service='impresora',affected=1,request_id='peticion-unica')
        self.agent.run('ana','retry','No imprime',service='impresora',affected=1,request_id='peticion-unica')
        n=self.agent.memory.db.execute("SELECT count(*) FROM events WHERE request_id=?",('peticion-unica',)).fetchone()[0]
        self.assertEqual(n,1)

    def test_10_bounded_history(self):
        for i in range(6):
            r=self.agent.run('ana','larga',f'Sigue sin imprimir intento {i}',service='impresora',affected=1)
        self.assertLessEqual(len(r['history']),8)
        self.assertEqual(r['turns'],6)

    def test_11_validate_input(self):
        with self.assertRaises(ValueError): self.agent.run('ana','x','problema',affected=-1)
        with self.assertRaises(ValueError): self.agent.run('','x','problema')

if __name__=='__main__': unittest.main(verbosity=2)
