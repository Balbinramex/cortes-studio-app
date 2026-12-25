"""Motor de cortes para macOS e Windows. Veja os requisitos no README."""
import argparse, json, subprocess as sp, shutil, tempfile, time, re, csv, os
from pathlib import Path
from motion import render, FF
from estilos import Estilo, PRESETS
from editorial import indexar, texto
from concurrent.futures import ThreadPoolExecutor
import signal
import threading
from functools import lru_cache

@lru_cache(maxsize=1)
def carregar_whisper_cpu():
    from faster_whisper import WhisperModel
    print('Preparando o Whisper local. O primeiro uso baixa o modelo base.',flush=True)
    return WhisperModel('base',device='cpu',compute_type='int8',cpu_threads=min(4,os.cpu_count() or 1))

def transcrever_cpu(voz,inicio):
    segmentos,_=carregar_whisper_cpu().transcribe(str(voz),language='pt',word_timestamps=True,
                                                  beam_size=1,condition_on_previous_text=False)
    return limpar_erros([[round(inicio+w.start,3),round(inicio+w.end,3),w.word.strip()]
                         for seg in segmentos for w in (seg.words or []) if w.word.strip()])

def usar_cpu():
    return os.name=='nt' or os.getenv('CORTES_ASR')=='faster-whisper'

from pagina import acompanhar

def join(parts):
    return 'concat:'+'|'.join(p[0] for p in parts)

def listen(folder,parts,start,model,file=None,limit=None):
    if file:
        sp.run([FF,'-nostdin','-loglevel','error','-y','-ss',str(start),'-i',str(file),'-t',str(limit),
                '-vn','-ac','1','-ar','16000','voz.wav'],cwd=folder,check=True)
    else:
        base=parts[0][1]
        limites=['-filter_threads','1','-threads:a','1'] if os.getenv('CORTES_ECO') else []
        sp.run([FF,'-nostdin','-loglevel','error','-y',*limites,'-i',join(parts),'-ss',str(start-base),
            '-vn','-ac','1','-ar','16000','voz.wav'],cwd=folder,check=True)
    if usar_cpu():
        return transcrever_cpu(folder/'voz.wav',start)
    leve=Path(model).name=='base-q5_1.bin'
    cmd=['whisper-cli','-t','3' if leve else '5','-bs','1','-bo','1','-l','pt','-ml','1','-sow','-ojf','-m',str(model),'-of','asr','-f','voz.wav']
    with (folder/'asr.log').open('w') as log:
        if not leve and not os.environ.get('CORTES_CPU'):
            result=sp.run(cmd,cwd=folder,stdout=log,stderr=log)
            if result.returncode!=0:
                print('Aceleração indisponível. Transcrevendo pela CPU.',flush=True)
                os.environ['CORTES_CPU']='1'
        if leve or os.environ.get('CORTES_CPU'):
            sp.run(cmd+['-ng'],cwd=folder,stdout=log,stderr=log,check=True)
    out=[]
    for row in json.loads((folder/'asr.json').read_text())['transcription']:
        s=row['text'].strip()
        if not s or s.startswith('[') or not re.search(r'\w',s): continue
        a,b=(start+row['offsets'][k]/1000 for k in ('from','to'))
        out.append([round(a,3),round(b,3),s])
    return limpar_erros(out)

def limpar_erros(w):
    # Um bloco de palavras praticamente simultâneas no fim do áudio costuma
    # ser texto sem suporte. Não emendar os dois lados de uma falha destas.
    for i in range(6,len(w)):
        if w[i][0]-w[i-6][0]<.22:
            j=i-6
            while j>0 and not w[j-1][2].endswith(('.','?','!')):j-=1
            return w[:j]
    return w

def merge(old,new,boundary):
    left=[x for x in old if x[0]<boundary]
    right=[x for x in new if x[0]>=boundary]
    for count in range(min(5,len(left),len(right)),0,-1):
        if left[-count][0]+.65<right[0][0]: continue
        def norm(seq):
            return [x[2].strip('.,!?').lower() for x in seq]
        if norm(left[-count:])==norm(right[:count]) and left[-1][1]>right[0][0]:
            left=left[:-count]
            break
    return left+right

def choose(w,now,editor):
    # Candidatos contíguos. Nunca montar falas com palavras de trechos diferentes.
    if len(w)<24: return
    options=[]
    for i,(a,_,s) in enumerate(w):
        if i and not w[i-1][2].endswith(('.','?','!')) and a-w[i-1][1]<.85: continue
        if re.match(r'^(e|aí|então|mas|porque|isso|que|só|né|ou)\b',s,re.I): continue
        for j in range(i+20,len(w)):
            b=w[j][1]
            if b-a>65: break
            if b-a<17 or b>now-1.0 or not w[j][2].endswith(('.','!')): continue
            if j+1<len(w) and w[j+1][0]-b<.23: continue
            phrase=' '.join(x[2] for x in w[i:j+1])
            if re.search(r'\b(chat|curte|compartilha|boa noite|microfone|som tá|se inscreve)\b',phrase,re.I): continue
            if len(set(phrase.lower().split()))<.38*(j-i): continue
            hook=bool(re.match('^(o que|qual|como|você|sabe|por que|quando|quem|imagina|existe)\\b',phrase,re.I) or '?' in phrase[:110])
            score=4*hook+2*('?' in phrase)+min(1.5,(w[j+1][0] if j+1<len(w) else now)-b)-abs(35-b+a)/15
            options.append((score,i,j))
    if not options: return
    if editor=='apple':
        helper=os.environ.get('EDITOR_APPLE')
        if helper:
            candidates=sorted(options,reverse=True)[:4]
            payload='\n'.join(f'Opção {n} — '+texto(w[i:j+1]) for n,(_,i,j) in enumerate(candidates))
            try:
                result=sp.run([helper],input=payload,capture_output=True,text=True,timeout=18,check=True)
                lines=[x.strip() for x in result.stdout.splitlines() if x.strip()]
                k=int(lines[0].strip(' .'))
                if k==-1: return
                if 0<=k<len(candidates) and len(lines)>=3:
                    _,i,j=candidates[k]
                    blocos=[x.strip() for x in lines[2].split('|') if x.strip()]
                    if len(blocos)==3 and len(lines[2])<=580:
                        return i,j,'Apple Intelligence',lines[1][:130],'\n\n'.join(blocos)
                    return i,j,'Apple Intelligence'
            except (sp.SubprocessError,ValueError,IndexError,OSError):
                pass
        print('Modelo do Mac indisponível. Usando regras locais.',flush=True)
        editor='local'
    if editor=='local':
        score,i,j=max(options)
        if score>=3.5: return i,j,'triagem por pontuação e pausas'
        return
    # Opcional, só para transmissões confiáveis. O modelo só escolhe um intervalo válido.
    options=sorted(options,reverse=True)[:50]
    data={'palavras':[x[2] for x in w],'pares':[[i,j] for _,i,j in options]}
    prompt=Path(__file__).with_name('editor.txt').read_text()+'\n'+json.dumps(data,ensure_ascii=False)
    with tempfile.TemporaryDirectory() as d:
        try:
            r=sp.run(['agy','--mode','plan','-p',prompt],cwd=d,stdin=sp.DEVNULL,capture_output=True,text=True,timeout=35,check=True)
            answer=json.loads(re.sub(r'^```(?:json)?\s*|\s*```$','',r.stdout.strip()))
            k=answer['escolha']
            if type(k)==int and 0<=k<len(options):
                _,i,j=options[k]
                return i,j,'Antigravity'
        except (sp.SubprocessError,ValueError,KeyError,TypeError):
            print('Falha na seleção editorial. Janela mantida para revisão.',flush=True)

def repeticao_retomada(tokens,anteriores,inicio):
    if not anteriores or inicio>90 or len(tokens)<8:return False
    from difflib import SequenceMatcher
    return any(SequenceMatcher(None,anterior,tokens,autojunk=False).ratio()>=.94
               for anterior in anteriores)

def main():
    p=argparse.ArgumentParser(description='Cortes verticais para revisão, sem publicação.')
    p.add_argument('fonte',help='Página pública ao vivo, arquivo ou URL HLS com vídeo e áudio')
    p.add_argument('--modelo',type=Path,default=Path('rapido.bin'))
    p.add_argument('--editor',choices=['local','agy','apple'],default='local')
    p.add_argument('--simular',action='store_true',help='Lê arquivo em velocidade real')
    p.add_argument('--saida',type=Path,default=Path('Revisao'))
    p.add_argument('--encurtar',action='store_true',help='Encurta intervalos longos sem palavras detectadas. Revise o áudio.')
    p.add_argument('--rotulo',default='')
    p.add_argument('--palavras',default='',help='Palavras ou expressões separadas por vírgulas')
    p.add_argument('--demonstracao',action='store_true')
    p.add_argument('--centro',type=float,default=.5,help='Centro horizontal de 0 a 1')
    p.add_argument('--foto',action='append',type=Path,default=[])
    p.add_argument('--grupo',action='store_true',help='Acompanhar a pessoa de referência em cenas com vários rostos')
    p.add_argument('--zoom',type=int,default=100,help='Aproximação com --grupo, de 100 a 160 por cento')
    p.add_argument('--estilo',choices=PRESETS,default='studio')
    p.add_argument('--cor-destaque',help='Cor dos destaques e sublinhado do Studio em RRGGBB')
    p.add_argument('--fonte-legenda',type=Path,help='Arquivo local TTF ou OTF')
    p.add_argument('--tamanho',type=int,default=100,help='Escala da legenda em porcentagem (70 a 130)')
    p.add_argument('--altura',type=int,default=1250,help='Centro da legenda em pixels a partir do topo (600 a 1550)')
    p.add_argument('--pessoa',default='Referência')
    p.add_argument('--mais',action='append',type=Path,default=[])
    p.add_argument('--somente-triagem',action='store_true')
    p.add_argument('--reprise',type=int,help='Minutos a partir do início da transmissão (1 a 180)')
    p.add_argument('--panda-inicio',type=int,default=0)
    p.add_argument('--panda-minutos',type=int,default=0)
    args=p.parse_args()
    from curadoria import preparar
    import palavras
    try:
        args.gatilhos=palavras.preparar(args.palavras)
        preparar(args)
    except (ValueError,OSError) as erro:p.error(str(erro))
    if args.grupo and not args.foto:p.error('O modo de grupo requer uma foto.')
    if not 100<=args.zoom<=160 or (args.zoom!=100 and not args.grupo):
        p.error('Use zoom entre 100 e 160 com --grupo.')
    if len(args.foto)>8:p.error('Use até oito referências da mesma pessoa.')
    try:
        if not args.perfil:args.visual=Estilo(args.estilo,args.tamanho,args.altura,args.fonte_legenda,args.cor_destaque)
    except (OSError,ValueError,ImportError) as e:p.error(str(e))
    ref=None
    if args.foto:
        try:
            from referencia import Referencias
            ref=Referencias(args.foto,grupo=args.grupo)
        except (ImportError,ValueError) as e:p.error(str(e))
    if args.somente_triagem and args.simular:p.error('Use a triagem sem --simular.')
    if args.somente_triagem and not ref:p.error('Selecione ao menos uma foto.')
    if not usar_cpu() and (not args.modelo.is_file() or not shutil.which('whisper-cli')): p.error('Confira o modelo e whisper-cli')
    if not args.gatilhos and args.editor=='agy' and not shutil.which('agy'): p.error('CLI agy indisponível')
    if not 0<=args.centro<=1: p.error('Centro inválido')
    source=args.fonte if args.fonte.startswith(('https://','http://')) else str(Path(args.fonte).resolve(strict=True))
    out=args.saida.resolve()/(time.strftime('%Y%m%d-%H%M%S')+f'-{os.getpid()}')
    from collections import deque
    recentes=deque(maxlen=16)
    total_skip=[0]
    total=0
    ready=0
    stopping=threading.Event()
    pool=ThreadPoolExecutor(max_workers=1)
    jobs=[]
    current=[None]
    def stop(*_):
        stopping.set()
        cap=current[0]
        if cap and cap.poll() is None: cap.terminate()
    signal.signal(signal.SIGTERM,stop)
    signal.signal(signal.SIGINT,stop)
    if hasattr(signal,'SIGBREAK'):signal.signal(signal.SIGBREAK,stop)
    if os.getenv('CORTES_STOP_STDIN')=='1':
        import sys
        def ouvir_parada():
            if os.read(sys.stdin.fileno(),32).strip()==b'parar':stop()
        threading.Thread(target=ouvir_parada,daemon=True).start()
    label=args.rotulo or ('Live do YouTube' if source.startswith('http') else Path(source).stem)
    def check_jobs(wait=False):
        nonlocal ready
        for job in list(jobs):
            if wait or job.done():
                jobs.remove(job)
                try:
                    if job.result() is not False:ready+=1
                    else:total_skip[0]+=1
                except Exception as exc:
                    log('Falha ao exportar um corte.',type(exc).__name__)
        if len(jobs)>5: raise RuntimeError('Fila de renderização cheia. Reduza a resolução da entrada.')
    vistos=[]
    def export(tmp,spans,begin,end,selected,dest,choice):
        try:
            folder=Path(tmp.name)
            center=args.centro
            positions=vertical=None
            if ref:
                from referencia import frames,medir,criterio,trajeto
                source_clip='concat:'+'|'.join(str(folder/x[0]) for x in spans)
                samples=medir(ref,frames(source_clip,FF,begin-spans[0][1],end-begin,fast=False))
                result=criterio(samples)
                if args.grupo:
                    positions=trajeto(samples,0,end-begin)
                    if args.zoom>100:vertical=trajeto(samples,0,end-begin,eixo=4)
                if not result['passou'] and voz_live is not None:
                    center=result['centro']=.5
                    positions=vertical=None
                    log('Voz semelhante • conferir enquadramento')
                    choice=(*choice[:2],choice[2]+' • conferir enquadramento',*choice[3:])
                elif not result['passou']:
                    log('Fora da seleção visual •',result['motivo']);return False
                center=result['centro']
            from curadoria import passa,repetido
            if not args.gatilhos and (not passa(texto(selected),end-begin,args.perfil) or repetido(texto(selected),vistos)):
                log('Fora do filtro ou repetido')
                return False
            render(folder,join(spans),begin-spans[0][1],end-begin,[[x-begin,y-begin,t] for x,y,t in selected],dest,center,args.encurtar,follow=ref is None,
                   estilo=args.visual,positions=positions,vertical=vertical,zoom=args.zoom,perfil=args.perfil)
            from montagem import publicar_local
            meta=publicar_local(dest,(args.pessoa+" • conferir voz • " if ref else "")+label,begin,choice[2],args.demonstracao,choice[3:],args.perfil)
            recentes.append(tuple(palavras.tokens(texto(selected))))
            log('Para revisar',dest.name,choice[2],round(begin,2),round(end,2),'•',sum(meta['scores']),'/ 100')
        finally:
            tmp.cleanup()
    start=time.monotonic()
    def log(*msg): print(round(time.monotonic()-start,2),'s',*msg,flush=True)
    def rodar(fonte,tentativa):
        nonlocal total
        if stopping.is_set(): raise KeyboardInterrupt
        out.mkdir(parents=True,exist_ok=True)
        log('Iniciando captura',tentativa+1)
        # Aguarde os renders antes de comparar com a próxima conexão.
        if tentativa:check_jobs(wait=True)
        return capturar(fonte,tuple(recentes) if tentativa else ())
    voz_live=None
    def capturar(fonte,anteriores):
        nonlocal voz_live
        from locutor import alvo,blocos_voz,fala_compativel
        voz_live=alvo(args.perfil)
        nonlocal total
        with tempfile.TemporaryDirectory(dir=out) as d:
            folder=Path(d)
            cap=sp.Popen([FF,'-nostdin','-v','error',*(['-re'] if args.simular else []),*fonte.entrada(),
                          '-map','0:v:0','-map',fonte.mapa_audio,'-c','copy','-f','segment','-segment_time','12',
                          '-segment_format','mpegts','-segment_list_type','csv','-segment_list','pipe:1',
                          'bloco%06d.ts'],cwd=d,stdout=sp.PIPE,text=True,stderr=sp.DEVNULL if source.startswith(("https://","http://")) else None)
            current[0]=cap
            if stopping.is_set(): stop()
            # O FFmpeg recebe a live mesmo enquanto o Whisper processa. Interrompa
            # a entrada antes de esgotar o disco, independentemente da velocidade do ASR.
            sem_espaco=threading.Event()
            concluido=threading.Event()
            def vigiar_disco():
                while not concluido.wait(5):
                    if cap.poll() is not None:return
                    if shutil.disk_usage(d).free<3_000_000_000:
                        sem_espaco.set()
                        cap.terminate()
                        return
            vigia=threading.Thread(target=vigiar_disco,daemon=True)
            vigia.start()
            parts=[]; words=[]; seen=0; used=-1
            def analyze(final=False):
                nonlocal words,seen,used,total
                if not parts: return
                now=parts[-1][2]
                fechar=final and args.gatilhos
                if not fechar and (now-seen<.4 or (final and now-seen<3 and seen>0)): return
                if final and now<15 and not fechar: return
                check_jobs()
                if now>seen:
                    a=max(0,seen-4)
                    log('Transcrevendo até',round(now,1),'s')
                    new=listen(folder,[x for x in parts if x[2]>a],a,args.modelo.resolve())
                    boundary=max(0,seen-2)
                    words=merge([x for x in words if now-100<x[0]],new,boundary)
                    seen=now
                    log('Transcrito até',round(now,2))
                    with (out/'janelas.jsonl').open('a') as f: print(json.dumps(words,ensure_ascii=False),file=f)
                w=[x for x in words if x[0]>used and (final or x[1]<=now-1)]
                if args.gatilhos:
                    escolhas=palavras.selecionar(w,args.gatilhos,None if final else now-2)
                else:
                    escolhas=[choose(w,now+(1 if final else 0),args.editor)]
                for choice in escolhas:
                    if not choice or total>=args.perfil.get("quantidade",9999):break
                    i,j,why=choice[:3]
                    selected=w[i:j+1]
                    begin=max(0,selected[0][0]-.18)
                    end=min(now,selected[-1][1]+.22)
                    spans=[x for x in parts if x[2]>begin and x[1]<end]
                    if voz_live is not None:
                        src='concat:'+'|'.join(str(folder/x[0]) for x in spans)
                        blocos=list(blocos_voz(src,voz_live,end-begin,lambda:None,begin-spans[0][1]))
                        trecho,termos=fala_compativel(selected,blocos,begin,args.gatilhos)
                        if not trecho:
                            log('Voz incompatível ou insuficiente para confirmar o trecho')
                            used=selected[-1][0]
                            continue
                        if termos:
                            selected=trecho
                            begin,end=selected[0][0],selected[-1][1]
                            spans=[x for x in spans if x[2]>begin and x[1]<end]
                            choice=(i,j,'Palavra-chave • '+', '.join(termos)+' • conferir voz')
                    if repeticao_retomada(palavras.tokens(texto(selected)),anteriores,begin):
                        log('Trecho já exportado antes da reconexão')
                        used=selected[-1][0]
                        continue
                    total+=1
                    dest=out/f'corte-{total:03}'
                    tmp=tempfile.TemporaryDirectory(dir=out,prefix='export-')
                    for file,_,_ in spans:
                        try:os.link(folder/file,Path(tmp.name)/file)
                        except OSError:shutil.copyfile(folder/file,Path(tmp.name)/file)
                    log('Renderizando',dest.name)
                    jobs.append(pool.submit(export,tmp,spans,begin,end,selected,dest,choice))
                    used=selected[-1][0] if args.gatilhos else end
                while parts and parts[0][2]<now-115:
                    (folder/parts.pop(0)[0]).unlink()
            try:
                for name,a,b in csv.reader(cap.stdout):
                    parts.append((name,float(a),float(b)))
                    log('Bloco fechado',name,round(float(b),2))
                    pendentes=sum(1 for arq in folder.glob("bloco*.ts") if arq.name>name)
                    if pendentes>2:log('Transcrição em fila',pendentes,'blocos')
                    if shutil.disk_usage(d).free<2_000_000_000: raise RuntimeError('Menos de 2 GB livres')
                    intervalo=23 if pendentes or not args.gatilhos or args.modelo.name=='base-q5_1.bin' else 11
                    if float(b)-seen>=intervalo: analyze()
                    if stopping.is_set() and not args.gatilhos: break
                ok=cap.wait()==0 and bool(parts)
                if sem_espaco.is_set(): raise SystemExit("Espaço insuficiente para continuar a captura.")
                current[0]=None
                if stopping.is_set() and not args.gatilhos: raise KeyboardInterrupt
                analyze(True)
                if stopping.is_set(): raise KeyboardInterrupt
                return ok
            finally:
                concluido.set()
                vigia.join()
                if cap.poll() is None:
                    cap.terminate()
                    try: cap.wait(timeout=4)
                    except sp.TimeoutExpired: cap.kill(); cap.wait()
    try:
        def esperar(seconds):
            if stopping.wait(seconds): raise KeyboardInterrupt
        def check():
            if stopping.is_set():raise KeyboardInterrupt
        from panda import identificar
        if source.startswith('https://') and identificar(source):
            os.environ['CORTES_ECO']='1'
            from panda import baixar
            from arquivo import processar
            out.mkdir(parents=True,exist_ok=True)
            with tempfile.TemporaryDirectory(dir=out) as tmp:
                try:
                    arquivo,args.deslocamento=baixar(source,Path(tmp),args.panda_inicio,args.panda_minutos,log,check)
                except ValueError as exc:raise SystemExit(str(exc))
                args.rotulo='Panda Video • '+identificar(source)[1][:8]
                processar([arquivo],ref,args,out,log,check,listen,choose,merge)
        elif args.reprise:
            from reprise import baixar
            from arquivo import processar
            out.mkdir(parents=True,exist_ok=True)
            with tempfile.TemporaryDirectory(dir=out) as tmp:
                arquivo=baixar(source,args.reprise,Path(tmp),log,check)
                from urllib.parse import urlsplit,parse_qs
                link=urlsplit(source)
                video_id=parse_qs(link.query).get('v',[link.path.rstrip('/').split('/')[-1]])[0]
                if re.fullmatch(r'[a-zA-Z0-9_-]{11}',video_id):
                    args.rotulo='YouTube • '+video_id
                processar([arquivo],ref,args,out,log,check,listen,choose,merge)
        elif not source.startswith(('http://','https://')) and (args.mais or not args.simular):
            from arquivo import processar
            processar([source]+args.mais,ref,args,out,log,check,listen,choose,merge)
        elif args.mais or args.somente_triagem:
            p.error('Escolha arquivos locais para o lote.')
        else:
            acompanhar(source,rodar,log,esperar)
            if args.gatilhos and not total and out.exists():
                log('Nenhum trecho encontrado para as palavras-chave.')
    except KeyboardInterrupt:
        log('Captura encerrada pelo operador.')
    finally:
        pool.shutdown(wait=True)
        check_jobs(True)
        if out.exists() and (total or ready): log(ready,'corte concluído' if ready==1 else 'cortes concluídos')
        if ready+total_skip[0]<total: raise SystemExit('Falha em parte das exportações. Verifique o espaço livre.')
if __name__=='__main__': main()
