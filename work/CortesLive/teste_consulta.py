import subprocess as sp
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch
import reprise

URL = 'https://www.youtube.com/watch?v=abcdefghijk'


@patch('reprise.yt_path', return_value='yt-dlp')
class Consulta(unittest.TestCase):
    @patch('reprise.gravacao')
    @patch('reprise.consultar')
    def test_segunda_tentativa(self, consulta, gravacao, yt):
        consulta.side_effect=[sp.TimeoutExpired('yt-dlp',30),
                              sp.CompletedProcess([],0,'was_live|NA|52.5\n','')]
        reprise.baixar(URL,2,Path('.'),Mock(),Mock())
        inicial, repeticao = consulta.call_args_list
        self.assertIn('youtube:skip=hls,dash',inicial.args[0])
        self.assertNotIn('--live-from-start',inicial.args[0])
        self.assertIn('--force-ipv4',repeticao.args[0])
        self.assertGreater(repeticao.args[1],45)
        self.assertEqual(gravacao.call_args.args[2],52)
        self.assertTrue(gravacao.call_args.kwargs['ipv4'])

    @patch('reprise.sp.Popen')
    @patch('reprise.consultar',side_effect=sp.TimeoutExpired('yt-dlp',30))
    def test_duplo_timeout_protege_live(self, consulta, popen, yt):
        popen.return_value=Mock(returncode=0,poll=Mock(return_value=0))
        with self.assertRaisesRegex(SystemExit,'gravação publicada'):
            reprise.baixar(URL,2,Path('.'),Mock(),Mock())
        cmd=popen.call_args.args[0]
        self.assertEqual(cmd.count('--match-filters'),2)
        self.assertIn('live_status=not_live',cmd)
        self.assertIn('live_status=was_live',cmd)
        self.assertIn('*0-120',cmd)
        self.assertNotIn('--live-from-start',cmd)

    @patch('reprise.consultar')
    def test_login(self, consulta, yt):
        consulta.return_value=sp.CompletedProcess([],1,'','Sign in to confirm https://example.org')
        with self.assertRaisesRegex(SystemExit,'login') as erro:
            reprise.baixar(URL,2,Path('.'),Mock(),Mock())
        self.assertNotIn('https',str(erro.exception))
        consulta.assert_called_once()

    @patch('reprise.consultar')
    def test_dns(self, consulta, yt):
        consulta.side_effect=[sp.CompletedProcess([],1,'','Unable to download: getaddrinfo failed'),
                              sp.CompletedProcess([],1,'','Unable to download: Failed to resolve www.youtube.com')]
        with self.assertRaisesRegex(SystemExit,'DNS'):
            reprise.baixar(URL,2,Path('.'),Mock(),Mock())
        self.assertEqual(consulta.call_count,2)

    def test_subprocesso_real(self, yt):
        cmd=[sys.executable,'-c','print("was_live|NA|34")']
        self.assertEqual(reprise.consultar(cmd,15,Mock(),Mock()).stdout.strip(),'was_live|NA|34')
        cmd=[sys.executable,'-c','import time; time.sleep(15)']
        with self.assertRaises(sp.TimeoutExpired):
            reprise.consultar(cmd,1,Mock(),Mock())
        with self.assertRaises(KeyboardInterrupt):
            reprise.consultar(cmd,15,Mock(),Mock(side_effect=KeyboardInterrupt))
