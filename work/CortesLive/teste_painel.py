from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import shutil
import http.client,json,threading,subprocess
import numpy as np
from curadoria import repetido,marcas,passa,melhores,perfil_ativo,salvar
from montagem import remover,vicios,apoio,transformar,finalizar,projeto,FF,Estilo
from painel import Mesa,servidor_web,verificar_canal,espelhar
from locutor import angulos

class Painel(unittest.TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.r=Path(temp.name)
        self.m=Mesa(self.r)

    def test_exportacao_celular(self):
        base=self.r/'corte-001'
        base.with_suffix('.mp4').write_bytes(b'video original')
        self.m.itens['sessao']=(base,dict(id='sessao',titulo='Café'))
        from unittest.mock import patch
        with patch('mp4_entrega.sys.platform','linux'):
            resultado=self.m.agir(dict(acao='exportar_celular',id='sessao'))
        arquivos=list((self.r/'Exportados'/'Celular').glob('*.mp4'))
        self.assertEqual(len(arquivos),1)
        self.assertEqual(arquivos[0].read_bytes(),b'video original')
        self.assertIn(str(arquivos[0]),resultado)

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

    @unittest.skipUnless(shutil.which(FF) and shutil.which("ffprobe"), "Requer FFmpeg")
    def test_revisao_sincronizada(self):
        src=self.r/'fonte'
        dst=self.r/'resultado'
        subprocess.run([FF,'-v','error','-f','lavfi','-i','color=s=270x480:r=30:d=3',
                        '-f','lavfi','-i','sine=sample_rate=44100:duration=3',
                        '-c:v','libx264','-c:a','aac',str(src.with_suffix('.base.mp4'))],check=True)
        salvar(src.with_suffix('.json'),[[0,.29,'Uma'],[.29,1.18,'ah'],[1.18,2.9,'frase.']])
        transformar(src,dst,[1])
        finalizar(self.r,dst,Estilo(),{'audio':True,'palavra':True})
        saida=subprocess.check_output(['ffprobe','-v','error','-show_entries','stream=duration',
            '-of','csv=p=0',str(dst.with_suffix('.mp4'))],text=True)
        video,audio=map(float,saida.splitlines())
        self.assertAlmostEqual(video,2.1,delta=.034)
        self.assertLess(abs(video-audio),.034)
        dst.with_suffix('.srt').write_text('1\n00:00:00,000 --> 00:00:01,000\nUma frase.\n',encoding='utf8')
        mensagem=projeto(self.r,dst)
        self.assertTrue(list(self.r.rglob('Legendas.srt')))
        self.assertTrue(list(self.r.rglob('Video.mp4')))
        print(mensagem)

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
        self.assertIn(b'Cortes-Studio.svg',acesso(url)[1])
        self.assertIn(b'<svg',acesso(url+'Cortes-Studio.svg')[1])
        self.assertEqual(acesso(url+'estado')[0],200)
        self.assertEqual(acesso(url+'acao',{'acao':'parar'},'https://example.org')[0],403)
        self.assertEqual(acesso(url+'acao',{'acao':'parar'})[0],200)
        s.alvo='unico'
        self.assertIn(b'Cortes-Studio.svg',acesso(url)[1])
        self.assertEqual(acesso(url+'Cortes-Studio.svg')[0],200)
        self.assertEqual(acesso(url+'estado')[0],404)
        self.assertEqual(acesso(url+'acao',{'acao':'diagnostico'})[0],403)
        s.vence=0
        self.assertEqual(acesso(url)[0],404)
