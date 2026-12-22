import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock
from reprise import baixar, validar, gravacao, motivo

URL='https://www.youtube.com/watch?v=abcdefghijk'

class Gravacao(unittest.TestCase):
    def setUp(self):
        self.pasta=tempfile.TemporaryDirectory()
        self.addCleanup(self.pasta.cleanup)
        self.root=Path(self.pasta.name)
        self.log=Mock()
        self.check=Mock()

    @patch('reprise.yt_path',return_value='yt-dlp')
    @patch('reprise.gravacao')
    @patch('reprise.consultar')
    def test_inicio_video(self,probe,download,_):
        for status,duration,total in [('not_live',2812,120),('was_live',31,31)]:
            with self.subTest(status=status):
                probe.return_value=Mock(returncode=0,stdout=f'{status}|NA|{duration}')
                baixar(URL,2,self.root,self.log,self.check)
                download.assert_called_with(URL,self.root,total,self.log,self.check,ipv4=False)

    @patch('reprise.yt_path',return_value='yt-dlp')
    @patch('reprise.sp.Popen')
    @patch('reprise.validar')
    def test_importacao(self,validate,run,_):
        (self.root/'Gravacao-1.mp4').touch()
        run.side_effect=[Mock(returncode=i,poll=Mock(return_value=i)) for i in (1,0)]
        gravacao(URL,self.root,120,self.log,self.check)
        validate.assert_called_once_with(self.root/'Gravacao-1.mp4',120)
        for call in run.call_args_list:
            cmd=call.args[0]
            self.assertNotIn('--live-from-start',cmd)
            self.assertIn('--no-live-from-start',cmd)
            self.assertEqual(cmd[cmd.index('--download-sections')+1],'*0-120')
            self.assertEqual(cmd[-1],URL)

    @patch('reprise.sp.check_output')
    def test_qualidade(self,probe):
        for video,audio,ok in [(120,120.03,True),(120,0,False),(120,100,False),(60,60,False)]:
            probe.return_value=json.dumps(dict(streams=[dict(codec_type='audio',duration=audio),dict(codec_type='video',duration=video)]))
            if ok:self.assertEqual(validar('video.mp4',120),'video.mp4')
            else:
                with self.assertRaises(SystemExit):validar('video.mp4',120)

    def test_diagnostico(self):
        for erro in ['403 Forbidden','Sign in','requested format is not available','error']:
            self.assertNotIn('https',motivo(erro+' https://example.com/privado'))

class Ritmo(unittest.TestCase):
    def setUp(self):
        self.fala='Quando a chuva cai na terra seca as sementes começam a crescer e o campo ganha uma nova cor'
        self.w=[[i*.8,(i+1)*.8,t] for i,t in enumerate(self.fala.split())]
        self.fim=self.w[-1][1]

    def teste_inicio(self):
        from arquivo import selecionar
        w=self.w+[[self.fim,self.fim+.6,'Você']]
        self.assertEqual(selecionar(w,'local',None,lambda a,b:True),(0,len(w)-2,'Ritmo e início de frase'))
        self.assertIsNone(selecionar(w,'local',None,lambda a,b:False))
        self.assertIsNone(selecionar(w,'agy',None,lambda a,b:True))

    def teste_limite(self):
        from arquivo import selecionar
        for final,proxima in [('é','Ele'),('de','Uma'),('profeta','José'),('vez,','Quando')]:
            w=self.w+[[self.fim,self.fim+.4,final],[self.fim+.4,self.fim+.8,proxima]]
            self.assertIsNone(selecionar(w,'local',None,lambda a,b:True))
        self.assertIsNone(selecionar(self.w,'local',None,lambda a,b:True))
