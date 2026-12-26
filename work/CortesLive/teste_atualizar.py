import unittest
import atualizar as app

def release(v='0.9.13',nome='Cortes-Studio-Windows.exe',**opts):
    tag='v'+v
    a=dict(name=nome,state='uploaded',size=5000,browser_download_url=f'https://github.com/{app.REPO}/releases/download/{tag}/{nome}')
    return dict(dict(tag_name=tag,published_at='2026',draft=False,prerelease=False,assets=[a],body='Melhorias'),**opts)

class Versoes(unittest.TestCase):
    def test_versao(self):
        for v in ['0.9.10','0.9.12','0.9.15-beta','1.1','0.8.99']:
            self.assertIsNone(app.escolher([release(v)],'win32','0.9.12'))
        self.assertEqual(app.escolher([release('0.10.0'),release('0.9.99')],'win32','0.9.12')['versao'],'0.10.0')
    def test_incompleta(self):
        for kw in [dict(draft=True),dict(prerelease=True),dict(published_at=None),dict(assets=[])]:
            self.assertIsNone(app.escolher([release(**kw)],'win32','0.9.11'))
        for k,v in [('state','starter'),('size',0),('browser_download_url','https://example.org/')]:
            a=release();a['assets'][0][k]=v
            self.assertIsNone(app.escolher([a],'win32','0.9.11'))
    def test_plataforma(self):
        w=release()
        self.assertIsNone(app.escolher([w],'darwin','0.9.11'))
        for ext in ('zip','dmg'):
            m=release(nome='Cortes-Studio-Mac.'+ext)
            self.assertIsNone(app.escolher([m],'win32','0.9.11'))
            self.assertTrue(app.escolher([m],'darwin','0.9.11','arm64')['url'].endswith(ext))

    def test_intel(self):
        i=release(nome='Cortes-Studio-Mac-Intel.zip')
        a=release(nome='Cortes-Studio-Mac.zip')
        self.assertIsNone(app.escolher([a],'darwin','0.9.12','x86_64'))
        self.assertIsNone(app.escolher([i],'darwin','0.9.12','arm64'))
        self.assertTrue(app.escolher([i],'darwin','0.9.12','x86_64')['url'].endswith('-Intel.zip'))
