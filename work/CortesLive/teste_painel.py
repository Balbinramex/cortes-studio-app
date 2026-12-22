from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import http.client,json,threading,subprocess
import numpy as np
from curadoria import repetido,marcas,passa,melhores,perfil_ativo,salvar
from montagem import remover,vicios,apoio
from painel import Mesa,servidor_web,verificar_canal,espelhar
from locutor import angulos

class Painel(unittest.TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.r=Path(temp.name)
        self.m=Mesa(self.r)

    def test_editorial(self):
        s='Você sabe o pior erro? Uma vez eu vi como uma decisão pode mudar nossas escolhas para sempre!'
        self.assertTrue({'Gancho','Contraponto','História','Impacto'}<=set(marcas(s)))
        self.assertFalse(passa(s,12,{'tema':'gerência'}))
        self.assertTrue(passa(s,12,{'tema':'decisao'}))
        vistos=[]
        self.assertFalse(repetido(s,vistos))
        self.assertTrue(repetido(s.lower(),vistos))
        w=[[i,i+.8,x] for i,x in enumerate(s.split())]
        self.assertEqual(len(melhores(w,{'quantidade':1},lambda *_:True)),1)
        self.assertFalse(melhores(w,{},lambda *_:False))

    def test_perfil(self):
        p=dict(nome='Padrão',estilo='studio',cor='#aabbcc',tamanho=100,altura=1250,zoom=100,minimo=10,maximo=60,quantidade=5)
        self.m.gravar({'perfil':p})
        self.assertEqual(perfil_ativo(self.r)['nome'],p['nome'])
        self.m.gravar({'ativo':''})
        self.assertEqual(perfil_ativo(self.r),{})
        with self.assertRaises(ValueError):self.m.gravar({'perfil':dict(p,minimo=61)})

    def test_transcricao(self):
        w=[[0,.2,'Ah'],[.2,.6,'uma'],[.6,1,'vez']]
        self.assertEqual(vicios(w),[0])
        a,b=remover(w,[0])
        self.assertEqual(a[0],[0,.4,'uma'])
        self.assertEqual(w[0][2],'Ah')
        with self.assertRaises(ValueError):remover(w,[0,1,2])

    def test_imagem(self):
        banco=self.r/'Banco de imagens'
        banco.mkdir()
        (banco/'chuva.jpg').touch()
        self.assertEqual(apoio(self.r,[[2,3,'chuva']])[1],2)

    def test_mic(self):
        a=np.tile([1000,-1000],8)
        b=np.zeros_like(a)
        b[4:12]=3*a[4:12]
        self.assertEqual(angulos(a,b,4),[(1,3)])

    def test_monitor(self):
        self.assertEqual(verificar_canal('https://youtube.com/@canal'),'https://www.youtube.com/@canal/live')
        with self.assertRaises(ValueError):verificar_canal('https://youtube.com.invalid/@canal')

    def test_pasta(self):
        pasta=self.r/'aprovado'
        pasta.mkdir()
        for f in ('corte-001.mp4','Texto.txt','corte-001.base.mp4','perfis.json'):(pasta/f).touch()
        espelhar(pasta,self.r)
        self.assertEqual({p.name for p in (self.r/'Cortes Studio'/'aprovado').iterdir()},{'corte-001.mp4','Texto.txt'})

    def test_acesso(self):
        try:s=servidor_web(self.m)
        except PermissionError:self.skipTest('Loopback indisponível')
        self.addCleanup(s.server_close)
        threading.Thread(target=s.serve_forever,daemon=True).start()
        self.addCleanup(s.shutdown)
        def acesso(caminho,op=None,origem=None):
            h=http.client.HTTPConnection(s.endereco,timeout=5)
            h.request('POST' if op else 'GET',caminho,json.dumps(op) if op else None,
                      {'Content-Type':'application/json','Origin':origem or 'http://'+s.endereco})
            resposta=h.getresponse()
            b=resposta.read()
            h.close()
            return resposta.status,b
        url='/'+s.chave+'/'
        self.assertEqual(acesso('/estado')[0],404)
        self.assertEqual(acesso(url+'estado')[0],200)
        self.assertEqual(acesso(url+'acao',{'acao':'parar'},'https://example.org')[0],403)
        self.assertEqual(acesso(url+'acao',{'acao':'parar'})[0],200)
        s.alvo='unico'
        self.assertEqual(acesso(url+'estado')[0],404)
        self.assertEqual(acesso(url+'acao',{'acao':'diagnostico'})[0],403)
        s.vence=0
        self.assertEqual(acesso(url)[0],404)
