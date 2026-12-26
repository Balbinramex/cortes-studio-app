"""Edição não destrutiva a partir de uma base vertical, antes das legendas."""
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
import re,os,shutil,subprocess as sp,time
from curadoria import ler,salvar,normal,termos,marcas
from editorial import texto,indexar
from motion import captions,header,clock,FF
from estilos import Estilo,copiar_fonte,fonte_da_sessao

TAMANHOS={'9:16':(1080,1920),'4:5':(1080,1350),'1:1':(1080,1080),'16:9':(1920,1080)}

def vicios(w):
    return [i for i,(_,_,s) in enumerate(w) if re.fullmatch(r'(ne|eh+|e{3,}|a+h+|h+m+|tipo)',normal(s))
            or i and len(normal(s))>2 and normal(s)==normal(w[i-1][2]) and w[i][0]-w[i-1][1]<.4]

def remover(w,indices):
    retirados=set(indices)
    if not retirados:return w,[]
    if not retirados.issubset(range(len(w))) or len(retirados)==len(w):raise ValueError('Mantenha ao menos uma palavra.')
    pausas=[]
    for i in sorted(retirados):
        a=max(w[i][0]-.035,w[i-1][1] if i else 0)
        b=min(w[i][1]+.035,w[i+1][0] if i+1<len(w) else w[i][1])
        if b<=a:continue
        if pausas and a<=pausas[-1][1]+.025:pausas[-1][1]=b
        else:pausas.append([a,b])
    def t(x):return round(x-sum(max(0,min(x,b)-a) for a,b in pausas),4)
    return [[t(a),t(b),s] for i,(a,b,s) in enumerate(w) if i not in retirados],pausas

def falado(w,d,est):
    linhas=[est.cabecalho(header)]
    cor=est.destaque[0] if (est.cor_editada and est.cor) or est.nome=='studio' else '47D9FF' if est.nome=='impacto' else 'FFFFFF'
    for i,(a,b,s) in enumerate(w):
        fim=min(d,w[i+1][0] if i+1<len(w) else d,b+.32)
        if fim<=a+.01:continue
        s=re.sub(r'[{}\\\r]','',s)
        s=s.replace('\n',r'\N')
        if est.nome=='impacto':s=s.upper()
        tamanho=est.ajustar(s,int(109*est.tamanho/100))
        linhas.append(rf'Dialogue: 1,{clock(a)},{clock(fim)},Voz,,0,0,0,,{{\an5\pos(540,{est.altura})\fs{tamanho}\1c&H{cor}&\fscx88\fscy88\t(0,75,\fscx100\fscy100)\bord4}}'+s+'\n')
    return ''.join(linhas)

def apoio(raiz,w):
    banco=raiz/'Banco de imagens'
    opcoes=[]
    for p in banco.glob('*'):
        if p.suffix.lower() not in ('.jpg','.png','.jpeg','.webp') or p.is_symlink():continue
        tags=termos(ler(p.with_suffix('.json'),{}).get('title',p.stem))
        acertos=[a for a,b,s in w if termos(s)&tags]
        if acertos:opcoes.append((len(acertos),acertos[0],p))
    return max(opcoes,default=None)

def duracao(p):
    return float(sp.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',str(p)],timeout=25))

def executar(cmd,folder):
    sp.run([FF,'-v','error','-nostdin','-y','-filter_complex_threads','2',*cmd],cwd=folder,check=True,timeout=1200)

def codificar():
    return ['-c:v','libx264','-threads','2' if os.getenv('CORTES_ECO') else '3','-preset','fast','-crf','16','-profile:v','high','-pix_fmt','yuv420p','-c:a','aac','-b:a','160k','-movflags','+faststart']

def visiveis(w,p):
    ocultas=set(p.get('ocultas',[]))
    return [row for i,row in enumerate(w) if i not in ocultas] if ocultas else w

def letreiros(p):
    from titulos import papel
    return ''.join(papel(t,p.get('_fontesTitulo')) for t in p.get('titulos',[]))

def fontes_render(est,p,pasta):
    import shutil
    filtro=copiar_fonte(est.fonte,pasta)
    for i,t in enumerate(p.get('titulos',[])):
        arq=p.get('_fontesTitulo',{}).get(t.get('fonte'))
        if arq:
            destino=pasta/'.fontes'
            destino.mkdir(exist_ok=True)
            shutil.copyfile(arq,destino/f'titulo{i}{arq.suffix.lower()}')
            filtro=':fontsdir=.fontes'
    return filtro

def finalizar(raiz,dest,est,p,original=False):
    base=dest.with_suffix('.base.mp4')
    w=ler(dest.with_suffix('.json'))
    # A duração do contêiner pode incluir amostras AAC além do último quadro.
    d=float(sp.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries',
                             'stream=duration','-of','csv=p=0',str(base)],timeout=25))
    ass=(falado if p.get('palavra') else captions)(visiveis(w,p),d,est)
    if p.get('realce'):
        from sincronia import realce
        ass=realce(visiveis(w,p),d,est,p.get('_fonte_tempo',w))
    ass+=letreiros(p)
    dest.with_suffix('.ass').write_text(ass,encoding='utf8')
    filtro='setsar=1'
    if p.get('correcao'):filtro+=',eq=contrast=1.045:saturation=1.07:gamma=1.02'
    if p.get('pulso'):
        batidas=[a for a,b,t in w if a>.5 and ('!' in t or '?' in t or 'Impacto' in marcas(t))]
        pontos=[]
        for a in batidas or [min(2,d*.45)]:
            if not pontos or a-pontos[-1]>2:pontos.append(a)
        if pontos:
            pulsos='+'.join(f'max(0,1-abs(on/30-{a:.3f})/0.62)' for a in pontos[:15])
            filtro+=f",zoompan=z='1+0.075*({pulsos})':x='iw/2-iw/zoom/2':y='ih/3-ih/zoom/3':d=1:s=1080x1920:fps=30"
    args=['-i',str(base)]
    filtros=['[0:v]'+filtro+'[cam]']
    atual='cam'
    imagem=apoio(raiz,w) if p.get('apoio') else None
    if imagem:
        _,a,f=imagem
        args+=['-i',str(f)]
        filtros+=['[1:v]scale=1080:1920:flags=lanczos:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1[b]',
                  f"[cam][b]overlay=enable='between(t,{a:.3f},{a+2:.3f})'[comfoto]"]
        atual='comfoto'
    if p.get('logo'):
        i=args.count('-i')
        args+=['-i',p['logo']]
        filtros+=[f'[{i}:v]scale=165:145:flags=lanczos:force_original_aspect_ratio=decrease[logo]',f'[{atual}][logo]overlay=W-w-55:75[marca]']
        atual='marca'
    with TemporaryDirectory(dir=dest.parent) as folder:
        tmp=Path(folder)
        (tmp/'fala.ass').write_text(ass,encoding='utf8')
        fontes=fontes_render(est,p,tmp)
        if est.fonte:copiar_fonte(est.fonte,dest.parent)
        filtros.append(f'[{atual}]'+('null' if original else 'ass=fala.ass'+fontes)+'[pronto]')
        args+=['-filter_complex',';'.join(filtros),'-map','[pronto]','-map','0:a:0']
        if p.get('audio'):args+=['-af','highpass=f=75,afftdn=nf=-26,loudnorm=I=-16:TP=-1.5:LRA=10','-ar','48000']
        executar(args+codificar()+['-t',str(d),'final.mp4'],tmp)
        (tmp/'final.mp4').replace(dest.with_suffix('.mp4'))
    if not original:
        dados={k:p[k] for k in ('ocultas','titulos','audio','pulso','correcao','palavra','realce','apoio','logo','tom','nome') if k in p}
        dados.update(estilo=est.nome,tamanho=est.tamanho,altura=est.altura,cor=est.cor,cor_editada=est.cor_editada)
        salvar(dest.with_suffix('.visual.json'),dados)

def publicar_local(dest,label,offset,metodo,demo,custom,p):
    m=indexar(dest,label,offset,metodo,demo,custom,tom=p.get('tom',''))
    if p:
        m['perfil']=p.get('nome','')
        if p.get('voz'):
            from locutor import comparar
            try:m['voz']=comparar(p['voz'],dest.with_suffix('.base.mp4'))
            except Exception:m['voz']='Voz sem análise. Confira o modelo e a referência.'
        salvar(dest.with_suffix('.meta.json'),m)
    return m

def transformar(origem,dest,indices):
    w,cortes=remover(ler(origem.with_suffix('.json')),indices)
    base=origem.with_suffix('.base.mp4')
    antigo=not base.exists()
    if antigo:base=origem.with_suffix('.mp4')
    novo=dest.with_suffix('.base.mp4')
    if cortes:
        keep='*'.join(f'not(between(t,{a:.4f},{b:.4f}))' for a,b in cortes)
        executar(['-i',str(base),'-vf',f"select='{keep}',setpts=N/30/TB",
            '-af',f"aresample=48000,asetnsamples=n=1600:p=0,aselect='{keep}',asetpts=N/SR/TB",*codificar(),str(novo)],dest.parent)
    else:
        try:os.link(base,novo)
        except OSError:shutil.copyfile(base,novo)
    salvar(dest.with_suffix('.json'),w)
    return antigo

def nova(raiz,origem,indices,p):
    dest=raiz/'Meus Cortes'/(time.strftime('%Y%m%d-%H%M%S')+'-'+uuid4().hex[:6])/'corte-001'
    dest.parent.mkdir(parents=True)
    m=ler(origem.with_suffix('.meta.json'))
    antigo=transformar(origem,dest,indices)
    fonte=Path(p['fonte']) if p.get('fonte') else fonte_da_sessao(origem.parent)
    est=Estilo(p.get('estilo','studio'),p.get('tamanho',100),p.get('altura',1250),fonte,p.get('cor'))
    finalizar(raiz,dest,est,p,antigo)
    if antigo:dest.with_suffix('.base.mp4').unlink()
    return publicar_local(dest,m['source'],m['offset'],'Revisão de transcrição',False,(),p if not antigo else {**p,'voz':''})

def exportar(raiz,base,formato):
    if formato not in TAMANHOS:raise ValueError('Formato inválido.')
    x,y=TAMANHOS[formato]
    pasta=raiz/'Exportados'/(base.parent.name+'-'+base.name)
    pasta.mkdir(parents=True,exist_ok=True)
    saida=pasta/f'{x}x{y}.mp4'
    filtro=(f'[0:v]split=2[f][v];[f]scale={x}:{y}:flags=lanczos:force_original_aspect_ratio=increase,crop={x}:{y},'
            f'gblur=sigma=32,eq=brightness=-.22[bg];[v]scale={x}:{y}:flags=lanczos:force_original_aspect_ratio=decrease[fg];'
            '[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1[out]')
    with TemporaryDirectory(dir=pasta) as t:
        executar(['-i',str(base.with_suffix('.mp4')),'-filter_complex',filtro,'-map','[out]','-map','0:a:0',*codificar(),'out.mp4'],t)
        (Path(t)/'out.mp4').replace(saida)
    return saida

def projeto(raiz,base):
    pasta=raiz/'Projetos'/(base.parent.name+'-'+base.name)
    pasta.mkdir(parents=True,exist_ok=True)
    video=base.with_suffix('.base.mp4')
    if not video.exists():raise ValueError('Use um corte novo com base sem legenda.')
    copia=pasta/'Video.mp4'
    shutil.copyfile(video,copia)
    shutil.copyfile(base.with_suffix('.srt'),pasta/'Legendas.srt')
    try:import pycapcut as cc
    except ImportError:return 'Kit com vídeo e SRT separados em '+str(pasta)+'. Instale pycapcut para criar o rascunho.'
    nome='Cortes-'+uuid4().hex[:8]
    try:
        projeto=cc.DraftFolder(str(pasta)).create_draft(nome,1080,1920,allow_replace=False)
        projeto.add_track(cc.TrackType.video)
        projeto.add_segment(cc.VideoSegment(str(copia),cc.trange_seconds(0,duration=duracao(copia)-.05)))
        projeto.import_srt(str(pasta/'Legendas.srt'),'Legendas')
        projeto.save()
    except Exception:
        return 'Rascunho incompatível. Importe o vídeo e a legenda separados de '+str(pasta)
    return 'Rascunho criado em '+str(pasta/nome)
