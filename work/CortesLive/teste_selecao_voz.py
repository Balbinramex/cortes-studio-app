import unittest
from locutor import intervalos_voz, alvo

class Selecao(unittest.TestCase):
    def test_troca(self):
        notas=[-.08,.02,.32,.41,.38,-.05,.4,.35]
        blocos=[(i*6,i*6+6,v) for i,v in enumerate(notas)]
        self.assertEqual(list(intervalos_voz(blocos)),[(12,30),(36,48)])

    def test_breve(self):
        self.assertEqual(list(intervalos_voz([(0,6,.9),(6,12,-1)])),[])

    def test_opcional(self):
        self.assertIsNone(alvo({}))
        self.assertIsNone(alvo({'voz':'ausente','filtrar_voz':False}))
