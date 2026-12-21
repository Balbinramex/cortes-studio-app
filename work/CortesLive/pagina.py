"""Resolve uma página ao vivo sem gravar os endereços temporários ou credenciais."""
import json, subprocess as sp, shutil, os, time
from dataclasses import dataclass
from urllib.parse import urlsplit
from pathlib import Path

class FalhaTemporaria(Exception):
    pass

class Encerrada(Exception):
    pass

@dataclass(frozen=True)
class Fonte:
    url: str
    hls: bool=False
    agente: str=''
    qualidade: str=''

    def entrada(self):
        flags=[]
        if self.url.startswith(('https://','http://')):
            flags=['-rw_timeout','15000000','-reconnect','1','-reconnect_streamed','1',
                   '-reconnect_on_network_error','1','-reconnect_on_http_error','429,5xx',
                   '-reconnect_delay_max','5','-reconnect_max_retries','3']
            if self.agente: flags+=['-user_agent',self.agente]
            if self.hls:
                flags+=['-live_start_index','-2','-seg_max_retry','2','-m3u8_hold_counters','8']
        return flags+['-i',self.url]

def pagina(url):
    u=urlsplit(url)
    return u.scheme in ('http','https') and not u.path.lower().endswith(('.m3u8','.ts','.mp4','.mkv','.mov'))

def yt_path():
    yt=shutil.which('yt-dlp') or next((str(p) for p in Path('/Library/Frameworks/Python.framework/Versions').glob('*/bin/yt-dlp') if os.access(p,os.X_OK)),None)
    if not yt: raise SystemExit('Instale yt-dlp para abrir uma página de live.')
    return yt

def escolher(info):
    status=info.get('live_status')
    if status in ('was_live','post_live'): raise Encerrada('A live terminou.')
    if status=='is_upcoming': raise SystemExit('A transmissão está agendada. Tente novamente quando começar.')
    if status!='is_live' and info.get('is_live') is not True:
        raise SystemExit('Este vídeo não está ao vivo. Selecione Do início nos ajustes para importar a gravação.')
    candidatas=[]
    for f in info.get('formats') or [info]:
        url=f.get('url','')
        h=f.get('height') or 0
        v=f.get('vcodec') or ''
        a=f.get('acodec') or ''
        if f.get('has_drm') or not url.startswith(('https://','http://')): continue
        if not 0<h<=1080 or v=='none' or a=='none': continue
        hls=(f.get('protocol') or '').startswith('m3u8') or urlsplit(url).path.endswith('.m3u8')
        if not hls: continue
        if not (v.startswith(('avc','h264')) and a.startswith(('mp4a','aac'))): continue
        ua=(f.get('http_headers') or info.get('http_headers') or {}).get('User-Agent','')
        if not isinstance(ua,str) or not ua.isascii() or not ua.isprintable(): ua=''
        rank=(h,f.get('fps') or 0,f.get('tbr') or 0)
        candidatas.append((rank,Fonte(url,True,ua,f'{h}p • HLS • H.264 + AAC')))
    if not candidatas:
        raise SystemExit('Nenhuma faixa HLS combinada H.264 e AAC até 1080p disponível. Confira a fonte.')
    return max(candidatas,key=lambda x:x[0])[1]

def resolver(url):
    if not pagina(url):
        return Fonte(url,urlsplit(url).path.lower().endswith('.m3u8'))
    cmd=[yt_path(),'--ignore-config','--no-playlist','--no-live-from-start','--no-mark-watched',
         '--socket-timeout','10','--retries','1','--extractor-retries','1','--ignore-no-formats-error',
         '--dump-single-json','--',url]
    try: r=sp.run(cmd,capture_output=True,text=True,timeout=50,stdin=sp.DEVNULL)
    except sp.TimeoutExpired: raise FalhaTemporaria('Tempo de consulta esgotado.') from None
    if r.returncode:
        err=r.stderr.lower()
        if any(x in err for x in ('resolve','getaddrinfo','nodename','timed out','network is unreachable','http error 5','connection reset')):
            raise FalhaTemporaria('Falha de rede ao consultar a página da live.')
        if 'live event will begin' in err or 'premieres in' in err: raise SystemExit('Transmissão ainda agendada.')
        if 'private video' in err or 'sign in' in err: raise SystemExit('A plataforma exige acesso autenticado. Nenhum cookie foi lido.')
        raise SystemExit('O yt-dlp não conseguiu abrir esta página pública.')
    try: info=json.loads(r.stdout)
    except ValueError: raise FalhaTemporaria('Resposta inválida ao consultar a live.') from None
    return escolher(info)

def acompanhar(url,rodar,log,esperar=time.sleep):
    """Um novo contexto a cada reconexão. Evita criar uma frase sobre uma lacuna."""
    web=pagina(url)
    for tentativa in range(4):
        if tentativa:
            atraso=(2,5,10)[tentativa-1]
            log('Nova consulta em',atraso,'s. Tentativa',tentativa,'de 3.')
            esperar(atraso)
        try:
            fonte=resolver(url)
        except Encerrada as e:
            if not tentativa: raise SystemExit(str(e))
            log(str(e));return
        except FalhaTemporaria as e:
            log(str(e));continue
        if fonte.qualidade: log('Formato selecionado',fonte.qualidade)
        ok=rodar(fonte,tentativa)
        if not web:
            if not ok: raise SystemExit('Captura interrompida. Confira a fonte e os codecs.')
            return
        if ok and tentativa==3:
            log('O fluxo terminou. Limite de novas consultas atingido.');return
        log('Fluxo encerrado. Verificando se ainda está ao vivo.' if ok else 'Captura interrompida.')
    raise SystemExit('Não foi possível recuperar a transmissão após três novas consultas.')
