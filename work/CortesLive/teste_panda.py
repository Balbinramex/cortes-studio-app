import unittest
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory
import panda
from windows import argumentos
from estilos import Estilo
from corrigir import corrigir
from curadoria import salvar

class Reprises(unittest.TestCase):
    codigo='00000000-0000-0000-0000-000000000001'
    link='https://player-vz-00000000-abc.tv.pandavideo.com.br/embed/?v='+codigo
    def test_links(self):
        self.assertEqual(panda.identificar(self.link+'&t=120'),('vz-00000000-abc',self.codigo))
        self.assertIsNone(panda.identificar(self.link.replace('.br/','.br.invalid/')))
        self.assertIsNone(panda.identificar(self.link.replace('https://','https://a@')))
        with self.assertRaises(ValueError):panda.identificar(self.link+'&v=x')
    def test_melhor(self):
        self.assertEqual(panda.melhor('URI="360p/audio.m3u8"\n360p/video.m3u8\n720p/video.m3u8\n'),'360p')
    def test_faixas(self):
        s='#EXT-X-MAP:URI="video",BYTERANGE="5@0"\n'+''.join(f'#EXTINF:6,\n#EXT-X-BYTERANGE:100@{5+i*100}\nvideo\n' for i in range(20))+'#EXT-X-ENDLIST'
        self.assertEqual(panda.faixas(s,'video',60,120),(5,1005,2004,60,120,120))
        with self.assertRaises(ValueError):panda.faixas(s,'outro',60,120)
        with self.assertRaises(ValueError):panda.faixas(s.replace('@105','@101'),'video',60,120)
        with self.assertRaises(ValueError):panda.faixas(s,'video',130,135)
    def test_protegido(self):
        with patch('panda.obter',return_value=[b'#EXTM3U\n#EXT-X-KEY:METHOD=AES-128']):
            with self.assertRaisesRegex(ValueError,'protegida'):panda.lista(self.link,lambda:None)
    def test_seguro(self):
        with TemporaryDirectory() as t:
            p=Path(t)/'corte-001'
            p.with_suffix('.base.mp4').touch()
            salvar(p.with_suffix('.json'),[[0,2,'Original.']])
            for d in ({},{'0':'  '},{'2':'fora'},{'0':'{comando}'},{'0':'a\nb\nc'}):
                with self.assertRaises(ValueError):corrigir(Path(t),p,{},d)
    def test_windows(self):
        cmd=argumentos(self.link,Estilo(),[],False,100,False,2,False,Path('.'))
        self.assertIn('--panda-minutos',cmd)
        self.assertNotIn('--reprise',cmd)
