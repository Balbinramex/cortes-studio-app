"""Oferece somente instaladores publicados no canal estável."""
import json
import re
import sys
import platform
from urllib.request import Request,urlopen

REPO='Balbinramex/cortes-studio-app'
VERSAO='0.9.13'
INTERVALO=900

def escolher(releases,sistema,atual=VERSAO,arquitetura=None):
    nomes={'win32':['Cortes-Studio-Windows.exe'],'darwin':['Cortes-Studio-Mac.zip','Cortes-Studio-Mac.dmg']}
    if sistema=='darwin' and (arquitetura or platform.machine()).lower() in ('x86_64','amd64'):
        nomes['darwin']=['Cortes-Studio-Mac-Intel.zip']
    if not isinstance(releases,list) or sistema not in nomes:
        raise ValueError('Canal de atualização indisponível.')
    maior=tuple(map(int,atual.split('.')))
    oferta=None
    for r in releases:
        tag=r.get('tag_name','')
        if r.get('draft',True) or r.get('prerelease',True) or not r.get('published_at'):continue
        if not re.fullmatch(r'v[0-9]{1,6}\.[0-9]{1,6}\.[0-9]{1,6}',tag):continue
        numero=tuple(map(int,tag[1:].split('.')))
        if numero<=maior:continue
        for nome in nomes[sistema]:
            url=f'https://github.com/{REPO}/releases/download/{tag}/{nome}'
            if any(a.get('name')==nome and a.get('state')=='uploaded' and a.get('size',0)>0 and
                   a.get('browser_download_url')==url for a in r.get('assets',[])):
                maior=numero
                oferta=dict(versao=tag[1:],url=url,resumo=(r.get('body') or r.get('name') or '').strip()[:500])
                break
    return oferta

def verificar():
    req=Request(f'https://api.github.com/repos/{REPO}/releases?per_page=30',
                headers={'User-Agent':'Cortes-Studio/'+VERSAO,'Accept':'application/vnd.github+json','Cache-Control':'no-cache'})
    with urlopen(req,timeout=12) as r:
        if r.url!=req.full_url:raise ValueError('Origem inesperada.')
        data=r.read(2000001)
    if len(data)>2000000:raise ValueError('Resposta muito grande.')
    return escolher(json.loads(data),sys.platform)

if __name__=='__main__' and sys.argv[1:]==['consultar']:
    print(json.dumps(verificar() or {}))
