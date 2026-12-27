import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from mp4_entrega import nome_portatil, salvar_celular, video_aprovado


class TesteEntregaMp4(unittest.TestCase):
    def test_nome_com_marca_combinante(self):
        nome = 'C001 · Ideia com cafe\u0301  · abc123'
        self.assertEqual(nome_portatil(nome), 'C001-Ideia-com-cafe-abc123')
        self.assertEqual(nome_portatil('CON'), 'Corte-CON')
        self.assertEqual(nome_portatil('🎬'), 'Corte')
        self.assertLessEqual(len(nome_portatil('Á' * 250)), 100)

    def test_reconhece_entrega_nova_e_antiga(self):
        with tempfile.TemporaryDirectory() as tmp:
            pasta = Path(tmp) / 'C016 · Edição · abc123'
            pasta.mkdir()
            novo = pasta / 'C016-Edicao-abc123.mp4'
            antigo = pasta / (pasta.name + '.mp4')
            self.assertEqual(video_aprovado(pasta), novo)
            novo.write_bytes(b'novo')
            self.assertEqual(video_aprovado(pasta), novo)
            novo.unlink()
            antigo.write_bytes(b'antigo')
            self.assertEqual(video_aprovado(pasta), antigo)
            self.assertFalse(novo.exists())

    def test_copia_sem_perda_e_sem_duplicar(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = Path(tmp)
            base = r / 'corte-001'
            original = base.with_suffix('.mp4')
            original.write_bytes(b'video-original')
            item = dict(id='evento-corte-001', titulo='Você pode!')
            final = salvar_celular(r, base, item)
            self.assertRegex(final.name, r'^[A-Za-z0-9_-]+\.mp4$')
            self.assertEqual(hashlib.sha256(final.read_bytes()).digest(),
                             hashlib.sha256(original.read_bytes()).digest())
            with patch('mp4_entrega.shutil.copyfile', side_effect=AssertionError):
                self.assertEqual(salvar_celular(r, base, item), final)
            outra = salvar_celular(r, base, dict(item, id='outro-corte-001'))
            self.assertNotEqual(outra, final)
            self.assertEqual(original.read_bytes(), b'video-original')

    def test_copia_incompleta_preserva_exportacao_anterior(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = Path(tmp)
            base = r / 'corte-001'
            original = base.with_suffix('.mp4')
            original.write_bytes(b'anterior')
            item = dict(id='sessao', titulo='Corte')
            final = salvar_celular(r, base, item)
            original.write_bytes(b'novo video')
            def falha(origem, parte):
                parte.write_bytes(b'x')
            with patch('mp4_entrega.shutil.copyfile', side_effect=falha):
                with self.assertRaises(OSError):
                    salvar_celular(r, base, item)
            self.assertEqual(final.read_bytes(), b'anterior')
