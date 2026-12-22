"""Importa os primeiros minutos de uma transmissão com retrocesso ou de um replay."""
from urllib.parse import urlsplit
import subprocess as sp, time, shutil, json, signal, os, tempfile, math
from motion import FF
from pagina import yt_path

def prefixo():
    return [yt_path(),'--ignore-config','--no-playlist','--no-mark-watched','--no-progress',
            '--no-cache-dir','--socket-timeout','12','--retries','2','--extractor-retries','1',
            '--fragment-retries','2','--abort-on-unavailable-fragments','--live-from-start']

def encerrar(proc):
    if proc.poll() is not None:return
    if os.name=='nt':
        sp.run(['taskkill','/PID',str(proc.pid),'/T','/F'],stdout=sp.DEVNULL,stderr=sp.DEVNULL)
    else:
        try:os.killpg(proc.pid,signal.SIGTERM)
        except ProcessLookupError:pass
    try:proc.wait(timeout=4)
    except sp.TimeoutExpired:
        proc.kill()
        proc.wait()

def juntar_windows(cmds,folder,secs,log,check):
    # Cada faixa usa a entrada padrão de um FFmpeg. Windows não aceita pass_fds.
    faixas=[folder/'video.mp4', folder/'audio.m4a']
    alvo=folder/'inicio.mp4'
    tarefas=[]
    leitores=[]
    try:
        for i,cmd in enumerate(cmds):
            sub=folder/f'canal-{i}'
            sub.mkdir(exist_ok=True)
            origem=sp.Popen(cmd,cwd=sub,stdin=sp.DEVNULL,stdout=sp.PIPE,stderr=sp.DEVNULL)
            tarefas.append(origem)
            try:
                leitor=sp.Popen([FF,'-v','error','-nostdin','-y','-i','pipe:0','-t',str(secs),
                                 '-map',('0:v:0','0:a:0')[i],'-c','copy',str(faixas[i])],
                                stdin=origem.stdout,stderr=sp.DEVNULL)
            finally:origem.stdout.close()
            tarefas.append(leitor)
            leitores.append(leitor)
        ultima=ping=time.monotonic()
        tamanho=0
        while any(proc.poll() is None for proc in leitores):
            check()
            if any(proc.poll() not in (None,0) for proc in leitores):raise SystemExit('Erro ao receber a reprise.')
            if shutil.disk_usage(folder).free<2_500_000_000:raise SystemExit('Pouco espaço para a reprise.')
            atual=sum(arq.stat().st_size for arq in faixas if arq.exists())
            agora=time.monotonic()
            if atual>tamanho:ultima=agora;tamanho=atual
            if agora-ultima>90:raise SystemExit('A plataforma parou de entregar a reprise.')
            if agora-ping>10:log('Lendo a transmissão •',atual//1000000,'MB');ping=agora
            time.sleep(.3)
        if any(proc.returncode for proc in leitores):raise SystemExit('Reprise incompleta.')
    finally:
        for proc in reversed(tarefas):encerrar(proc)
    check()
    if shutil.disk_usage(folder).free<sum(f.stat().st_size for f in faixas)+500_000_000:
        raise SystemExit('Pouco espaço para combinar o áudio e o vídeo.')
    sp.run([FF,'-v','error','-nostdin','-y','-i',str(faixas[0]),'-i',str(faixas[1]),
            '-map','0:v:0','-map','1:a:0','-c','copy','-movflags','+faststart',str(alvo)],check=True)
    return validar(alvo,secs)

def juntar(cmds,folder,secs,log,check):
    if os.name=="nt":return juntar_windows(cmds,folder,secs,log,check)
    tasks=[]
    target=folder/'Inicio da transmissão.mp4'
    try:
        for i,cmd in enumerate(cmds):
            canal=folder/f'canal-{i}'
            canal.mkdir(exist_ok=True)
            tasks.append(sp.Popen(cmd,stdin=sp.DEVNULL,stdout=sp.PIPE,stderr=sp.DEVNULL,cwd=canal,start_new_session=True))
        pipe=[p.stdout.fileno() for p in tasks]
        args=[FF,'-v','error','-nostdin','-y']
        for fd in pipe:args+=['-thread_queue_size','128','-i',f'pipe:{fd}']
        args+=['-map','0:v:0','-map','1:a:0','-t',str(secs),'-c','copy','-map_metadata','-1','-movflags','+faststart',str(target)]
        mux=sp.Popen(args,pass_fds=tuple(pipe),cwd=folder,start_new_session=True,stderr=sp.DEVNULL)
        for p in tasks:p.stdout.close()
        tasks.append(mux)
        last=ping=time.monotonic()
        size=0
        while mux.poll() is None:
            check()
            if shutil.disk_usage(folder).free<2_500_000_000:raise SystemExit('Pouco espaço para buscar a reprise.')
            if target.exists() and target.stat().st_size>size:
                size=target.stat().st_size
                last=time.monotonic()
            if time.monotonic()-last>90:raise SystemExit('A plataforma parou de entregar a reprise.')
            if time.monotonic()-ping>10:
                log('Lendo o início da transmissão •',size//1000000,'MB')
                ping=time.monotonic()
            time.sleep(.3)
        if mux.returncode:raise SystemExit('Início indisponível. Abra a gravação local ou tente após o encerramento.')
    finally:
        for p in reversed(tasks):
            if p.poll() is None:
                try:os.killpg(p.pid,signal.SIGTERM)
                except ProcessLookupError:pass
                try:p.wait(timeout=3)
                except sp.TimeoutExpired:
                    p.kill();p.wait()
            if p.stdout:p.stdout.close()
    return validar(target,secs)

def validar(target,secs):
    streams=json.loads(sp.check_output(['ffprobe','-v','error','-of','json','-show_entries','stream=duration,codec_type',str(target)]))['streams']
    ds={s['codec_type']:float(s.get('duration') or 0) for s in streams}
    if not all(math.isfinite(t) for t in ds.values()):
        raise SystemExit('A duração informada é inválida.')
    if min(ds.get('video',0),ds.get('audio',0))<min(secs-2,secs*.96) or abs(ds['video']-ds['audio'])>2:
        raise SystemExit('A reprise chegou incompleta ou sem áudio sincronizado. Use uma gravação local.')
    return target

def motivo(erro):
    if any(x in erro.lower() for x in ('getaddrinfo', 'resolve host', 'failed to resolve',
                                       'nodename nor servname', 'name resolution', 'name or service not known')):
        return 'Não foi possível localizar o YouTube. Confira a conexão e o DNS'
    for chave, aviso in [
        ('requested format is not available','Formato indisponível'),
        ('403 forbidden','Acesso ao vídeo recusado (403)'),
        ('http error 429','Limite de consultas do YouTube'),
        ('sign in','O YouTube pediu login'),
        ('private video','Vídeo privado'),
        ('video unavailable','Vídeo indisponível'),
        ('certificate_verify_failed','O certificado TLS não pôde ser validado'),
        ('no supported javascript runtime','Instale o Deno e reabra o app'),
        ('timed out','Tempo de conexão esgotado'),
        ('unable to download','Falha ao receber dados'),
        ('invalid data','Formato de mídia inválido'),
        ('not seekable','Fonte sem suporte a busca'),
    ]:
        if chave in erro.lower():return aviso
    return 'Falha ao ler a gravação'


def consultar(cmd, limite, log, check):
    # O processo de consulta também pode abrir um runtime JavaScript.
    proc = sp.Popen(cmd, stdin=sp.DEVNULL, stdout=sp.PIPE, stderr=sp.PIPE,
                    text=True, encoding='utf-8', errors='replace', start_new_session=os.name!='nt')
    inicio = time.monotonic()
    proximo = 10
    try:
        while True:
            check()
            try:
                saida, erro = proc.communicate(timeout=1)
                return sp.CompletedProcess(cmd, proc.returncode, saida, erro)
            except sp.TimeoutExpired:
                segundos = int(time.monotonic() - inicio)
                if segundos >= limite:
                    raise
                if segundos >= proximo:
                    log('Aguardando o YouTube •', segundos, 's de', limite, 's')
                    proximo += 10
    finally:
        encerrar(proc)
        proc.stdout.close()
        proc.stderr.close()


def disponibilidade(url, log, check):
    # Evita montar a transmissão inteira só para descobrir a duração.
    base = [yt_path(), '--ignore-config', '--no-playlist', '--no-mark-watched',
            '--skip-download', '--no-live-from-start', '--ignore-no-formats-error',
            '--socket-timeout', '15', '--retries', '1', '--extractor-retries', '1',
            '--print', '%(live_status)s|%(release_timestamp)s|%(duration)s']
    tentativas = [(30, ['--extractor-args', 'youtube:skip=hls,dash']), (90, ['--force-ipv4'])]
    for i, (limite, opcoes) in enumerate(tentativas):
        check()
        log('Consultando o YouTube • tentativa', i+1, 'de 2')
        try:
            p = consultar(base + opcoes + ['--', url], limite, log, check)
        except sp.TimeoutExpired:
            aviso = 'Tempo de conexão esgotado'
        else:
            check()
            linhas = [linha.split('|') for linha in p.stdout.splitlines() if linha.count('|')==2]
            if not p.returncode and len(linhas)==1 and linhas[0][0] in (
                    'is_live', 'was_live', 'not_live', 'post_live', 'is_upcoming'):
                return linhas[0], opcoes == ['--force-ipv4']
            aviso = motivo(p.stderr or '')
            if i and 'DNS' in aviso:
                raise SystemExit(aviso+'. Abra um arquivo local enquanto a rede estiver indisponível.')
            if any(x in aviso for x in ('login', 'Limite', 'privado', 'Vídeo indisponível', 'TLS')):
                raise SystemExit(aviso+'. Confira o acesso ou abra um arquivo local.')
        if not i:
            log(aviso+'. Tentando a consulta completa por IPv4.')
    log(aviso+'. Tentando importar apenas vídeos já publicados.')
    return None, False


def gravacao(url,folder,secs,log,check,*,ipv4=False,confirmar=False):
    # O vídeo publicado pode oferecer apenas HLS ou uma faixa já combinada.
    # O yt-dlp coordena os formatos da mesma consulta e limita o intervalo.
    base=[a for a in prefixo() if a!='--live-from-start']+['--no-live-from-start']
    if ipv4:
        base.append('--force-ipv4')
    if confirmar:
        # Se o status não chegou, nunca trocar o início pela imagem de agora.
        base += ['--match-filters', 'live_status=was_live', '--match-filters', 'live_status=not_live',
                 '--print', 'before_dl:%(duration)s', '--no-simulate']
    formatos=['bv[vcodec^=avc1][height<=1080]+ba[acodec^=mp4a]/b[height<=1080]/bv[height<=1080]+ba',
              'b[height<=720]/bv[height<=720]+ba']
    for i,fmt in enumerate(formatos):
        check()
        target=folder/f'Gravacao-{i}.mp4'
        cmd=base+['--download-sections',f'*0-{secs}','--no-part','--ffmpeg-location',str(FF),
                  '-f',fmt,'--merge-output-format','mp4','-o',target.name,'--',url]
        log('Importando gravação do YouTube • até',secs,'s' if not i else 's • compatibilidade')
        if i and not ipv4:
            cmd.insert(1,'--force-ipv4')
        with tempfile.TemporaryFile() as erros, tempfile.TemporaryFile() as dados:
            proc=sp.Popen(cmd,cwd=folder,stdin=sp.DEVNULL,stdout=dados,stderr=erros,start_new_session=os.name!="nt")
            try:
                last=ping=time.monotonic()
                size=0
                esgotou=False
                while proc.poll() is None:
                    check()
                    if shutil.disk_usage(folder).free<2_500_000_000:
                        raise SystemExit('Pouco espaço para buscar a gravação.')
                    atual=sum(f.stat().st_size for f in folder.glob(target.stem+'*') if f.is_file())
                    now=time.monotonic()
                    if atual>size:size=atual;last=now
                    if now-last>90:
                        esgotou=True
                        break
                    if now-ping>10:
                        log('Recebendo vídeo e áudio •',size//1000000,'MB')
                        ping=now
                    time.sleep(.3)
            finally:
                encerrar(proc)
            if esgotou:
                aviso='O YouTube não enviou dados por 90 segundos. Confira a rede e o Deno'
            elif proc.returncode==0 and target.is_file():
                if confirmar:
                    dados.seek(0)
                    try:secs=min(secs,int(float(dados.read(100).strip())))
                    except (ValueError,OverflowError):pass
                try:return validar(target,secs)
                except (SystemExit,sp.SubprocessError,ValueError):aviso='A gravação chegou incompleta'
            elif confirmar and proc.returncode==0:
                raise SystemExit('Não foi possível confirmar uma gravação publicada. Para uma live, confira o retrocesso e tente novamente.')
            else:
                erros.seek(0)
                aviso=motivo(erros.read(32768).decode(errors='replace'))
            log(aviso)
            if 'login' in aviso or 'Limite' in aviso:break
    raise SystemExit(aviso+'. Confira a disponibilidade ou use um arquivo local.')


def baixar(url,minutes,folder,log,check):
    if urlsplit(url).hostname not in ('youtube.com','www.youtube.com','m.youtube.com','youtu.be') or not url.startswith('https://') or not 1<=minutes<=180:
        raise SystemExit('Use um link público do YouTube e escolha entre 1 e 180 minutos.')
    if not shutil.which('deno'):
        log('Deno não encontrado. Algumas gravações exigem Deno. Consulte o guia de instalação.')
    info, ipv4 = disponibilidade(url,log,check)
    check()
    if info is None:
        return gravacao(url,folder,minutes*60,log,check,confirmar=True)
    status,start,total=info
    secs=minutes*60
    if status=='is_live':
        # Não recuar para um formato do momento atual se o início não estiver disponível.
        kind='[protocol=http_dash_segments_generator]'
        if not start.isdigit(): raise SystemExit('O YouTube não informou o horário de início.')
        secs=min(secs,int(time.time())-int(start)-25)
    elif status in ('was_live','not_live'):
        if total!='NA':
            try:secs=min(secs,int(float(total)))
            except (ValueError,OverflowError):raise SystemExit('Duração inválida retornada pelo YouTube.')
    else:raise SystemExit('A reprise ainda está em processamento ou a transmissão não começou.')
    if secs<10:raise SystemExit('Ainda não há vídeo suficiente para analisar.')
    if status!='is_live':
        return gravacao(url,folder,secs,log,check,ipv4=ipv4)
    log('Obtendo o início com áudio • até',secs,'s')
    cmds=[prefixo()+(['--force-ipv4'] if ipv4 else [])+['-f',fmt+kind,'-o','-','--',url] for fmt in ('bv[vcodec^=avc1][height<=1080]','ba[acodec^=mp4a]')]
    return juntar(cmds,folder,secs,log,check)
