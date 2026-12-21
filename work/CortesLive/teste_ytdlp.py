import unittest
from unittest.mock import patch
from pagina import Fonte, escolher, acompanhar, FalhaTemporaria, Encerrada, resolver

PAGE='https://www.youtube.com/live/exemplo'
def faixa(h,**kw):
    return dict({'url':f'https://example.org/{h}.m3u8','height':h,'protocol':'m3u8_native',
                 'vcodec':'avc1','acodec':'mp4a.40.2'},**kw)

class Entrada(unittest.TestCase):
    def test_qualidade(self):
        f=escolher({'live_status':'is_live','formats':[faixa(2160),faixa(1080),faixa(720)]})
        self.assertEqual(f.url,'https://example.org/1080.m3u8')
        self.assertIn('-live_start_index',f.entrada())

    def test_audio_e_video(self):
        f=escolher({'is_live':True,'formats':[faixa(1080,acodec='none'),faixa(900,has_drm=True),faixa(720)]})
        self.assertEqual(f.url,'https://example.org/720.m3u8')

    def test_status(self):
        for state in ('not_live','is_upcoming'):
            with self.assertRaises(SystemExit): escolher({'live_status':state})
        for state in ('was_live','post_live'):
            with self.assertRaises(Encerrada): escolher({'live_status':state})

    def test_direto(self):
        with patch('pagina.yt_path',side_effect=AssertionError):
            self.assertTrue(resolver('https://example.org/live.m3u8?x=7').hls)
            self.assertEqual(resolver('/local/live.mp4').entrada(),['-i','/local/live.mp4'])

    def test_queda_e_retomada(self):
        fontes=[Fonte('https://example.org/1'),FalhaTemporaria('rede'),Fonte('https://example.org/2'),Encerrada('fim')]
        capturas=[]; delays=[]
        def gravar(f,n):
            capturas.append(f.url)
            return n>0
        with patch('pagina.resolver',side_effect=fontes):
            acompanhar(PAGE,gravar,lambda *x:None,delays.append)
        self.assertEqual(capturas,['https://example.org/1','https://example.org/2'])
        self.assertEqual(delays,[2,5,10])

    def test_limite(self):
        with patch('pagina.resolver',side_effect=FalhaTemporaria('rede')) as resolve:
            with self.assertRaises(SystemExit):
                acompanhar(PAGE,None,lambda *x:None,lambda x:None)
            self.assertEqual(resolve.call_count,4)

if __name__=='__main__': unittest.main()
