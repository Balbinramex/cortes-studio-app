"""Reprises Panda Video com playlists VOD fMP4 públicas e áudio separado."""
import re, shutil, subprocess as sp
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
from motion import FF

ZONA=r'vz-[a-z0-9]{8}-[a-z0-9]{3}'
ID=r'[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}'
INVALIDO='Panda Video • Cole o link do player com o código do vídeo.'
FORMATO='Panda Video • Formato incompatível. Importe o MP4 original.'
BLOQUEIO='Panda Video • Gravação protegida ou indisponível. Use o MP4 autorizado.'
def identificar(url):
    u=urlsplit(url)
    m=re.fullmatch(r'(player|b)-('+ZONA+r')\.tv\.pandavideo\.com\.br',u.netloc.lower())
    if u.scheme!='https' or not m:return None
    v=''
    if m[1]=='player' and u.path.rstrip('/')=='/embed':
        valores=parse_qs(u.query,keep_blank_values=True).get('v',[])
        if len(valores)==1:v=valores[0].lower()
    if m[1]=='b' and re.fullmatch('/'+ID+r'/playlist\.m3u8',u.path):
        v=u.path.split('/')[1]
    if not re.fullmatch(ID,v):raise ValueError(INVALIDO)
    return m[2],v

def obter(url,check,intervalo=None):
    import requests
    from requests.adapters import HTTPAdapter
    # Só acessa os endereços reconstruídos do vídeo, sem redirects, cookies ou .netrc.
    with requests.Session() as client:
        client.trust_env=False
        client.proxies.update(requests.utils.get_environ_proxies(url))
        client.mount('https://',HTTPAdapter(max_retries=2))
        headers={'Accept-Encoding':'identity'}
        limite=4_000_000
        if intervalo:
            a,b=intervalo
            headers['Range']=f'bytes={a}-{b}'
            limite=b-a+1
        with client.get(url,headers=headers,stream=True,timeout=(12,40),allow_redirects=False) as r:
            if r.status_code in (401,403,404,410):raise ValueError(BLOQUEIO)
            if intervalo:
                if r.status_code!=206 or not r.headers.get('Content-Range','').startswith(f'bytes {a}-{b}/'):
                    raise ValueError('Panda Video • O servidor não confirmou o intervalo solicitado.')
            elif r.status_code!=200:raise ValueError('Panda Video • Confira o link e a conexão.')
            for parte in r.iter_content(256*1024):
                check()
                limite-=len(parte)
                if limite<0:raise ValueError(FORMATO)
                yield parte
            if intervalo and limite:raise ValueError('Panda Video • Transferência incompleta.')

def lista(url,check):
    s=b''.join(obter(url,check)).decode('utf-8-sig').replace('\r','')
    if '#EXT-X-KEY' in s or '#EXT-X-SESSION-KEY' in s:raise ValueError(BLOQUEIO)
    if not s.startswith('#EXTM3U'):raise ValueError(FORMATO)
    return s

def melhor(s):
    alturas=[int(h) for h in re.findall(r'^(\d{2,4})p/video\.m3u8$',s,re.M)
             if f'URI="{h}p/audio.m3u8"' in s and 120<=int(h)<=2160]
    if not alturas:raise ValueError(FORMATO)
    return str(max(alturas))+'p'

def faixas(s,url,inicio,fim):
    if '#EXT-X-ENDLIST' not in s:raise ValueError('Panda Video • Aguarde a publicação da reprise.')
    m=re.search(r'#EXT-X-MAP:URI="([^"]+)",BYTERANGE="(\d+)@0"',s)
    if not m or m[1]!=url or '#EXT-X-DISCONTINUITY' in s:raise ValueError(FORMATO)
    cab=int(m[2])
    t=0; anterior=cab; inicio_bytes=None
    partes=re.findall(r'#EXTINF:([\d.]+),\s+#EXT-X-BYTERANGE:(\d+)@(\d+)\s+(\S+)',s)
    if len(partes)!=s.count('#EXTINF:') or not 0<cab<1000000:raise ValueError(FORMATO)
    for dur,n,a,u in partes:
        dur,n,a=float(dur),int(n),int(a)
        if u!=url or a!=anterior or n<1 or not 0<dur<=120:raise ValueError(FORMATO)
        anterior=a+n
        if t+dur>inicio+.0001 and t<fim-.0001:
            if inicio_bytes is None:inicio_bytes=a; primeiro=t
            ultimo=a+n-1; final=t+dur
        t+=dur
    if inicio_bytes is None or t-inicio<9:raise ValueError('Panda Video • Confira o minuto inicial da reprise.')
    return cab,inicio_bytes,ultimo,primeiro,final,t

def baixar(url,pasta,inicio,minutos,log,check):
    try:import requests
    except ImportError:raise ValueError('Panda Video • Atualize as dependências pelo instalador.')
    zona,v=identificar(url)
    if not 0<=inicio<=1440 or not 0<=minutos<=1440:raise ValueError('Panda Video • Use minutos de 0 a 1440.')
    base=f'https://b-{zona}.tv.pandavideo.com.br/{v}/'
    log('Panda Video • Consultando a reprise')
    try:
        res=melhor(lista(base+'playlist.m3u8',check))
        total=0; fontes=[]
        t0=inicio*60; fim=t0+60*minutos if minutos else float('inf')
        for tipo in ('video','audio'):
            u=f'https://cdn.pandavideo.com/{zona}/{v}/{res}/{tipo}.m4s'
            s=lista(base+res+'/'+tipo+'.m3u8',check)
            c,a,b,t,f,d=faixas(s,u,t0,fim)
            if tipo=='video':t0,fim=t,f
            fontes.append((u,c,a,b,t,f,d,pasta/(tipo+'.mp4')))
            total+=c+b-a+1
        if abs(fontes[0][6]-fontes[1][6])>1:raise ValueError(FORMATO)
        if shutil.disk_usage(pasta).free<2*total+2_000_000_000:raise ValueError('Panda Video • Espaço insuficiente para esta reprise.')
        baixado=0; pct=-1
        for u,c,a,b,t,f,d,path in fontes:
            with path.open('wb') as arq:
                for lo,hi in ([(0,c-1)] if a!=c else [])+[(a if a!=c else 0,b)]:
                    for bloco in obter(u,check,(lo,hi)):
                        arq.write(bloco);baixado+=len(bloco)
                        if baixado*100//total>=pct+5 or baixado==total:
                            pct=baixado*100//total
                            log('Panda Video • Baixando',res,str(pct)+'%')
        check()
        log('Panda Video • Sincronizando áudio e vídeo')
        arq=pasta/('Panda-'+v+'.mp4')
        video,audio=fontes
        delta=video[4]-audio[4]
        dur=video[5]-video[4]
        sp.run([FF,'-nostdin','-v','error','-y','-i',video[-1],'-itsoffset',str(-delta),'-i',audio[-1],
                '-map','0:v:0','-map','1:a:0','-t',str(dur),'-c','copy','-movflags','+faststart',arq],
                timeout=900,check=True)
        tempos=sp.check_output(['ffprobe','-v','error','-show_entries','stream=duration','-of','csv=p=0',arq],timeout=25,text=True).splitlines()
        if len(tempos)!=2 or any(abs(float(x)-dur)>.35 for x in tempos):raise ValueError(FORMATO)
        for faixa in fontes:faixa[-1].unlink()
        return arq,round(video[4],3)
    except (requests.RequestException,TimeoutError) as e:
        raise ValueError('Panda Video • Falha de conexão. Tente novamente.') from e
    except sp.SubprocessError as e:raise ValueError(FORMATO) from e
