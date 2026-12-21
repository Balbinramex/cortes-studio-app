import unittest
from live import merge,choose
from motion import captions
class Teste(unittest.TestCase):
    def test_juncao(self):
        self.assertEqual(len(merge([[23.9,24.3,'para']],[[24.1,24.4,'para']],24)),1)
        self.assertEqual(len(merge([[23.6,23.9,'não']],[[24.1,24.4,'não']],24)),2)
    def test_final(self):
        frase='O que você faz quando seu cliente pede desconto logo na primeira conversa? Eu pergunto qual parte do serviço ele quer retirar da proposta.'
        w=[[i,i+.7,s] for i,s in enumerate(frase.split())]
        self.assertEqual(choose(w,36,'local')[:2],(0,len(w)-1))
        self.assertIsNone(choose(w,20,'local'))
        w[-1][-1]='proposta?'
        self.assertIsNone(choose(w,36,'local'))
    def test_legenda(self):
        a=captions([[1,1,'A única coisa'],[1,1.8,'que uma raiz faz'],[2,3,'é buscar água.']],3.5)
        self.assertEqual(a.count('Dialogue: 1,'),3)
if __name__=='__main__': unittest.main()
