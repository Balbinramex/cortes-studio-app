"""Inicia a cópia original ou a última atualização aprovada."""
import hashlib
import os
from pathlib import Path
import re
import subprocess as sp
import sys

raiz = Path(__file__).resolve().parent
teste = ['--teste'] if '--teste' in sys.argv else []
if '--direto' not in sys.argv:
    os.environ['CORTES_INICIO'] = str(raiz)
    ativa = raiz/'.versoes'/'ativa'
    if ativa.is_file():
        rev = ativa.read_text(encoding='ascii').strip()
        if re.fullmatch('[a-f0-9]{40}', rev):
            nova = raiz/'.versoes'/rev/'iniciar_windows.py'
            if nova.is_file():
                resultado = sp.run([sys.executable, '-X', 'utf8', str(nova), '--direto', *teste], cwd=nova.parent)
                if not resultado.returncode:
                    sys.exit(0)
        print('Não foi possível abrir a atualização. Iniciando a cópia original.')

if Path(sys.executable).parent == Path(os.environ.get('CORTES_INICIO', raiz)) / 'runtime':
    sys.exit(sp.call([sys.executable, '-B', '-X', 'utf8', str(raiz/'work/CortesLive/windows.py'), *teste]))

env = raiz/'.venv'
python = env/'Scripts'/'python.exe'
if not python.exists():
    sp.run([sys.executable, '-m', 'venv', str(env)], check=True)
os.environ['PATH'] = str(python.parent) + os.pathsep + os.environ['PATH']
deps = raiz/'requirements-windows.txt'
pronto = env/('preparado-'+hashlib.sha256(deps.read_bytes()).hexdigest())
if not pronto.exists():
    sp.run([str(python), '-m', 'pip', 'install', '-r', str(deps)], check=True)
    sp.run([str(python), '-c', 'import tkinter, cv2, faster_whisper, PIL, yt_dlp'], check=True)
    if sp.call([str(python), '-m', 'pip', 'install', 'pycapcut==0.0.4']):
        print('Rascunho CapCut indisponível. O kit de vídeo e SRT continua disponível.')
    pronto.touch()
sys.exit(sp.call([str(python), '-X', 'utf8', str(raiz/'work/CortesLive/windows.py'), *teste]))
