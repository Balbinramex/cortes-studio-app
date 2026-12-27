"""Painel local do Cortes Studio. O painel completo só escuta em loopback."""
import argparse, hashlib, hmac, importlib.util, ipaddress, json, os, re, secrets, shutil, socket, subprocess as sp
import sys, threading, time, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from curadoria import filas,ler,salvar,perfil_ativo
from montagem import nova,projeto,exportar,vicios
from estilos import Estilo
from motion import FF
from pagina import yt_path

MOTOR=Path(__file__).resolve().parent

def perfil(d):
    p={k:str(d.get(k,'')).strip() for k in ('nome','cor','estilo','fonte','logo','tema','tipo','tom','voz')}
    p['filtrar_voz']=d.get('filtrar_voz',bool(p['voz'])) is True
    if p['filtrar_voz'] and not p['voz']:raise ValueError('Adicione um áudio de referência ou desmarque o filtro de voz.')
    if not p['nome'] or len(p['nome'])>48:raise ValueError('Dê um nome curto ao perfil.')
    for k in ('grupo','audio','pulso','correcao','palavra','apoio','economico'):
        p[k]=d.get(k) is True
    for k in ('tamanho','altura','zoom','minimo','maximo','quantidade'):
        p[k]=int(d[k])
    if not 9<=p['minimo']<=p['maximo']<=65 or not 100<=p['zoom']<=160 or not 1<=p['quantidade']<=100:
        raise ValueError('Duração de 9 a 65 s, zoom de 100 a 160% e limite de 1 a 100 cortes.')
    p['fotos']=[str(x).strip() for x in d.get('fotos',[]) if str(x).strip()]
    if len(p['fotos'])>8:raise ValueError('Escolha até oito fotos.')
    for s in [*p['fotos'],p['logo'],p['fonte'],p['voz']]:
        if s and (not Path(s).is_absolute() or not Path(s).is_file()):raise ValueError('Confira o caminho local de '+Path(s).name)
    Estilo(p['estilo'],p['tamanho'],p['altura'],Path(p['fonte']) if p['fonte'] else None,p['cor'])
    return p

def espelhar(origem,destino):
    if not destino.is_dir():raise ValueError('A pasta sincronizada não está disponível.')
    for arquivo in origem.iterdir():
        if arquivo.name=='Texto.txt' or re.fullmatch(r'corte-\d+\.(mp4|srt|ass)',arquivo.name):
            if arquivo.is_symlink() or not arquivo.is_file():continue
            alvo=destino/'Cortes Studio'/origem.name/arquivo.name
            if alvo.resolve().is_relative_to(destino.resolve()) and (not alvo.exists() or arquivo.stat().st_mtime>alvo.stat().st_mtime):
                alvo.parent.mkdir(parents=True,exist_ok=True)
                tmp=alvo.with_name(secrets.token_hex(8)+'.tmp')
                shutil.copy2(arquivo,tmp)
                tmp.replace(alvo)

def diagnostico(raiz):
    import locutor
    dep={'FFmpeg':shutil.which(FF),'FFprobe':shutil.which('ffprobe'),'yt-dlp':shutil.which('yt-dlp'),'Deno':shutil.which('deno'),
         'Detector':Path(os.getenv('YUNET',str(raiz/'Modelos'/'face_detection_yunet_2023mar.onnx'))).is_file(),
         'Transcrição':importlib.util.find_spec('faster_whisper') if os.name=='nt' else shutil.which('whisper-cli') and (raiz/'work/CortesLive/rapido.bin').is_file(),
         'Voz opcional':locutor.caminho().is_file() and importlib.util.find_spec('kaldi_native_fbank'),
         'CapCut opcional':importlib.util.find_spec('pycapcut')}
    linhas=[k+(' ✓' if v else ' · ausente') for k,v in dep.items()]
    linhas+=['Disco livre %.1f GB'%(shutil.disk_usage(raiz).free/1e9),str(os.cpu_count())+' processadores lógicos']
    try:
        import psutil
        linhas.append('Memória disponível %.1f GB'%(psutil.virtual_memory().available/1e9))
    except ImportError:
        if sys.platform=='darwin':linhas.append('Memória física %.1f GB'%(int(sp.check_output(['sysctl','-n','hw.memsize']))/2**30))
    for host in ('www.youtube.com','api.github.com'):
        try:
            with socket.create_connection((host,443),timeout=4):linhas.append(host+' ✓')
        except OSError:linhas.append(host+' · conexão indisponível')
    return '\n'.join(linhas)

def verificar_canal(url):
    u=urlsplit(url)
    if u.scheme!='https' or u.hostname not in ('www.youtube.com','youtube.com','m.youtube.com','youtu.be') or u.username:
        raise ValueError('Use um link HTTPS do YouTube.')
    if re.fullmatch(r'/(?:@[^/]+|channel/[^/]+|c/[^/]+)/?',u.path):
        return 'https://www.youtube.com'+u.path.rstrip('/')+'/live'
    return url

def no_ar(url):
    cmd=[yt_path(),'--ignore-config','--no-playlist','--skip-download','--print','%(live_status)s|%(id)s','--',url]
    r=sp.run(cmd,text=True,stdin=sp.DEVNULL,capture_output=True,timeout=70)
    m=re.fullmatch(r'is_live\|([A-Za-z0-9_-]{11})',r.stdout.strip())
    return m[1] if m and not r.returncode else None

class Mesa:
    def __init__(self,raiz,extra=None):
        self.raiz=raiz.resolve()
        self.raiz.mkdir(parents=True,exist_ok=True,mode=0o700)
        self.arq=self.raiz/'Preferencias'/'perfis.json'
        self.extra=extra
        self.ultimo=time.monotonic()
        self.msg='Pronto'
        self.evento=''
        self.ocupado=threading.Lock()
        self.fim=threading.Event()
        self.parar=threading.Event()
        self.parar.set()
        self.movel=None
        self.itens={}
        self.iphone=None
        self.geracao=None
        self.sync=''
        self.lista()

    def lista(self):
        self.itens={i['id']:(b,i) for b,i in filas(self.raiz)}
        return [i for _,i in self.itens.values()]

    def infos(self):
        return dict(itens=self.lista(),cfg=ler(self.arq,{}),msg=self.msg,evento=self.evento,
                    monitorando=not self.parar.is_set(),sincronizacao=self.sync)

    def gravar(self,d):
        cfg=ler(self.arq,{'perfis':{}})
        if 'perfil' in d:
            p=perfil(d['perfil'])
            cfg.setdefault('perfis',{})[p['nome']]=p
            cfg['ativo']=p['nome']
        if 'ativo' in d:
            if d['ativo'] and d['ativo'] not in cfg.get('perfis',{}):raise ValueError('Perfil não encontrado.')
            cfg['ativo']=d['ativo']
        if 'excluir' in d:
            cfg.get('perfis',{}).pop(d['excluir'],None)
            if cfg.get('ativo')==d['excluir']:cfg['ativo']=''
        if 'drive' in d:
            if self.extra:raise ValueError('Sincronização indisponível neste painel.')
            pasta=d['drive'].strip()
            if pasta and (not Path(pasta).is_absolute() or not Path(pasta).is_dir()):raise ValueError('Selecione uma pasta sincronizada existente.')
            cfg['drive']=pasta
        salvar(self.arq,cfg)
        return 'Preferências salvas neste computador.'

    def revisao(self,id_,status,post=None):
        base,m=self.itens[id_]
        if status not in (0,1,2):raise ValueError('Etapa inválida.')
        txt=m['post'] if post is None else post[:6000]
        if status==1:
            from windows import aprovar
            aprovar(self.raiz,base,txt)
        salvar(base.with_suffix('.review.json'),{'stage':status,'copy':txt})
        if self.extra:self.extra.decisao(m,status)
        return 'Aprovado' if status==1 else 'Revisão salva'

    def monitorar(self,canais,palavras=''):
        vistos=set()
        while not self.parar.is_set():
            for url in canais:
                if self.parar.is_set():return
                try:
                    self.evento='Verificando transmissão…'
                    id_=no_ar(url)
                    if not id_ or id_ in vistos:continue
                    link='https://www.youtube.com/watch?v='+id_
                    if os.name=='nt':
                        from windows import detector
                        inicio=[sys.executable,'-X','utf8','-u',str(MOTOR/'live.py')]
                        os.environ['YUNET']=str(detector(self.raiz))
                    else:
                        inicio=['/bin/bash',str(MOTOR/'Iniciar.command')]
                    cmd=inicio+[link,'--saida',str(self.raiz/'Meus Cortes'),'--rotulo','Live • '+id_]
                    if palavras:cmd.append('--palavras='+palavras)
                    self.evento='Live detectada. Captura em andamento.'
                    with sp.Popen(cmd,env=dict(os.environ,CORTES_STOP_STDIN='1'),stdin=sp.PIPE,stdout=sp.DEVNULL,stderr=sp.DEVNULL) as proc:
                        while proc.poll() is None:
                            if self.parar.wait(1):
                                proc.stdin.write(b'parar\n');proc.stdin.flush()
                                break
                        if proc.wait()==0: vistos.add(id_)
                        else: self.evento='Falha na captura. Vou verificar de novo.'
                except (OSError,ValueError,sp.SubprocessError,SystemExit):
                    self.evento='Consulta indisponível. Vou tentar novamente.'
            if self.evento.startswith('Verificando') or self.evento.startswith('Live detectada'): self.evento='Aguardando uma live pública.'
            self.parar.wait(120)

    def compartilhar(self,id_):
        if self.extra:raise ValueError('Disponível apenas na fila comum.')
        if self.movel:self.movel.shutdown();self.movel.server_close()
        with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as s:
            s.connect(('192.0.2.1',80))
            ip=s.getsockname()[0]
        if not ipaddress.ip_address(ip).is_private or ip.startswith('127.'):raise ValueError('Use uma rede privada.')
        servidor=servidor_web(self,ip,id_)
        self.movel=servidor
        threading.Thread(target=servidor.serve_forever,daemon=True).start()
        return 'http://'+servidor.endereco+'/'+servidor.chave+'/'

    def agir(self,d):
        op=d['acao']
        m=self
        if op in ('iphone','desligar_iphone','status_iphone'):
            from telefone import controlar
            return controlar(m,op)
        if op in ('cinema','broll','linhas','corrigir','salvar_post','visual','previa'):
            from corrigir import linhas,corrigir,preferencias,previa
            if d.get('id') not in m.itens:raise ValueError('Selecione um corte da fila.')
            base,item=m.itens[d['id']]
            if op in ('cinema','broll'):
                from cinema import sugerir_broll,gerar_pacote_cinema
                if op=='broll':return sugerir_broll(base)
                return gerar_pacote_cinema(m.raiz,base,d.get('estilo'))
            if op=='linhas':return linhas(base)
            if op=='visual':return preferencias(m.raiz,base)
            if op=='previa':return previa(m.raiz,base,d)
            if op=='salvar_post':
                if not isinstance(d.get('post'),str) or len(d['post'])>6000:raise ValueError('Escreva até 6.000 caracteres.')
                m.lista()
                item=m.itens[d['id']][1]
                if d.get('antes')!=item['post']:raise ValueError('Este post mudou em outro aparelho. Copie o rascunho e reabra o corte.')
                m.revisao(d['id'],item['etapa'],d['post'])
                return 'Texto do post salvo.'
            m.lista()
            base,item=m.itens[d['id']]
            novo=corrigir(m.raiz,base,item,d.get('alteracoes',{}),d.get('aparencia'))
            m.lista()
            if novo in m.itens and d.get('arquivarAnterior') is True and d['id'] in m.itens and m.itens[d['id']][1]['etapa']==0:
                m.revisao(d['id'],2)
            return novo
        if op=='estado':
            p=self.geracao
            if p is None:return 'Pronto'
            if p.poll() is None:return 'Em processamento'
            return 'Confira a fila.' if not p.returncode else 'Falha. Confira o registro no Mac.'
        if op=='gerar':
            from panda import identificar
            from acesso_youtube import verificar_canal as youtube
            from palavras import preparar
            if self.geracao and self.geracao.poll() is None:raise ValueError('Aguarde a geração anterior.')
            url=d['fonte']
            if identificar(url):
                ini,dur=int(d.get('inicio') or 0),int(d.get('duracao') or 0)
                if not 0<=ini<=1440 or not 0<=dur<=1440:raise ValueError('Confira os minutos da reprise.')
                opts=['--panda-inicio',str(ini),'--panda-minutos',str(dur)]
            else:
                url=youtube(url)
                dur=int(d['minutos'])
                if not 1<=dur<=180:raise ValueError('Use de 1 a 180 minutos.')
                opts=['--reprise',str(dur)]
            termos=d.get('palavras','')
            if preparar(termos):opts.append('--palavras='+termos)
            cmd=['/bin/bash',str(MOTOR/'Iniciar.command'),url,'--saida',str(self.raiz/'Meus Cortes'),*opts]
            with (self.raiz/'reprise.log').open('w') as f:
                self.geracao=sp.Popen(cmd,stdin=sp.DEVNULL,stdout=f,stderr=sp.STDOUT)
            return 'Em processamento'
        if op=='preferencias':return self.gravar(d)
        if op=='modelo' and not self.extra:
            from locutor import instalar
            return instalar()
        if op=='diagnostico':return diagnostico(self.raiz)
        if op=='parar':
            self.parar.set();self.evento='Monitoramento desligado.'
            return self.evento
        if op=='iniciar':
            urls=list(dict.fromkeys(verificar_canal(x.strip()) for x in d['canais'].splitlines() if x.strip()))
            if not 1<=len(urls)<=10:raise ValueError('Informe de 1 a 10 canais.')
            if not self.parar.is_set() or getattr(self,'worker',None) and self.worker.is_alive():
                raise ValueError('Aguarde o monitor anterior encerrar.')
            from palavras import preparar
            termos=d.get('palavras','').strip()
            preparar(termos)
            self.parar.clear()
            self.worker=threading.Thread(target=self.monitorar,args=(urls,termos),daemon=True)
            self.worker.start()
            return 'Monitorando enquanto o painel estiver aberto.'
        if op=='multicam':
            from locutor import multicamera
            cams=[Path(d[k]) for k in ('a','b')]
            if not all(x.is_file() and x.is_absolute() for x in cams):raise ValueError('Escolha duas gravações locais.')
            dest=self.raiz/'Multicamera'/(secrets.token_hex(5)+'.mp4')
            dest.parent.mkdir(exist_ok=True)
            n=multicamera(*cams,dest)
            return str(n)+' alternâncias. Abra em Vídeos\n'+str(dest)
        if op=='fechar':
            self.parar.set();self.fim.set()
            return 'Painel encerrado.'
        if op=='revogar':
            if self.movel:self.movel.shutdown();self.movel.server_close();self.movel=None
            return 'Link encerrado.'
        if self.extra and op=='privado':return self.extra.acao(d,self)
        id_=d['id']
        base,m=self.itens[id_]
        if op=='legenda':
            from redacao import do_corte
            return do_corte(ler(base.with_suffix('.meta.json')),self.raiz)
        if op=='palavras':
            w=ler(base.with_suffix('.json'))
            if not w:raise ValueError('Transcrição por palavra indisponível para este vídeo.')
            return dict(words=w,vicios=vicios(w))
        if op=='revisar':return self.revisao(id_,d['etapa'],d.get('post'))
        if op=='celular':return self.compartilhar(id_)
        if op=='editar':
            if not d['indices']:raise ValueError('Marque as palavras a retirar.')
            nova(self.raiz,base,d['indices'],perfil_ativo(self.raiz))
            return 'Nova versão na fila.'
        if op=='exportar_celular':
            from mp4_entrega import exportar_celular
            return exportar_celular(self.raiz,base,m)
        if op=='exportar':return 'Arquivo salvo em '+str(exportar(self.raiz,base,d['formato']))
        if op=='projeto':return projeto(self.raiz,base)
        raise ValueError('Ação desconhecida.')

    def fundo(self):
        while not self.fim.wait(5):
            if self.movel and time.monotonic()>self.movel.vence:
                self.movel.shutdown();self.movel.server_close();self.movel=None
            if time.monotonic()-self.ultimo>300 and not self.ocupado.locked():
                self.parar.set()
                self.fim.set()
                break
            drive=ler(self.arq,{}).get('drive')
            if drive and not self.extra:
                try:
                    for _,m in list(self.itens.values()):
                        pasta=self.raiz/'Aprovados'/m['id']
                        if m['etapa']==1 and pasta.exists():espelhar(pasta,Path(drive))
                    self.sync='Pasta local sincronizada.'
                except (OSError,ValueError):self.sync='Confira a pasta do Drive.'
            else:self.sync=''

class Pagina(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def responder(self,dados,tipo='application/json; charset=utf-8',codigo=200,extra=None):
        self.send_response(codigo)
        self.send_header('Content-Type',tipo)
        self.send_header('Content-Length',str(len(dados)))
        self.send_header('Cache-Control','no-store')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Security-Policy',"default-src 'self'; img-src 'self' data:; script-src 'self' 'unsafe-inline'; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; object-src 'none'")
        for k,v in (extra or {}).items():self.send_header(k,v)
        self.end_headers()
        self.wfile.write(dados)

    def rota(self):
        s=self.server
        if (self.headers.get('Host')!=s.endereco or time.monotonic()>s.vence
                or not self.path.startswith('/'+s.chave+'/')):return None
        return self.path[len(s.chave)+2:]

    def do_GET(self):
        s=self.server
        m=s.mesa
        r=self.rota()
        if r is None:return self.send_error(404)
        if not s.alvo:m.ultimo=time.monotonic()
        if r=='Cortes-Studio.svg':
            return self.responder((MOTOR/r).read_bytes(),'image/svg+xml')
        if r=='':
            if s.alvo:
                html=CELULAR
            else:
                html=(MOTOR/'painel.html').read_text(encoding='utf8').replace('<!--extensao-->',m.extra.html if m.extra else '')
            return self.responder(html.encode(),'text/html; charset=utf-8')
        if r=='estado' and not s.alvo:return self.responder(json.dumps(m.infos()).encode())
        if r.startswith(('video/','capa/')):
            from urllib.parse import unquote
            chave=unquote(r.split('/',1)[1])
            if s.alvo and chave!='atual':return self.send_error(404)
            item=m.itens.get(s.alvo or chave)
            if not item:return self.send_error(404)
            base=item[0]
            if r.startswith('capa/'):return self.responder(base.with_suffix('.jpg').read_bytes(),'image/jpeg')
            return self.video(base.with_suffix('.mp4'))
        self.send_error(404)

    def video(self,p):
        tamanho=p.stat().st_size
        inicio,fim=0,tamanho-1
        parte=re.fullmatch(r'bytes=(\d+)-(\d*)',self.headers.get('Range',''))
        if parte:inicio=int(parte[1]);fim=min(fim,int(parte[2] or fim))
        if inicio>fim:return self.send_error(416)
        self.send_response(206 if parte else 200)
        self.send_header('Content-Type','video/mp4')
        self.send_header('Cache-Control','no-store')
        self.send_header('Accept-Ranges','bytes')
        if parte:self.send_header('Content-Range',f'bytes {inicio}-{fim}/{tamanho}')
        self.send_header('Content-Length',str(fim-inicio+1))
        self.end_headers()
        with p.open('rb') as f:
            f.seek(inicio)
            try:
                while inicio<=fim:
                    b=f.read(min(262144,fim-inicio+1))
                    if not b:break
                    self.wfile.write(b);inicio+=len(b)
            except (BrokenPipeError,ConnectionResetError):pass

    def do_POST(self):
        s=self.server;m=s.mesa
        if (self.rota()!='acao' or self.headers.get('Origin')!='http://'+s.endereco or
            self.headers.get('Content-Type')!='application/json' or
            not re.fullmatch(r'[1-9][0-9]{0,4}',self.headers.get('Content-Length',''))):
            return self.send_error(403)
        if not m.ocupado.acquire(False):return self.responder(b'{"erro":"Aguarde a tarefa anterior."}')
        try:
            d=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            if s.alvo:
                if d.get('acao')!='aprovar' or time.monotonic()>s.vence:return self.send_error(403)
                valor=m.revisao(s.alvo,1);s.vence=0
            else:
                m.ultimo=time.monotonic()
                if d.get('acao')=='mcp':
                    if s.server_address[0]!='127.0.0.1':return self.send_error(403)
                    from ponte_mcp import acao
                    valor=acao(m,d)
                else:valor=m.agir(d)
            self.responder(json.dumps({'valor':valor}).encode())
        except Exception as e:
            msg=str(e) if isinstance(e,ValueError) else 'Não foi possível concluir. Confira os arquivos, o espaço e as dependências.'
            self.responder(json.dumps({'erro':msg}).encode())
        finally:m.ocupado.release()

CELULAR="""<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<style>body{background:#14161a;color:white;font:17px system-ui;text-align:center}video{height:65vh;max-width:96%}button{background:#ff7646;border:0;padding:16px;border-radius:12px;font-size:18px}</style>
<link rel="icon" href="Cortes-Studio.svg"><h2><img width="36" height="36" style="vertical-align:middle" src="Cortes-Studio.svg" alt=""> Revisar corte</h2><video src="video/atual" controls playsinline></video><p>Confira a voz e as legendas antes de aprovar.</p>
<button onclick="aprovar(this)">Aprovar este corte</button><script>async function aprovar(b){let r=await fetch('acao',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({acao:'aprovar'})});b.textContent=r.ok&&(await r.json()).valor?'Aprovado':'Confira o link no computador';b.disabled=true}</script>"""

def servidor_web(m,ip='127.0.0.1',alvo=None):
    s=ThreadingHTTPServer((ip,0),Pagina)
    s.chave=secrets.token_urlsafe(24)
    s.mesa=m;s.alvo=alvo;s.vence=time.monotonic()+600 if alvo else float('inf')
    s.endereco=ip+':'+str(s.server_port)
    return s

def abrir(raiz,extra=None):
    m=Mesa(raiz,extra)
    srv=servidor_web(m)
    threading.Thread(target=m.fundo,daemon=True).start()
    threading.Thread(target=srv.serve_forever,daemon=True).start()
    webbrowser.open('http://'+srv.endereco+'/'+srv.chave+'/')
    m.fim.wait()
    m.parar.set()
    if m.iphone:m.iphone.encerrar()
    if m.movel:m.movel.shutdown()
    if hasattr(m,'worker'):m.worker.join()
    srv.shutdown()

if __name__=='__main__':
    abrir(Path(sys.argv[1]))
