import unittest
from referencia import criterio,zonas
from live import limpar_erros,choose
from arquivo import selecionar
from reprise import baixar
from pathlib import Path
from unittest.mock import patch

class Perfil(unittest.TestCase):
    def test_visual(self):
        x=(.78,.51,False,True)
        self.assertTrue(criterio([x]*15)['passou'])
        for neg in [(.45,.45,False,True),(.80,.50,False,False),(.91,.55,True,True)]:
            self.assertFalse(criterio([neg]*20)['passou'])
    def test_troca(self):
        x=(.76,.52,False,True)
        y=(.12,.53,False,False)
        seq=[x]*12+[y]*8+[x]*11
        self.assertEqual(list(zonas(seq)),[(0,12),(20,31)])
        self.assertFalse(criterio(seq)['passou'])
    def test_hallucination(self):
        w=[[0,.2,'Tudo'],[.2,.55,'certo.']]
        self.assertEqual(limpar_erros(w+[[.9,.9,t] for t in 'a b c d e f g h'.split()]),w)
    def test_frase(self):
        fala="Certa vez um homem chegou a mim e falou o seguinte, você pode perder a casa e ainda ter o conhecimento."
        w=[[n*.55,n*.55+.4,s] for n,s in enumerate(fala.split())]
        self.assertTrue(selecionar(w,'local',choose,lambda a,b:True))
        self.assertFalse(selecionar(w,'local',choose,lambda a,b:False))
        self.assertFalse(selecionar(w[:-1],'local',choose,lambda a,b:True))
    def test_dvr(self):
        with patch('reprise.yt_path',return_value='yt-dlp'),patch('reprise.prefixo',return_value=['yt-dlp','--live-from-start']),patch('reprise.consultar') as p,patch('reprise.juntar') as join:
            p.return_value.returncode=0
            p.return_value.stdout='is_live|10000|NA'
            baixar('https://youtube.com/live/123',10,Path('.'),print,lambda:None)
            self.assertEqual(join.call_args.args[2],600)
            for cmd in join.call_args.args[0]:
                self.assertIn('--live-from-start',cmd)
                self.assertIn('[protocol=http_dash_segments_generator]',cmd[cmd.index('-f')+1])
            p.return_value.stdout='post_live|10000|NA'
            with self.assertRaises(SystemExit): baixar('https://youtube.com/live/123',10,Path('.'),print,lambda:None)
if __name__=='__main__':unittest.main()
