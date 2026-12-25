"""Importação em lote de gravações, preservando a orientação dos vídeos."""
from pathlib import Path
import json, math, tempfile, shutil, subprocess as sp, re, os
from motion import FF,render
from editorial import indexar,texto

def planos(tempo,amostras):
    if amostras is None:
        yield 0,tempo
        return
    from referencia import zonas,criterio
    for a,b in zonas(amostras):
        if criterio(amostras[a:b])['passou']:
            yield max(0,a-2),min(tempo,b+2)

def por_ritmo(w,check):
    # O Whisper pode omitir o ponto e unir os tempos de palavras vizinhas.
    # Só encerrar quando houver indício de uma nova frase na sequência.
    inicios=[0]
    limites=[]
    for k in range(1,len(w)):
        a,_,palavra=w[k]
        _,b,antes=w[k-1]
        pausa=a-b
        if antes.endswith(('.','!','?')):
            inicios.append(k)
            continue
        if re.fullmatch(r'(?:de|do|da|em|a|o|para|que|um|uma|se|com|mas|e|por|ao|no|na|os|as|dos|das|ou|quando|porque|é|foi|são|não|até|mais|pelo|pela)',antes,re.I):
            continue
        nova=bool(re.fullmatch(r'(?:Você|Vocês|Eu|Nós|Ele|Ela|A|O|Um|Uma|No|Na|É|Tudo|Como|Quem|Quando|Isso|Essa|Esse|Hoje|Agora|E)',palavra))
        if (pausa>=.84 and palavra[:1].isupper()) or (nova and not antes.endswith(',')):
            limites.append((k,pausa>=.65))
            inicios.append(k)
    for i in inicios:
        if not w or not w[i][2][:1].isupper():continue
        a=w[i][0]
        if any(t.endswith('?') and b-a<5 and k+1<len(w) and w[k+1][0]-b>=1
               for k,(_,b,t) in enumerate(w[i:i+20],i)):continue
        candidatos=[]
        for k,forte in limites:
            if k-i<17:continue
            b=w[k-1][1]
            if b-a>65:break
            if b-a<12:continue
            trecho=texto(w[i:k]).lower()
            if re.search(r'\b(chat|microfone|se inscreve|legendas pela comunidade)\b',trecho):continue
            if len(set(trecho.split()))<.37*(k-i) or not check(a,b):continue
            candidatos.append((12*forte-abs(b-a-30),k))
        if candidatos:
            k=max(candidatos)[1]
            return i,k-1,'Ritmo e início de frase'
    return None

def selecionar(w,editor,choose,check):
    pares=[]
    for i,(a,_,word) in enumerate(w):
        if i and not w[i-1][2].endswith(('.','?','!')) and a-w[i-1][1]<.84:continue
        if re.match(r'^(e|então|mas|porque|que|né|ou|só|aí)\b',word,re.I):continue
        for j in range(i+16,min(i+330,len(w))):
            b=w[j][1]
            if b-a>65:break
            if b-a<9 or not w[j][2].endswith(('.','!')):continue
            if j+1<len(w) and w[j+1][0]-b<.22:continue
            phrase=texto(w[i:j+1])
            if re.search(r'\b(chat|microfone|se inscreve|legendas pela comunidade)\b',phrase,re.I):continue
            if len(set(phrase.lower().split()))<.37*(j-i):continue
            if not check(a,b):continue
            hook=bool(re.match(r'^(como|quando|por que|você|certa vez|todo|qual|o que|imagina|sabe|quem|já)\b',phrase,re.I) or '?' in phrase[:95])
            unfinished=bool(re.search(r'\b(vou te dar|vou te falar|primeiro ponto|anota aí)\b',phrase[-80:],re.I))
            score=hook*5+min(2,(b-a)/10)+('?' in phrase)*1.3-3*unfinished
            if re.search(r'\b(duas|três|quatro|cinco)\s+(coisas|pontos|sacadas)',phrase[:140],re.I) and b-a<16:score-=3
            if b-a>47: score-=(b-a-47)*.09
            if re.match(r'^certa vez\b',phrase,re.I):score+=2
            pares.append((score,i,j))
    if not pares:
        return por_ritmo(w,check) if editor=='local' else None
    if editor!='local':
        pick=choose(w,w[-1][1]+1.1,editor)
        if pick and check(w[pick[0]][0],w[pick[1]][1]):return pick
        if editor=='agy':return
    _,i,j=max(pares,key=lambda e:(e[0],e[2]-e[1]))
    return i,j,'Falas e pausas'

def processar(paths,ref,args,out,log,check,listen,choose,merge):
    out.mkdir(parents=True,exist_ok=True)
    paths=list(dict.fromkeys(Path(p).resolve(strict=True) for p in paths))
    total=0
    errors=0
    def registrar(arq,estado,**info):
        with (out/'triagem.jsonl').open('a') as f:
            print(json.dumps(dict(arquivo=arq.name,estado=estado,**info),ensure_ascii=False),file=f)
        log(estado)
    perfil=getattr(args,"perfil",{})
    gatilhos=getattr(args,'gatilhos',{})
    por_lista=bool(perfil or gatilhos)
    from locutor import alvo,blocos_voz,intervalos_voz
    voz=None if args.somente_triagem else alvo(perfil)
    for ix,path in enumerate(paths,1):
        check()
        log('Vídeo',ix,'de',len(paths),'·',path.name[:65])
        count=total
        try:
            probe=json.loads(sp.check_output(['ffprobe','-v','error','-of','json','-show_entries','format=duration:stream=codec_type',str(path)],timeout=25))
            duration=float(probe['format']['duration'])
            if not math.isfinite(duration) or duration<9 or not {'video','audio'}<={s['codec_type'] for s in probe['streams']}:
                registrar(path,'Sem áudio, vídeo ou duração suficiente');continue
            samples=None
            if voz is not None:
                log('Buscando a voz do perfil antes de transcrever')
                zones=list(intervalos_voz(blocos_voz(path,voz,duration,check)))
                if not zones:
                    registrar(path,'Sem voz compatível. Confira a referência do perfil.');continue
            elif ref:
                from referencia import frames,medir,criterio,trajeto
                log('Comparando com as fotos de referência')
                samples=medir(ref,frames(path,FF,fast=not args.grupo),check)
                if not args.grupo and (len(samples)<duration*.7 or (duration<80 and len(set(v[0] for v in samples))<4 and max((v[0] for v in samples),default=0)>.43)):
                    samples=medir(ref,frames(path,FF,fast=False),check)
            if voz is None:zones=list(planos(duration,samples))
            if not zones:
                registrar(path,'Fora da seleção visual',avaliacao=criterio(samples));continue
            def evidence(a,b):
                if samples is None:return dict(passou=True)
                return criterio(samples[max(0,int(a)):math.ceil(b)])
            def ok(a,b):return evidence(max(0,a-.18),min(duration,b+.25))['passou']
            if args.somente_triagem:
                registrar(path,'Candidato visual',intervalos=zones);continue
            prev=-1
            with tempfile.TemporaryDirectory(dir=out) as tmp:
                tmp=Path(tmp)
                for lo,hi in zones:
                    if total>=perfil.get('quantidade',99999):break
                    words=[]
                    a=lo
                    while a<hi:
                        check()
                        if shutil.disk_usage(out).free<2_000_000_000:raise SystemExit('Menos de 2 GB livres.')
                        b=min(a+75,hi)
                        log('Transcrevendo',round(a,1),'a',round(b,1),'s')
                        nw=listen(tmp,[],a,args.modelo.resolve(),file=path,limit=b-a)
                        check()
                        words=merge(words,nw,a+2) if words else nw
                        words=[row for row in words if row[0]>=prev and row[1]<=b+.2 and row[0]>=lo]
                        with (out/'janelas.jsonl').open('a') as f:print(json.dumps(dict(arquivo=path.name,palavras=nw if por_lista else words),ensure_ascii=False),file=f)
                        if por_lista and b<hi:
                            a=b-4
                            continue
                        if gatilhos:
                            import palavras
                            opcoes=palavras.selecionar(words,gatilhos)
                            registrar(path,'Trechos com palavras-chave',quantidade=len(opcoes))
                        elif perfil:
                            from curadoria import melhores
                            opcoes=melhores(words,perfil,ok)
                            registrar(path,'Trechos ranqueados',quantidade=len(opcoes))
                        while words and total<perfil.get('quantidade',99999):
                            if por_lista:
                                pick=opcoes.pop(0) if opcoes else None
                            else:
                                pick=selecionar(words,args.editor,choose,ok)
                            if not pick:break
                            i,j,method=pick[:3]
                            start=max(0,words[i][0]-.18)
                            end=min(duration,words[j][1]+.30)
                            if end<=start:break
                            if method=='Ritmo e início de frase':
                                if i:start=max(start,words[i-1][1])
                                start=max(prev,start)
                                end=min(end,words[j+1][0])
                            result=evidence(start,end)
                            if not result['passou']:
                                if gatilhos:continue
                                break
                            dest=out/f'corte-{total+1:03}'
                            log('Renderizando',dest.name)
                            cue=[[max(0,x-start),min(end,y)-start,t] for x,y,t in words[i:j+1]]
                            if method=='Ritmo e início de frase':
                                for anterior,atual in zip(cue,cue[1:]):
                                    if atual[2] in ('Você','Vocês','Tudo','É','Quando') and not anterior[2].endswith(('.','!','?',',')):
                                        anterior[2]+='.'
                                cue[-1][2]=cue[-1][2].rstrip(',')+'.'
                            positions=vertical=None
                            if voz is not None:
                                method+=' • voz semelhante, revisar'
                                if ref:
                                    from referencia import frames,medir,criterio,trajeto
                                    trecho=medir(ref,frames(path,FF,start,end-start,fast=False),check)
                                    result=criterio(trecho)
                                    if result['passou'] and args.grupo:
                                        positions=trajeto(trecho,0,end-start)
                                        if args.zoom>100:vertical=trajeto(trecho,0,end-start,eixo=4)
                                    if not result['passou']:
                                        result['centro']=.5
                                        method+=' • conferir enquadramento'
                            elif args.grupo:
                                trecho=samples[int(start):math.ceil(end)]
                                positions=trajeto(trecho,start,end-start)
                                if args.zoom>100:vertical=trajeto(trecho,start,end-start,eixo=4)
                            render(tmp,str(path),start,end-start,cue,dest,result.get('centro',args.centro),
                                   args.encurtar,follow=ref is None,estilo=args.visual,positions=positions,
                                   vertical=vertical,zoom=args.zoom,perfil=perfil)
                            name=(args.pessoa+' • conferir voz • ' if ref else '')+(args.rotulo if (args.reprise or hasattr(args,"deslocamento")) and args.rotulo else path.stem)
                            from montagem import publicar_local
                            publicar_local(dest,name,start+getattr(args,"deslocamento",0),method+(' • semelhança visual' if ref and result['passou'] else ''),args.demonstracao,pick[3:],perfil)
                            total+=1
                            registrar(path,'Para revisar '+dest.name,inicio=start,fim=end,avaliacao=result)
                            prev=end
                            check()
                            if not por_lista:words=words[j+1:]
                        if b==hi:break
                        a=b-4
                        words=[row for row in words if row[0]>b-65]
            if total==count: registrar(path,'Sem ocorrência que atenda aos filtros' if gatilhos else 'Sem frase concluída com os critérios escolhidos')
        except (sp.SubprocessError,OSError,ValueError,RuntimeError,KeyError) as e:
            errors+=1
            registrar(path,'Falha neste arquivo • '+type(e).__name__)
    log(total,'corte concluído em' if total==1 else 'cortes concluídos em',len(paths),'vídeo' if len(paths)==1 else 'vídeos')
    if gatilhos and not total and not errors:log('Nenhum trecho encontrado para as palavras-chave e filtros selecionados.')
    if errors: raise SystemExit(f'Falha em {errors} arquivo(s). Consulte a triagem na pasta de cortes.')
