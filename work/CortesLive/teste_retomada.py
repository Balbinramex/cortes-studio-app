from unittest import TestCase
from unittest.mock import Mock,patch
from pagina import acompanhar,Fonte
from locutor import fala_compativel,intervalos_voz
from palavras import preparar
from live import repeticao_retomada

class Retomada(TestCase):
    def test_hls(self):
        url='https://example.org/test.m3u8'
        espera=[]
        with patch('pagina.resolver',return_value=Fonte(url)):
            rodar=Mock(side_effect=[False,True])
            acompanhar(url,rodar,Mock(),espera.append)
            self.assertEqual(espera,[2])
            self.assertEqual(rodar.call_count,2)
    def test_lacuna(self):
        self.assertEqual(list(intervalos_voz([(0,6,.6),(9,15,.5)])),[])
    def test_misto(self):
        voz=[(0,3,.01),(3,6,.45),(6,9,.42),(9,12,.35),(12,15,-.1)]
        w=[(1,2,'fora'),(4,5,'aqui'),(9,11,'fim'),(13,14,'fora')]
        self.assertEqual(fala_compativel(w,voz,0,preparar('aqui'))[0],w[1:3])
        self.assertFalse(fala_compativel(w,voz,0,preparar('fora'))[0])
        self.assertFalse(fala_compativel(w,voz,0,{})[0])
    def test_retomada(self):
        palavras='uma mensagem completa que continua depois da mudança de câmera'.split()
        self.assertTrue(repeticao_retomada(palavras,[palavras],0))
        self.assertFalse(repeticao_retomada(palavras,[palavras],120))
        self.assertFalse(repeticao_retomada(['nova']*10,[palavras],0))
