"""Consulta somente a main pública. A instalação usa o commit aceito pelo usuário."""
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess as sp
import sys
from tempfile import TemporaryDirectory
from urllib.request import Request, urlopen
from zipfile import ZipFile

REPO = 'Balbinramex/cortes-studio-app'
API = 'https://api.github.com/repos/' + REPO
PASTA = Path(__file__).resolve().parent
PROJETO = PASTA.parents[1]
ARQUIVOS = ['README.md', 'Cortes-Studio.cmd', 'iniciar_windows.py', 'requirements-windows.txt',
            '.gitignore', '.gitattributes', '.github/workflows/windows.yml', '.github/workflows/distribuir.yml',
            'Instalar.command', 'Cortes.iss', 'Preparar.cmd', 'work/CortesLive/painel.html','work/CortesLive/telefone.html',
            'work/CortesLive/Cortes-Studio.svg', 'work/CortesLive/Cortes-Studio.ico.b64']
PADROES = ['work/CortesLive/*.py', 'work/CortesLive/*.command', 'work/CortesLive/editor.txt',
           'work/app/*.swift', 'work/app/*.sh', 'work/app/tests/*.swift']


def validar_id(valor):
    if not isinstance(valor, str) or not re.fullmatch('[a-f0-9]{40}', valor):
        raise ValueError('Identificador inválido.')
    return valor


def blob(dados):
    return hashlib.sha1(b'blob %d\0' % len(dados) + dados).hexdigest()


def manifesto(raiz):
    arquivos = [raiz / nome for nome in ARQUIVOS]
    for padrao in PADROES:
        arquivos.extend(raiz.glob(padrao))
    return {p.relative_to(raiz).as_posix(): blob(p.read_bytes().replace(b'\r\n', b'\n'))
            for p in arquivos if p.is_file() and not p.is_symlink()}


def obter(url, limite=2_000_000):
    req = Request(url, headers={'User-Agent':'Cortes-Studio', 'Cache-Control':'no-cache'})
    with urlopen(req, timeout=20) as resposta:
        if not resposta.url.startswith(('https://api.github.com/', 'https://codeload.github.com/')):
            raise ValueError('Origem inesperada.')
        dados = resposta.read(limite+1)
    if len(dados)>limite:
        raise ValueError('Resposta muito grande.')
    return dados


def arquivos_remotos(sha):
    arvore = json.loads(obter(f'{API}/git/trees/{validar_id(sha)}?recursive=1'))
    if arvore.get('truncated'):
        raise ValueError('Lista incompleta.')
    arquivos = {}
    for item in arvore['tree']:
        if item['type']=='tree':
            continue
        nome = item['path']
        if (item['mode'] not in ('100644','100755') or
                not re.fullmatch(r'[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*', nome)
                or any(parte in ('.','..','.git') or parte.endswith('.') for parte in nome.lower().split('/'))):
            raise ValueError('Caminho ou tipo inválido.')
        arquivos[nome] = validar_id(item['sha'])
    if not {'iniciar_windows.py','work/app/Bundle.sh','work/CortesLive/windows.py'} <= arquivos.keys():
        raise ValueError('Pacote incompatível.')
    return arquivos


def verificar():
    ponta = json.loads(obter(API+'/commits/main'))
    sha = validar_id(ponta['sha'])
    gravado = PASTA / 'origem.json'
    local = json.loads(gravado.read_text()) if gravado.is_file() else manifesto(PROJETO)
    remoto = arquivos_remotos(sha)
    if local == remoto:
        return None
    mensagem = ponta['commit']['message'].strip()[:650]
    return {'sha':sha, 'resumo':mensagem}


def extrair(sha, destino):
    esperado = arquivos_remotos(sha)
    dados = obter(f'https://codeload.github.com/{REPO}/zip/{sha}', 12_000_000)
    with ZipFile(io.BytesIO(dados)) as pacote:
        if sum(i.file_size for i in pacote.infolist()) > 30_000_000:
            raise ValueError('Pacote grande demais.')
        for item in pacote.infolist():
            if item.is_dir():
                continue
            raiz, _, nome = item.filename.partition('/')
            if raiz != 'cortes-studio-app-'+sha or nome not in esperado:
                raise ValueError('Arquivo inesperado.')
            conteudo = pacote.read(item)
            if blob(conteudo.replace(b'\r\n', b'\n')) != esperado.pop(nome):
                raise ValueError('Conteúdo diferente do commit aprovado.')
            arq = destino / nome
            arq.parent.mkdir(parents=True, exist_ok=True)
            with arq.open('xb') as f:
                f.write(conteudo)
    if esperado:
        raise ValueError('Download incompleto.')


def instalar_windows(sha, raiz):
    # O atalho original continua funcionando. A versão ativa só muda após o teste.
    versoes = raiz / '.versoes'
    versoes.mkdir(exist_ok=True)
    if versoes.is_symlink() or versoes.resolve().parent != raiz.resolve():
        raise ValueError('Pasta de versões inválida.')
    with TemporaryDirectory(dir=versoes) as tmp:
        pasta = Path(tmp)
        extrair(sha, pasta)
        destino = versoes / validar_id(sha)
        if destino.exists():
            raise ValueError('Esta versão já foi baixada. Confira a pasta .versoes.')
        pasta.rename(destino)
        try:
            sp.run([sys._base_executable, '-X', 'utf8', str(destino/'iniciar_windows.py'),
                    '--direto','--teste'], cwd=destino, check=True, timeout=900)
            marcador = versoes / (sha+'.tmp')
            marcador.write_text(sha, encoding='ascii')
            marcador.replace(versoes/'ativa')
        except BaseException:
            shutil.rmtree(destino, ignore_errors=True)
            raise


def preparar_mac(sha, raiz):
    # Compilar uma nova cópia separada, sem tocar no app em execução.
    anterior = raiz / validar_id(sha) / 'Cortes Studio.app'
    if anterior.exists():
        sp.run(['codesign','--verify','--deep','--strict',str(anterior)],check=True)
        return str(anterior)
    with TemporaryDirectory() as tmp:
        pasta = Path(tmp)
        extrair(sha, pasta)
        (pasta/'work/clang').mkdir(parents=True)
        for script in ('build-editor.sh','compile.sh','Bundle.sh'):
            sp.run(['/bin/bash','work/app/'+script], cwd=pasta, check=True, stdout=sp.DEVNULL, timeout=600)
        app, = pasta.glob('work/kit*/Cortes Studio.app')
        sp.run(['codesign','--verify','--deep','--strict',str(app)],check=True)
        raiz.mkdir(parents=True,exist_ok=True)
        destino = raiz / validar_id(sha) / app.name
        destino.parent.mkdir(exist_ok=False)
        shutil.copytree(app,destino)
        return str(destino)


if __name__ == '__main__':
    if sys.argv[1]=='manifesto':
        print(json.dumps(manifesto(PROJETO)))
    elif sys.argv[1]=='consultar':
        print(json.dumps(verificar() or {}))
    elif sys.argv[1]=='preparar':
        print(json.dumps({'app':preparar_mac(sys.argv[2], Path(sys.argv[3]))}))
