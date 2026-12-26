import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from cinema import gerar_pacote_cinema,sugerir_broll,ESTILOS_CINEMA
from curadoria import salvar
from montagem import visiveis,falado
from motion import captions
from estilos import Estilo
from sincronia import realce

class Colagem(unittest.TestCase):
    def test_quebra(self):
        w=[[0,1,'Duas\nlinhas'],[1,2,'Final']]
        self.assertEqual(visiveis(w,{'ocultas':[0,1]}),[])
        self.assertEqual(len(w),2)
        for render in (captions,falado,lambda w,d,e:realce(w,d,e,w)):
            self.assertIn(r'\N',render(w,2,Estilo()))
            self.assertNotIn('Dialogue:',render([],2,Estilo()))
    def test_pacote(self):
        with TemporaryDirectory() as pasta:
            r=Path(pasta)
            base=r/'corte-001'
            base.with_suffix('.base.mp4').write_bytes(b'video')
            salvar(base.with_suffix('.meta.json'),dict(duration=3,title='Teste',cues=[dict(start=0,end=2,text='Oceano </script>')]))
            self.assertEqual(sugerir_broll(base)[0]['termo'],'Oceano')
            for estilo in ESTILOS_CINEMA:
                p=Path(gerar_pacote_cinema(r,base,estilo))
                self.assertNotIn('Oceano </script>',p.read_text(encoding='utf8'))
                self.assertEqual((p.parent/'video.mp4').read_bytes(),b'video')
