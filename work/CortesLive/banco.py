"""Busca no Commons. Só os arquivos escolhidos entram no banco permanente."""
from pathlib import Path
import html,json,hashlib,tempfile,re,io,os
from urllib.parse import urlencode
from urllib.request import Request,build_opener,HTTPRedirectHandler
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
from uuid import uuid4

TIPOS={'image/jpeg':'.jpg','image/png':'.png','image/webp':'.webp'}
LICENCAS={'CC0','Public domain','CC0 1.0'}
class Direto(HTTPRedirectHandler):
    def redirect_request(self,*args):return None

def obter(url,maximo):
    if not url.startswith(('https://upload.wikimedia.org/','https://commons.wikimedia.org/w/api.php?')):
        raise ValueError("Origem de imagem inválida.")
    pedido=Request(url,headers={'User-Agent':'CortesStudio/0.6 (local desktop; media search)'})
    with build_opener(Direto()).open(pedido,timeout=14) as resposta:
        data=resposta.read(maximo+1)
        if len(data)>maximo:raise ValueError("Arquivo muito grande.")
        return data

def pesquisar(termo):
    termo=' '.join(termo.split())[:88]
    if not termo:raise ValueError('Digite o assunto da imagem.')
    query=urlencode(dict(action='query',generator='search',gsrsearch=termo,gsrnamespace=6,gsrlimit=30,prop='imageinfo',iiprop='url|size|mime|extmetadata',iiurlwidth=1280,format='json',formatversion='2'))
    data=json.loads(obter('https://commons.wikimedia.org/w/api.php?'+query,4000000))
    if 'error' in data:raise ValueError('O Commons não respondeu à consulta. Tente outra palavra.')
    return data.get('query',{}).get('pages',[])

def candidatos(paginas):
    for page in sorted(paginas,key=lambda p:p.get('index',1000)):
        if not page.get('imageinfo'):continue
        im=page['imageinfo'][0]
        ext=im.get('extmetadata',{})
        def campo(k):return html.unescape(re.sub('<[^>]+>','',ext.get(k,{}).get('value',''))).strip()[:180]
        lic=campo('LicenseShortName')
        if lic not in LICENCAS or im.get('mime') not in TIPOS or min(im.get('width',0),im.get('height',0))<480:continue
        if not im.get('descriptionurl','').startswith('https://commons.wikimedia.org/wiki/File:'):continue
        urls=[u.split('?')[0] for u in (im.get('url',''),im.get('thumburl','')) if u.startswith('https://upload.wikimedia.org/')]
        if not urls:continue
        if im.get('size',0)>13000000 or im.get('width',0)*im.get('height',0)>44000000:urls=urls[1:]
        if not urls:continue
        yield dict(title=page['title'].split(':',1)[-1],author=campo('Artist') or 'Wikimedia Commons',license=lic,source=im['descriptionurl'],urls=urls)

def registrar(folder,candidate,data,url):
    with Image.open(io.BytesIO(data)) as im:
        if im.format not in ('JPEG','PNG','WEBP') or im.width*im.height>44000000 or min(im.size)<450:raise ValueError("Formato inválido.")
        im.verify()
        ext={'JPEG':'.jpg','PNG':'.png','WEBP':'.webp'}[im.format]
    folder.mkdir(parents=True,exist_ok=True)
    key=hashlib.sha256(data).hexdigest()[:18]
    path=folder/(key+ext)
    row={k:v for k,v in candidate.items() if k!='urls'}
    row.update(path=str(path),url=url)
    if not path.is_file():
        with tempfile.NamedTemporaryFile(dir=folder,delete=False) as t:t.write(data)
        os.replace(t.name,path)
    tmp=folder/(uuid4().hex+'.tmp')
    tmp.write_text(json.dumps(row,ensure_ascii=False,indent=2))
    tmp.replace(path.with_suffix('.json'))
    return row

def buscar(folder,termo):
    cache=folder/'.busca'
    cache.mkdir(exist_ok=True,parents=True)
    import time
    for f in cache.iterdir():
        if f.is_file() and f.stat().st_mtime<time.time()-86400:f.unlink(missing_ok=True)
    def baixar(c):
        for url in c['urls']:
            try:return registrar(cache,c,obter(url,14000000),url)
            except (OSError,ValueError,Image.DecompressionBombError):continue
    lista=list(candidatos(pesquisar(termo)))[:6]
    with ThreadPoolExecutor(3) as pool:
        res=[r for r in pool.map(baixar,lista) if r]
    if lista and not res:raise ValueError('Não foi possível carregar as fotos do Commons. Tente novamente.')
    return res

def salvar(folder,p):
    p=p.resolve(strict=True)
    if p.parent not in (folder,folder/'.busca') or not re.fullmatch(r'[0-9a-f]{18}\.(jpg|png|webp)',p.name):
        raise ValueError('Selecione uma imagem do banco.')
    row=json.loads(p.with_suffix('.json').read_text())
    if row.get('license') not in LICENCAS:raise ValueError('Confira a licença da imagem.')
    return registrar(folder,row,p.read_bytes(),row['url'])

def listar(folder):
    rows=[]
    for f in sorted(folder.glob('*.json'),key=lambda p:p.stat().st_mtime,reverse=True):
        try:
            row=json.loads(f.read_text())
            p=Path(row['path']).resolve()
            if p.is_file() and p.parent==folder and p.stem==f.stem:rows.append(row)
        except (KeyError,ValueError,OSError):pass
    return rows
