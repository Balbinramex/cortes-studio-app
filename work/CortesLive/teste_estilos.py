import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from camadas import escrever
from estilos import Estilo, copiar_fonte, fonte_da_sessao
from motion import captions
from referencia import Referencias, criterio, trajeto, zonas


class Estilos(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.fala = [[.1, .8, 'Ação!']]

    def test_presets(self):
        studio = captions(self.fala, 1)
        limpo = captions(self.fala, 1, Estilo('limpo', 100, 900))
        impacto = captions(self.fala, 1, Estilo('impacto', 110))
        self.assertIn(r'\move', studio)
        self.assertIn('Dialogue: 0', studio)
        self.assertNotIn('Dialogue: 0', limpo)
        self.assertIn(r'\pos(540,900)\fs78', limpo)
        self.assertIn('AÇÃO!', impacto)
        self.assertIn(r'\fs114', impacto)
        self.assertIn('47D9FF', impacto)
        self.assertEqual(self.fala[0][2], 'Ação!')

    def test_estilo_da_revisao(self):
        from corrigir import preparar,preferencias
        from montagem import falado
        from curadoria import salvar
        base=self.root/'corte-001'
        base.with_suffix('.base.mp4').touch()
        salvar(base.with_suffix('.json'),self.fala)
        for estilo in ('studio','impacto','limpo'):
            w,p,e=preparar(self.root,base,{},dict(estilo=estilo,altura=1345,tamanho=90,cor='#123456'))
            for render in (captions,falado):
                resultado=render(w,1,e)
                self.assertIn('563412',resultado)
                self.assertIn('1345',resultado)
            self.assertEqual(w,self.fala)
        self.assertEqual(preferencias(self.root,base)['tamanho'],100)
        for v in [dict(altura=9000),dict(logo='arquivo'),dict(fonte='../a.ttf'),dict(palavra='false'),dict(cor='abc'),dict(tamanho=98.5)]:
            with self.assertRaises(ValueError):preparar(self.root,base,{},v)

    def test_limites(self):
        for args in [('ausente',), ('studio', 131), ('limpo', 90, 599)]:
            with self.assertRaises(ValueError):
                Estilo(*args)
        for ext in ('otf', 'ttf', 'woff'):
            arq = self.root / ('invalida.' + ext)
            arq.write_bytes(b'invalida')
            with self.assertRaises(ValueError):
                Estilo(fonte=arq)

    @patch('PIL.ImageFont.truetype')
    def test_fontes_e_camadas(self, loader):
        face = loader.return_value
        face.getname.return_value = ('Exemplo', 'Bold Italic')
        face.getlength.return_value = 1500
        for ext in ('TTF', 'otf'):
            destino = self.root / ext
            destino.mkdir()
            arq = self.root / ('marca ' + ext + '.' + ext)
            arq.write_bytes(b'fonte simulada')
            estilo = Estilo(fonte=arq)
            ass = captions(self.fala, 1, estilo)
            self.assertIn('Voz,Exemplo,', ass)
            self.assertIn(r'\fs60', ass)
            self.assertNotIn(str(arq), ass)
            self.assertEqual(copiar_fonte(arq, destino), ':fontsdir=.fontes')
            self.assertEqual(fonte_da_sessao(destino).read_bytes(), arq.read_bytes())
            titulo = destino / 'titulo.ass'
            escrever(titulo, 'Uma ideia', 0, 1, 200, estilo)
            self.assertIn('Voz,Exemplo,', titulo.read_text())
        face.getname.return_value = ('Exemplo,\nStyle', 'Regular')
        with self.assertRaises(ValueError):
            Estilo(fonte=arq)


class Grupo(unittest.TestCase):
    def amostra(self, grupo, esquerda, direita):
        ref = Referencias.__new__(Referencias)
        ref.grupo = grupo
        ref.bank = np.array([[1.]])
        ref.faces = lambda im: [(14, 15, 12, 20), (60, 25, 30, 40)]
        with patch('referencia.features', side_effect=[(np.array([s]), None) for s in (esquerda, direita)]):
            s, x, conflito, _, y = ref.sample(np.zeros((100, 100, 3)))
        return (s, x, conflito, True, y)

    def test_foco_nos_dois_lados(self):
        for esq, dire, alvo in [(.8, .5, .2), (.4, .9, .75)]:
            rows = [self.amostra(True, esq, dire)] * 15
            self.assertEqual(list(zonas(rows)), [(0, 15)])
            self.assertTrue(criterio(rows)['passou'])
            self.assertEqual(criterio(rows)['centro'], alvo)
        self.assertFalse(criterio([self.amostra(False, .8, .5)] * 15)['passou'])

    def test_empate_e_baixa_semelhanca(self):
        for scores in [(.86, .84), (.49, .22)]:
            rows = [self.amostra(True, *scores)] * 12
            self.assertFalse(criterio(rows)['passou'])
            self.assertFalse(trajeto(rows, 0, 12))

    def test_foco_e_zoom(self):
        x = (.8, .21, False, True, .65)
        y = (.9, .79, False, True, .25)
        vazio = (0, .5, True, False, .5)
        self.assertTrue(np.allclose(trajeto([x, y, x, vazio], 4.2, 3.6), .21))
        self.assertTrue(np.allclose(trajeto([x, vazio, x], 0, 3, eixo=4), .65))
        pos = trajeto([x, x, y, y], 0, 4)
        self.assertEqual(len(pos), 20)
        self.assertEqual((pos[0], pos[-1]), (.21, .79))


if __name__ == '__main__':
    unittest.main()
