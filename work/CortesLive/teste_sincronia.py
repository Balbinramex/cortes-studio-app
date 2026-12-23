import unittest
from sincronia import alinhar,realce
from estilos import Estilo


class Sincronia(unittest.TestCase):
    def test_pausas_e_pontuacao(self):
        w=[[0,.12,'Voce'],[.18,.34,'vai'],[1.21,1.5,'ver']]
        r=alinhar([[0,1.6,'Você vai ver!']],w)
        self.assertEqual(r['inicios'],[[0,.18,1.21]])
        self.assertEqual(r['estimadas'],0)
        ass=realce(w,1.6,Estilo(),w)
        self.assertIn('0:00:00.18',ass)
        self.assertIn('0:00:01.21',ass)

    def test_revisao_parcial(self):
        r=alinhar([[0,2,'Uma nova ideia']],[[0,.3,'Uma'],[1.6,2,'ideia']])
        self.assertEqual(r['estimadas'],1)
        self.assertEqual(r['inicios'][0][-1],1.6)
        self.assertTrue(0<r['inicios'][0][1]<1.6)

    def test_repeticao(self):
        r=alinhar([[0,1,'sim sim'],[1,2,'sim sim']],[[0,.1,'sim'],[.35,.6,'sim'],[1,1.1,'sim'],[1.8,2,'sim']])
        self.assertEqual(r['inicios'],[[0,.35],[1,1.8]])
