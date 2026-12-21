import unittest,tempfile, json,io
from pathlib import Path
from PIL import Image
from banco import candidatos,registrar,salvar,listar,obter
from camadas import escrever,render
class Camadas(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder=Path(self.tmp.name).resolve()
        self.im=dict(url='https://upload.wikimedia.org/x.jpg',descriptionurl='https://commons.wikimedia.org/wiki/File:X.jpg',mime='image/jpeg',height=1920,width=1080,extmetadata={'LicenseShortName':{'value':'CC0'},'Artist':{'value':'<b>Artista</b>'}})
    def lista(self):
        return list(candidatos([{'title':'File:X.jpg','imageinfo':[self.im]}]))
    def test_licenca(self):
        self.assertEqual(self.lista()[0]['author'],'Artista')
        for lic in ['CC BY-NC','CC BY-SA','']:
            self.im['extmetadata']['LicenseShortName']['value']=lic
            self.assertEqual(self.lista(),[])
    def test_origem(self):
        self.im['url']='https://example.org/x'
        self.assertEqual(self.lista(),[])
        with self.assertRaises(ValueError):obter('file:///tmp/X.jpg',1024)
    def test_salvar(self):
        data=io.BytesIO()
        Image.new('RGB',(600,500)).save(data,'JPEG')
        c=self.lista()[0]
        row=registrar(self.folder/'.busca',c,data.getvalue(),self.im['url'])
        self.assertFalse(listar(self.folder))
        for _ in range(2):salvar(self.folder,Path(row['path']))
        self.assertEqual(len(listar(self.folder)),1)
        self.assertEqual(listar(self.folder)[0]['source'],self.im['descriptionurl'])
    def test_titulo(self):
        p=self.folder/'t.ass'
        escrever(p,r'{\an5}Texto',0,2,200)
        self.assertNotIn(r'{\an5}Texto',p.read_text())
        with self.assertRaises(ValueError):escrever(p,'x'*25,0,2,200)
    def test_limites(self):
        p=self.folder/'c.mp4'
        p.write_bytes(b'original')
        p.with_suffix('.meta.json').write_text(json.dumps(dict(duration=10)))
        for t,d in [(-1,1),(9.9,2),(22,5),(5,0)]:
            with self.assertRaises(ValueError):render(p,self.folder/'new',t,d,'abc')
        with self.assertRaises(ValueError):render(p,p,0,1,'texto')
        self.assertEqual(p.read_bytes(),b'original')
if __name__=='__main__':unittest.main()
