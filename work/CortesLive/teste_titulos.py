import unittest
from titulos import TITULOS,validar_titulo
from montagem import letreiros

class Titulos(unittest.TestCase):
    def test_estilos(self):
        for estilo in TITULOS:
            t=validar_titulo(dict(texto='Teste',estilo=estilo,inicio=1,fim=3,tamanho=80,auto_tamanho=False),5)
            ass=letreiros(dict(titulos=[t]))
            self.assertIn('TESTE',ass.upper())
            self.assertIn('0:00:01.00',ass)
        self.assertEqual(letreiros({}),'')

    def test_texto(self):
        with self.assertRaises(ValueError):validar_titulo({'texto':'{teste}'},2)
