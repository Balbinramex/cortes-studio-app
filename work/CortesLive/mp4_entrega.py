"""Nomes portáteis e cópias sem recodificação para a entrega de MP4."""
import filecmp
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path


def nome_portatil(nome):
    """Retira marcas combinantes, sinais e espaços do nome do arquivo."""
    texto = unicodedata.normalize('NFKD', str(nome)).encode('ascii', 'ignore').decode()
    texto = re.sub(r'[^A-Za-z0-9_-]+', '-', texto).strip('-_')
    if not texto:
        texto = 'Corte'
    if re.fullmatch(r'(?i:CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9])', texto):
        texto = 'Corte-' + texto
    if len(texto) > 100:
        codigo = hashlib.sha256(str(nome).encode()).hexdigest()[:12]
        texto = texto[:87].rstrip('-_') + '-' + codigo
    return texto


def video_aprovado(pasta):
    """Reconhece as entregas antigas sem renomeá-las nem duplicá-las."""
    pasta = Path(pasta)
    antigo = pasta / (pasta.name + '.mp4')
    novo = pasta / (nome_portatil(pasta.name) + '.mp4')
    if antigo.exists() or antigo.is_symlink():
        return antigo
    return novo


def salvar_celular(raiz, base, item):
    origem = Path(base).with_suffix('.mp4')
    if not origem.is_file() or origem.is_symlink() or origem.stat().st_size == 0:
        raise ValueError('O MP4 do corte não está disponível.')
    raiz = Path(raiz).resolve()
    pasta = raiz / 'Exportados' / 'Celular'
    if pasta.is_symlink() or pasta.parent.is_symlink():
        raise ValueError('Confira a pasta de exportação.')
    pasta.mkdir(parents=True, exist_ok=True)
    if not pasta.resolve().is_relative_to(raiz):
        raise ValueError('Confira a pasta de exportação.')
    codigo = hashlib.sha256(str(item['id']).encode()).hexdigest()[:12]
    titulo = nome_portatil(item.get('titulo') or 'Corte')[:65].rstrip('-_')
    final = pasta / ('Corte-' + titulo + '-' + codigo + '.mp4')
    if final.is_symlink() or (final.exists() and not final.is_file()):
        raise ValueError('Confira o arquivo de destino.')
    if final.is_file() and filecmp.cmp(origem, final, shallow=False):
        return final
    # Copiar para arquivo temporário e promover somente se estiver completo.
    with tempfile.TemporaryDirectory(dir=pasta) as tmp:
        parte = Path(tmp) / 'video.mp4'
        shutil.copyfile(origem, parte)
        if parte.stat().st_size != origem.stat().st_size:
            raise OSError('Cópia incompleta.')
        os.replace(parte, final)
    return final


def exportar_celular(raiz, base, item):
    final = salvar_celular(raiz, base, item)
    if sys.platform == 'darwin':
        try:
            subprocess.run(['/usr/bin/open', '-R', str(final)], check=True, timeout=10,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except (OSError, subprocess.SubprocessError):
            pass
    return 'MP4 pronto para compartilhar: ' + str(final)
