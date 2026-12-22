import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from editorial import sugerir, nota, indexar
from painel import Mesa
from redacao import sugestoes


class Legendas(unittest.TestCase):
    fala = 'Como você reage quando o cliente pede desconto? Eu pergunto qual parte do serviço ele quer retirar da proposta.'

    def test_gancho_entrega_convite(self):
        w = [[i,i+.5,s] for i,s in enumerate(self.fala.split())]
        scores = nota(w,24)
        anterior = scores.copy()
        titulo,post = sugerir(w,scores)
        self.assertEqual(scores,anterior)
        self.assertEqual(post.split('\n\n')[:2],[titulo,self.fala.split('? ')[1]])
        self.assertEqual(len(post.split('\n\n')),3)
        self.assertNotIn('/100',post)
        self.assertNotIn('#',post)

    def test_abertura_e_fechamento(self):
        f = 'Boa noite! Como você monta uma rotina? Comece com dez minutos. A próxima dica é'
        v = sugestoes(f,'Boa noite!',[30,10,20,20])
        self.assertTrue(v['reels'].startswith('Como você monta uma rotina?'))
        self.assertNotIn('Boa noite',v['reels'])
        self.assertNotIn('próxima dica',v['reels'])
        self.assertIn('dez minutos',v['shorts'])
        self.assertLess(len(v['shorts']),len(v['reels']))

    def test_contraste_e_negacao(self):
        f = 'Eu vendia mais. Mas eu não lucrava mais.'
        post = sugestoes(f,'Eu vendia mais.',[25,25,20,15])['reels']
        self.assertTrue(post.startswith('Eu vendia mais.'))
        self.assertIn('não lucrava',post)

    def test_frase_sem_pontuacao(self):
        f='Boa tarde! Quando eu comecei a ensinar tudo parecia difícil Você conhece esse sentimento No dia em que'
        r=sugestoes(f,'Boa tarde!',[13,10,25,19])
        self.assertIn('difícil.',r['reels'])
        self.assertNotIn('No dia em que',r['reels'])
        self.assertNotIn('Boa tarde',r['reels'])

    def test_tom(self):
        outros = {sugestoes(self.fala,tom=t)['reels'] for t in ('Direto','Conversacional','Didático')}
        self.assertEqual(len(outros),3)

    def test_fala_curta(self):
        self.assertEqual(sugestoes('Duas horas.')['reels'],'Duas horas.')
        with self.assertRaises(ValueError):
            sugestoes(' ')
        texto = 'Não havia oferta disponível ' * 30
        self.assertLessEqual(len(sugestoes(texto)['shorts'].splitlines()[0]),92)

    def test_pergunta_narrada(self):
        r = sugestoes('No fim da reunião eu perguntei, o que você faria diferente? A resposta veio no dia seguinte.',
                      'A pergunta que encerrou a reunião')
        self.assertIn('O que você faria diferente?',r['reels'])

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
