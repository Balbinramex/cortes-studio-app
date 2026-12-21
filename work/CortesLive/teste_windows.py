"""Valida o caminho Windows com mídia de teste criada na hora."""
import os
from pathlib import Path
import subprocess as sp
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np
from editorial import indexar
from estilos import Estilo
from live import transcrever_cpu
from motion import FF, captions, render
from reprise import juntar_windows
from windows import iniciar, argumentos, aprovar, cortes


class Windows(unittest.TestCase):
    def setUp(self):
        pasta = TemporaryDirectory(prefix='Edição de vídeo ')
        self.addCleanup(pasta.cleanup)
        self.raiz = Path(pasta.name)
        self.fala = [[.1, 1.1, 'Ação!']]

    def test_destaques(self):
        for cor in ('12Ab34', '#12ab34'):
            ass = captions(self.fala, 2, Estilo(cor=cor))
            self.assertEqual(ass.count('&H34AB12&'), 2)
            for nome in ('limpo', 'impacto'):
                self.assertEqual(captions(self.fala, 2, Estilo(nome, cor=cor)),
                                 captions(self.fala, 2, Estilo(nome)))
        for cor in ('#123', 'GG0000', '123456;'):
            with self.assertRaises(ValueError):
                Estilo(cor=cor)

    def test_entradas(self):
        def cmd(fonte, agora=False):
            return argumentos(fonte, Estilo(cor='#E01020'), [], True, 100, agora, 2, False, self.raiz)
        video = self.raiz / 'Café & música.mp4'
        video.touch()
        self.assertEqual(cmd(str(video))[5], str(video.resolve()))
        url = 'https://www.youtube.com/watch?v=abcdefghijk'
        self.assertIn('--reprise', cmd(url))
        self.assertNotIn('--reprise', cmd(url, True))
        self.assertNotIn('--reprise', cmd('https://example.org/video.m3u8?token=teste'))
        self.assertIn('#E01020', cmd(url))
        with self.assertRaises(ValueError):
            cmd('https://user:pass@example.org/video.m3u8')

    @patch('live.carregar_whisper_cpu')
    def test_palavras(self, modelo):
        palavra = SimpleNamespace(start=.2, end=.9, word=' Olá')
        modelo.return_value.transcribe.return_value = ([SimpleNamespace(words=[palavra])], None)
        self.assertEqual(transcrever_cpu('voz.wav', 10), [[10.2, 10.9, 'Olá']])

    def test_mp4(self):
        video = [FF, '-v', 'error', '-f', 'lavfi', '-i', 'color=black:s=320x180:r=30',
                 '-t', '4', '-c:v', 'libx264', '-f', 'mpegts', 'pipe:1']
        audio = [FF, '-v', 'error', '-f', 'lavfi', '-i', 'sine=frequency=440',
                 '-t', '4', '-c:a', 'aac', '-f', 'adts', 'pipe:1']
        origem = juntar_windows([video, audio], self.raiz, 4, print, lambda: None)
        destino = self.raiz / 'Meus Cortes' / 'sessao' / 'corte-001'
        destino.parent.mkdir(parents=True)
        render(self.raiz, str(origem), 0, 2, self.fala, destino, follow=False, estilo=Estilo(cor='#FF2400'))
        indexar(destino, 'Teste')
        base, meta = next(cortes(self.raiz))
        self.assertIn('Ação!', meta['cues'][0]['text'])
        final = aprovar(self.raiz, base, 'Minha versão')
        self.assertEqual((final/'Texto.txt').read_text(encoding='utf-8'), 'Minha versão')
        frame = sp.check_output([FF, '-v', 'error', '-ss', '0.6', '-i', str(final/'corte-001.mp4'),
                                 '-frames:v', '1', '-pix_fmt', 'rgb24', '-f', 'rawvideo', '-'])
        rgb = np.frombuffer(frame, dtype=np.uint8).reshape(1920, 1080, 3)
        vermelho = (rgb[:,:,0] > 180) & (rgb[:,:,1] < 90) & (rgb[:,:,2] < 70)
        self.assertGreater(vermelho[1180:1290].sum(), 200)
        self.assertGreater(vermelho[1310:1318].sum(), 200)

    @unittest.skipUnless(os.name == 'nt', 'Interface nativa do Windows')
    def test_janela(self):
        iniciar(self.raiz, teste=True)
