import io
import json
import os
from pathlib import Path
import subprocess as sp
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile
import atualizar as app

SHA = 'a'*40


class Atualizacao(unittest.TestCase):
    def setUp(self):
        pasta = TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.raiz = Path(pasta.name)

    def test_comparacao(self):
        info = {'sha': SHA, 'commit': {'message':'Ajusta a consulta'}}
        with patch('atualizar.obter', return_value=json.dumps(info).encode()), \
                patch('atualizar.arquivos_remotos', return_value=app.manifesto(app.PROJETO)) as remoto:
            self.assertIsNone(app.verificar())
            remoto.return_value['README.md'] = 'b'*40
            self.assertEqual(app.verificar(), {'sha':SHA,'resumo':'Ajusta a consulta'})

    def test_zip(self):
        for nome, dados, ok in [('Cortes-Studio.cmd', b'linha\r\n', True),
                                ('Cortes-Studio.cmd', b'trocado', False), ('../fora',b'linha',False)]:
            arq = io.BytesIO()
            with ZipFile(arq, 'w') as z:
                z.writestr('cortes-studio-app-'+SHA+'/'+nome, dados)
            with TemporaryDirectory(dir=self.raiz) as d, patch('atualizar.obter', return_value=arq.getvalue()), \
                    patch('atualizar.arquivos_remotos',return_value={'Cortes-Studio.cmd':app.blob(b'linha\n')}):
                if ok:
                    app.extrair(SHA,Path(d))
                    self.assertEqual((Path(d)/nome).read_bytes(),dados)
                else:
                    with self.assertRaises(ValueError):
                        app.extrair(SHA,Path(d))
        self.assertFalse((self.raiz/'fora').exists())

    def test_caminho(self):
        for nome in ['../teste','D:/pasta','work/../teste','.git/config','work\\arquivo']:
            item={'mode':'100644','type':'blob','path':nome,'sha':SHA}
            with patch('atualizar.obter',return_value=json.dumps({'tree':[item]}).encode()):
                with self.assertRaisesRegex(ValueError,'Caminho'):
                    app.arquivos_remotos(SHA)
        with self.assertRaises(ValueError):
            app.arquivos_remotos('../outra-versao')

    @patch('atualizar.extrair')
    @patch('atualizar.sp.run')
    def test_ativacao_atomica(self, run, extrair):
        ativa=self.raiz/'.versoes'/'ativa'
        ativa.parent.mkdir()
        ativa.write_text('b'*40)
        run.side_effect=sp.CalledProcessError(1,'teste')
        with self.assertRaises(sp.CalledProcessError):
            app.instalar_windows(SHA,self.raiz)
        self.assertEqual(ativa.read_text(), 'b'*40)
        run.side_effect=None
        app.instalar_windows(SHA,self.raiz)
        self.assertEqual(ativa.read_text(),SHA)
        self.assertIn('--teste',run.call_args.args[0])

    @unittest.skipUnless(os.name=='nt' and os.getenv('GITHUB_EVENT_NAME')=='push'
                         and os.getenv('GITHUB_REF')=='refs/heads/main', 'Somente na main publicada')
    def test_pacote_publicado(self):
        sha = os.environ['GITHUB_SHA']
        with patch('atualizar.manifesto',return_value={}):
            oferta = app.verificar()
            self.assertTrue(oferta['resumo'])
            app.validar_id(oferta['sha'])
        app.instalar_windows(sha,self.raiz)
        pasta=self.raiz/'.versoes'/sha
        self.assertEqual(app.manifesto(app.PROJETO),app.manifesto(pasta))
        self.assertEqual((pasta.parent/'ativa').read_text(),sha)
