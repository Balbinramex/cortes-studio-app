"""Controle opcional na rede privada. Sem acesso ao acervo, perfis ou arquivos do Mac."""
import ipaddress, json, re, secrets, subprocess, threading, time
from pathlib import Path
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from http.cookies import SimpleCookie
from painel import Pagina
from panda import identificar
from acesso_youtube import verificar_canal

PASTA=Path(__file__).resolve().parent
PORTA=49182

def rede():
    for interface in ('en0','en1','en2','en3','en4','en5'):
        r=subprocess.run(['/sbin/ifconfig',interface],text=True,capture_output=True,timeout=3)
        m=re.search(r'\binet (\S+) netmask 0x([a-f0-9]+)',r.stdout)
        if not m:continue
        ip=ipaddress.ip_address(m[1])
        if not any(ip in ipaddress.ip_network(n) for n in ('10.0.0.0/8','192.168.0.0/16','172.16.0.0/12')):continue
        prefixo=int(m[2],16).bit_count()
        return str(ip),ipaddress.ip_network(f'{ip}/{prefixo}',strict=False)
    raise ValueError('Conecte o Mac a uma rede Wi-Fi privada.')

def nome():
    host=subprocess.check_output(['/usr/sbin/scutil','--get','LocalHostName'],text=True,timeout=4).strip()
    if not re.fullmatch('[a-zA-Z0-9-]+',host):raise ValueError('Confira o nome local do Mac.')
    return host.lower()+'.local'

def controlar(m,op):
    import sys
    if sys.platform!='darwin':raise ValueError('A conexão por código requer macOS. No Windows, use Revisar no celular na fila.')
    atual=m.iphone
    if atual and (atual.vence<=time.monotonic() or op!='status_iphone'):
        atual.encerrar()
        m.iphone=atual=None
    if op=='iphone':
        ip,subrede=rede()
        try:atual=Servidor(m,ip,subrede,nome(),PORTA)
        except OSError as e:raise ValueError('Não foi possível abrir a porta do iPhone. Confira a rede e outras janelas do app.') from e
        m.iphone=atual
        atual.iniciar()
    if not atual:return {'ativo':False}
    return dict(ativo=True,url='http://'+atual.host+'/',direto='http://'+atual.endereco+'/',
                pin=atual.pin if atual.prazo>time.monotonic() else '',pareado=bool(atual.cliente))

class Servidor(ThreadingHTTPServer):
    def __init__(self,m,ip,subrede,host,porta):
        super().__init__((ip,porta),Celular)
        self.rede=subrede
        self.mesa=m
        self.host=f'{host}:{self.server_port}'
        self.endereco=f'{ip}:{self.server_port}'
        self.cliente=None
        self.pin=f'{secrets.randbelow(100000000):08}'
        self.chave=secrets.token_urlsafe(32)
        self.prazo=time.monotonic()+300
        self.vence=time.monotonic()+8*3600
        self.tentativas=0
        self.lock=threading.Lock()
        self.timer=threading.Timer(300,self.expirar)
        self.timer.daemon=True
    def iniciar(self):
        threading.Thread(target=self.serve_forever,daemon=True).start()
        self.timer.start()
    def expirar(self):
        if not self.cliente or time.monotonic()>=self.vence:self.encerrar()
    def encerrar(self):
        self.vence=0
        self.timer.cancel()
        self.shutdown()
        self.server_close()
    def verify_request(self,request,addr):
        request.settimeout(20)
        return ipaddress.ip_address(addr[0]) in self.rede and time.monotonic()<self.vence

class Celular(BaseHTTPRequestHandler):
    log_message=Pagina.log_message
    responder=Pagina.responder
    def valido(self):
        s=self.server
        return self.headers.get('Host','').lower() in (s.host,s.endereco) and time.monotonic()<s.vence
    def autenticado(self):
        s=self.server
        cookie=SimpleCookie()
        try:cookie.load(self.headers.get('Cookie',''))
        except Exception:return False
        return self.client_address[0]==s.cliente and 'cs' in cookie and secrets.compare_digest(cookie['cs'].value.encode(),s.chave.encode())
    def do_GET(self):
        if not self.valido():return self.send_error(403)
        if self.path=='/':return self.responder((PASTA/'telefone.html').read_bytes(),'text/html; charset=utf-8')
        if self.path=='/icone.png':return self.responder((PASTA/'Cortes-Studio.svg').read_bytes(),'image/svg+xml')
        if not self.autenticado():return self.send_error(401)
        r=re.fullmatch(r'/(video|capa)/([A-Za-z0-9_-]+)',self.path)
        if not r:return self.send_error(404)
        item=self.server.mesa.itens.get(r[2])
        if not item:return self.send_error(404)
        arq=item[0].with_suffix('.jpg' if r[1]=='capa' else '.mp4')
        if not arq.is_file() or arq.is_symlink():return self.send_error(404)
        if r[1]=='capa':return self.responder(arq.read_bytes(),'image/jpeg')
        return Pagina.video(self,arq)
    def end_headers(self):
        self.send_header('Cross-Origin-Resource-Policy','same-origin')
        super().end_headers()
    def do_POST(self):
        s=self.server
        if (not self.valido() or self.path!='/acao'
            or self.headers.get('Origin','').lower()!='http://'+self.headers['Host'].lower()
            or self.headers.get('Content-Type')!='application/json'
            or not re.fullmatch('[1-9][0-9]{0,4}',self.headers.get('Content-Length',''))):
            return self.send_error(403)
        try:
            d=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            if not isinstance(d,dict):raise ValueError()
        except (ValueError,RecursionError):return self.send_error(400)
        if d.get('op')=='entrar':
            with s.lock:
                if s.cliente or time.monotonic()>=s.prazo or s.tentativas>=5:return self.send_error(403)
                s.tentativas+=1
                if not secrets.compare_digest(str(d.get('pin','')).encode(),s.pin.encode()):return self.send_error(403)
                if s.vence<=time.monotonic():return self.send_error(403)
                s.cliente=self.client_address[0]
                s.pin=''
                s.timer.cancel()
                s.timer=threading.Timer(max(0,s.vence-time.monotonic()),s.encerrar)
                s.timer.daemon=True
                s.timer.start()
                return self.responder(b'{}',extra={'Set-Cookie':f'cs={s.chave}; Path=/; Max-Age=28800; HttpOnly; SameSite=Strict'})
        if not self.autenticado():return self.send_error(401)
        m=s.mesa
        if not m.ocupado.acquire(False):return self.responder(b'{"erro":"Aguarde a tarefa anterior."}')
        try:
            valor=self.acao(m,d)
            m.ultimo=time.monotonic()
            self.responder(json.dumps({'valor':valor}).encode())
        except ValueError as exc:self.responder(json.dumps({'erro':str(exc)[:200]}).encode())
        except Exception:self.responder(b'{"erro":"Confira a tarefa no Mac."}')
        finally:m.ocupado.release()
    def acao(self,m,d):
        op=d.get('op')
        def executar(dados):
            return m.extra.acao(dados,m) if m.extra else m.agir(dict(dados,acao=dados['op']))
        if op=='listar':
            itens=[{k:x[k] for k in ('id','titulo','tempo','etapa','limpa')} for x in m.lista()]
            estado=executar({'op':'estado'})
            return dict(itens=itens,estado=estado)
        if op=='gerar':
            url=str(d.get('fonte','')).strip()
            if len(url)>2000 or not (identificar(url) or '/watch?v=' in verificar_canal(url)):
                raise ValueError('Informe uma reprise do Panda Video ou YouTube.')
            return executar(dict(op='gerar',fonte=url,palavras=str(d.get('palavras','')),rapido=True,
                inicio=d.get('inicio') or 0,duracao=d.get('duracao') or 0,minutos=d.get('duracao') or 20))
        item=m.itens.get(d.get('id'))
        if not item:raise ValueError('Atualize a fila.')
        if op=='abrir':return dict(post=item[1]['post'],fala=item[1]['fala'])
        if op in ('linhas','salvar_post','corrigir','visual','previa'):
            return executar({k:d[k] for k in ('id','op','post','antes','alteracoes','aparencia','indice') if k in d})
        raise ValueError('Ação indisponível no iPhone.')
