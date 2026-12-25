import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import arquivo
import live
import palavras
from estilos import Estilo
from windows import argumentos


def fala(n, trocas):
    return [[i, i+.5, trocas.get(i, 'uma')] for i in range(n)]


class Busca(unittest.TestCase):
    def test_literal(self):
        w = fala(7, {0:'reação', 1:'AÇãO!', 2:'código', 3:'da', 4:'fonte', 5:'Código-fonte'})
        alvos = palavras.preparar('acao, código fonte; Ação')
        self.assertEqual(list(palavras.ocorrencias(w, alvos)), [(1,1,'Ação'), (5,5,'código fonte')])
        self.assertFalse(palavras.preparar(' '))
        with self.assertRaises(ValueError):
            palavras.preparar(', ; ...')

    def test_contexto(self):
        w = fala(110, {20:'plano', 25:'Ação', 80:'plano'})
        p = palavras.preparar('plano,acao')
        itens = palavras.selecionar(w, p)
        self.assertEqual([x[:2] for x in itens], [(8,45), (68,100)])
        self.assertIn('plano, acao', itens[0][2])
        self.assertEqual(palavras.selecionar(w, palavras.preparar('planos')), [])

    def test_sem_duplicar_repeticoes(self):
        w = fala(115, {i:'método' for i in range(0,115,4)})
        picks = palavras.selecionar(w, palavras.preparar('metodo'))
        self.assertTrue(all(w[j][1]-w[i][0] <= 60 for i,j,_ in picks))
        for n in range(0,115,4):
            self.assertEqual(sum(i<=n<=j for i,j,_ in picks), 1)

    def test_fim_e_pausa(self):
        p = palavras.preparar('virada de chave')
        w = [[0,1,'virada'], [8,9,'de'], [9,10,'chave']]
        self.assertFalse(palavras.selecionar(w,p))
        w[0] = [7,8,'virada']
        self.assertFalse(palavras.selecionar(w,p,ate=29))
        self.assertEqual(palavras.selecionar(w,p)[0][:2], (0,2))

    def test_windows(self):
        args = argumentos('https://www.youtube.com/watch?v=abcdefghijk',Estilo(),[],False,100,
                          False,2,False,Path('.'),'palco, ponto de virada')
        self.assertIn('--palavras=palco, ponto de virada',args)
        self.assertIn('--reprise',args)

    @patch('arquivo.sp.check_output')
    @patch('arquivo.render')
    @patch('montagem.publicar_local')
    def test_gravacao_janelas(self, publicar, render, probe):
        probe.return_value = json.dumps(dict(format=dict(duration=120),
            streams=[dict(codec_type='audio'),dict(codec_type='video')]))
        w = fala(120, {72:'ponto', 73:'de', 74:'virada'})
        def ouvir(tmp,parts,a,*args,**kw):
            return [x for x in w if a<=x[0]<a+kw['limit']]
        with tempfile.TemporaryDirectory() as pasta:
            src = Path(pasta)/'video.mp4'
            src.touch()
            args = SimpleNamespace(modelo=src,grupo=False,somente_triagem=False,centro=.5,
                encurtar=False,visual=Estilo(),zoom=100,demonstracao=False,reprise=False,
                gatilhos=palavras.preparar('ponto de virada'))
            escolher = Mock()
            arquivo.processar([src],None,args,Path(pasta),Mock(),Mock(),ouvir,escolher,live.merge)
            escolher.assert_not_called()
            publicar.assert_called_once()
            self.assertIn('ponto de virada', publicar.call_args.args[3])
            self.assertAlmostEqual(render.call_args.args[2], 59.82)

    @patch('live.signal.signal')
    @patch('live.usar_cpu',return_value=True)
    @patch('live.render')
    @patch('montagem.publicar_local',return_value={'scores':[10]})
    def test_live_e_ultimo_bloco(self, publicar, render, *_):
        w = fala(60, {9:'plano',10:'de',11:'ação',55:'fim'})
        def ouvir(folder,parts,a,*args):
            return [x for x in w if a<=x[0]<parts[-1][2]]
        def captura(*args,cwd,**kw):
            for n in range(5):
                (Path(cwd)/f'bloco{n}.ts').touch()
            return Mock(stdout=[f'bloco{n}.ts,{12*n},{12*n+12}\n' for n in range(5)],
                        wait=Mock(return_value=0),poll=Mock(return_value=0))
        def acompanhar(url, rodar, log, esperar):
            rodar(Mock(entrada=Mock(return_value=[])),0)
            # O provedor repetiu os últimos segmentos após reconectar.
            rodar(Mock(entrada=Mock(return_value=[])),1)
        with tempfile.TemporaryDirectory() as tmp, patch('live.acompanhar',acompanhar), \
                patch('live.sp.Popen',captura), patch('live.listen',ouvir), \
                patch('sys.argv',['live.py','https://example.org/live.m3u8','--saida',tmp,
                                  '--palavras','plano de acao,fim']):
            live.main()
            self.assertEqual(publicar.call_count,2)
            self.assertIn('plano de acao',publicar.call_args_list[0].args[3])
            self.assertIn('fim',publicar.call_args_list[1].args[3])

    def test_monitor(self):
        from painel import Mesa
        with tempfile.TemporaryDirectory() as tmp, patch('painel.threading.Thread') as thread:
            mesa = Mesa(Path(tmp))
            dados = dict(acao='iniciar',canais='https://www.youtube.com/@exemplo',palavras='plano de ação')
            mesa.agir(dados)
            self.assertEqual(thread.call_args.kwargs['args'][1],'plano de ação')

    @patch('live.signal.signal')
    @patch('live.usar_cpu',return_value=True)
    @patch('arquivo.processar')
    def test_contagem_da_live_nao_substitui_resultado_do_arquivo(self, processar, *_):
        def concluir(paths,ref,args,out,log,*resto):
            out.mkdir(parents=True)
            log('1 corte concluído')
        processar.side_effect = concluir
        with tempfile.TemporaryDirectory() as tmp, patch('builtins.print') as saida, \
                patch('sys.argv',['live.py',__file__,'--saida',tmp,'--palavras','palco']):
            live.main()
            processar.assert_called_once()
            self.assertIn('1 corte concluído',str(saida.call_args))
