import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from editorial import sugerir, nota, indexar
from painel import Mesa
from redacao import sugestoes, eco, local


class Legendas(unittest.TestCase):
    fala = 'Como você reage quando o cliente pede desconto? Eu pergunto qual parte do serviço ele quer retirar da proposta.'

    def test_gancho_entrega_convite(self):
        w = [[i,i+.5,s] for i,s in enumerate(self.fala.split())]
        scores = nota(w,24)
        anterior = scores.copy()
        titulo,post = sugerir(w,scores)
        self.assertEqual(scores,anterior)
        self.assertFalse(eco(post,self.fala))
        self.assertIn('fim de semana',post)
        self.assertNotIn(titulo,post)
        self.assertEqual(len(post.split('\n\n')),3)
        self.assertNotIn('/100',post)
        self.assertNotIn('#',post)

    def test_contexto_e_formatos(self):
        for fala,pista in [
            ('Boa noite! Como você monta uma rotina? Comece com dez minutos. A próxima dica é','horário'),
            ('Eu vendia mais. Mas eu não lucrava mais.','frete'),
            ('No fim da reunião eu perguntei o que você faria diferente. A resposta veio no dia seguinte.','silêncio')
        ]:
            with self.subTest(pista=pista):
                r=sugestoes(fala)
                self.assertIn(pista,r['reels'])
                self.assertNotIn('equipe',r['reels'])
                self.assertFalse(eco(r['reels']+'\n'+r['shorts'],fala))
                self.assertLess(len(r['shorts']),len(r['reels']))

    def test_tom(self):
        outros = {sugestoes(self.fala,tom=t)['reels'] for t in ('Direto','Conversacional','Didático')}
        self.assertEqual(len(outros),3)

    @patch('redacao.local',return_value=None)
    def test_sem_contexto(self,_):
        for fala in [' ','Duas horas.', 'Eu vi aquele negócio na outra rua na terça passada.']:
            with self.assertRaises(ValueError):sugestoes(fala)
            self.assertEqual(sugestoes(fala,automatico=True)['reels'],'')
        self.assertEqual(sugerir([])[1],'')

    def test_eco(self):
        self.assertTrue(eco('ENTÃO, você viu?', 'Então você viu.'))
        self.assertTrue(eco('Ontem o cliente pediu que a entrega fosse adiada.', 'O cliente pediu que a entrega fosse adiada.'))
        self.assertFalse(eco('Com quem você conversa sobre preço?',self.fala))

    @patch('pathlib.Path.is_file',return_value=True)
    @patch('redacao.subprocess.run')
    def test_assistente_local(self,rodar,_):
        import subprocess
        fala='A chuva veio mais cedo e a ponte alagou.'
        campos=['Quem conhece seu caminho de volta?', 'Imagine que você precise mudar a rota sem sinal de celular.', 'Quem pode buscar você?', 'Uma volta mais segura', 'Combine um ponto de encontro com alguém.']
        rodar.return_value.stdout=json.dumps(campos)
        self.assertEqual(local(fala,'',''),campos)
        for invalido in [fala,'A chuva durou 48 horas.', 'https://site.org', 'Gancho da legenda']:
            rodar.return_value.stdout=json.dumps([invalido]+campos[1:])
            self.assertIsNone(local(fala,'',''))
        rodar.side_effect=subprocess.TimeoutExpired('x',22)
        self.assertIsNone(local(fala,'',''))

    def test_previa_preserva_aprovados(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz=Path(tmp)
            pasta=raiz/'Meus Cortes'/'sessao'
            pasta.mkdir(parents=True)
            (pasta/'corte-001.mp4').touch()
            meta=dict(title='Venda',copy='Original',source='Teste',duration=25,scores=[30,25,20,20],cues=[dict(text=self.fala)])
            (pasta/'corte-001.meta.json').write_text(json.dumps(meta))
            revisao=pasta/'corte-001.review.json'
            revisao.write_text(json.dumps(dict(copy='Minha edição',stage=1)))
            aprovado=raiz/'Aprovados'/'sessao-corte-001'/'Texto.txt'
            aprovado.parent.mkdir(parents=True)
            aprovado.write_text('Texto aprovado')
            antes={x:x.read_bytes() for x in raiz.rglob('*') if x.is_file()}
            m=Mesa(raiz)
            r=m.agir(dict(acao='legenda',id='sessao-corte-001'))
            self.assertIn('desconto',r['reels'])
            self.assertEqual(antes,{x:x.read_bytes() for x in raiz.rglob('*') if x.is_file()})
            self.assertEqual(m.lista()[0]['post'],'Minha edição')

    @patch('editorial.sp.run')
    @patch('editorial.sp.check_output',return_value='25')
    def test_texto_manual_preservado(self,*_):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp)/'corte-001'
            base.with_suffix('.json').write_text(json.dumps([[0,1,'Um exemplo real.']]))
            m=indexar(base,'Vídeo',custom=('Título','Revisado à mão'))
            self.assertEqual(m['copy'],'Revisado à mão')
