import os, subprocess as sp, re, json, shutil
from pathlib import Path
from estilos import Estilo, copiar_fonte
FF=os.getenv('FFMPEG') or next((str(f) for f in (Path('/opt/homebrew/opt/ffmpeg-full/bin/ffmpeg'),Path('/usr/local/opt/ffmpeg-full/bin/ffmpeg')) if f.exists()),shutil.which('ffmpeg') or 'ffmpeg')
header="""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
ScaledBorderAndShadow: yes
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Voz,Trueno,85,&H00FFFFFF,&H00FFFFFF,&H60100602,&H99090200,-1,-1,0,0,100,100,0,0,1,2,4,5,0,0,0,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
def clock(t):
    n=max(0,round(t*100))
    return f'{n//360000}:{n//6000%60:02}:{n//100%60:02}.{n%100:02}'
def groups(words):
    buf=[]
    for x,y,t in words:
        if buf and ('\n' in t or x-buf[-1][1]>.5 or len(buf)>=4 or len(' '.join(a[2] for a in buf)+' '+t)>19):
            yield buf
            buf=[]
        buf.append((x,y,t))
        if t.endswith(('.','?','!',',')) or ' ' in t or '\n' in t:
            yield buf
            buf=[]
    if buf: yield buf
def captions(words,duration,estilo=Estilo()):
    lines=[estilo.cabecalho(header)]
    def add(layer,a,b,txt):
        lines.append(f'Dialogue: {layer},{clock(a)},{clock(b)},Voz,,0,0,0,,{txt}\n')
    gs=list(groups(words))
    # Empates no alinhamento do Whisper podem ocultar grupos inteiros.
    starts=[g[0][0] for g in gs]+[duration]
    for k in range(len(gs)-1,-1,-1):
        starts[k]=max(0,min(starts[k],starts[k+1]-.40))
    for k in range(1,len(gs)):
        starts[k]=min(duration,max(starts[k],starts[k-1]+.35))
    for i,g in enumerate(gs):
        a=starts[i]
        next_a=starts[i+1]
        b=min(next_a,max(a+.54,g[-1][1]+.38))
        if b-a<.04: continue
        txt=re.sub(r'[{}\\\r]','',' '.join(v[2] for v in g))
        txt=txt.replace('\n',r'\N')
        hit=(i==len(gs)-1 or (len(txt)<=14 and (txt.endswith(('?','!','.')) or txt.endswith(',') and len(g)==1)))
        y=estilo.altura
        if estilo.nome == 'limpo':
            size=estilo.ajustar(txt,round(78*estilo.tamanho/100))
            tinta=r'\1c&H'+estilo.destaque[0]+'&' if estilo.cor_editada and estilo.cor else ''
            add(1,a,b,rf'{{\an5\pos(540,{y})\fs{size}{tinta}\bord3\shad1\fad(60,65)}}'+txt)
            continue
        if estilo.nome == 'impacto':
            txt=txt.upper()
            size=estilo.ajustar(txt,round(104*estilo.tamanho/100))
            cor=(estilo.destaque[0] if estilo.cor_editada and estilo.cor else '47D9FF') if hit else 'FFFFFF'
            add(1,a,b,rf'{{\an5\pos(540,{y})\fs{size}\1c&H{cor}&\bord5\shad2\fscx87\fscy87\t(0,100,\fscx100\fscy100)\fad(20,45)}}'+txt)
            continue
        size=estilo.ajustar(txt,round((108 if hit else 88)*estilo.tamanho/100))
        style=rf'{{\an5\move(530,{y+18},530,{y},0,105)\fs{size}\blur0.4\fscx95\fscy95\t(0,110,\fscx100\fscy100)\fad(45,50)}}'
        if hit:
            letra,linha=estilo.destaque
            width=min(630,int(len(txt)*size*.43))
            add(0,a,b,rf'{{\an7\pos({530-width//2},{y+size//2+6})\shad0\bord0\1c&H{linha}&\p1\fscx1\t(0,180,\fscx100)\fad(35,70)}}m 0 0 l {width} 0 {width-4} 8 -4 8')
            style+=rf'{{\1c&H{letra}&}}'
        add(1,a,b,style+txt)
    return ''.join(lines)
def render(folder,source,start,duration,words,dest,center=.5,shorten=False,follow=True, *, estilo=Estilo(), positions=None, vertical=None, zoom=100, perfil=None):
    ass=captions(words,duration,estilo)
    fontes=copiar_fonte(estilo.fonte,folder)
    (folder/'fala.ass').write_text(ass)
    pan=''
    if positions is None and follow and os.getenv('YUNET'):
        from foco import detect
        positions=detect(source,start,duration,str(Path(os.environ['YUNET']).resolve()),FF) if Path(source).is_absolute() else None
        if positions is None:
            absolute='concat:'+'|'.join(str(folder/x) for x in source.removeprefix('concat:').split('|'))
            positions=detect(absolute,start,duration,str(Path(os.environ['YUNET']).resolve()),FF)
    if positions:
        cmds=[]
        # Ao aproximar, posiciona o rosto no terço superior quando há margem.
        for i,x in enumerate(positions):
            y=positions[min(i+1,len(positions)-1)]
            cmds.append(f"{i*.2:.2f} crop x 'max(0,min(iw-ow,iw*({x:.6f}+({y-x:.6f})*min(1,5*t-{i}))-ow/2))';")
            if vertical:
                top=vertical[i]
                delta=vertical[min(i+1,len(vertical)-1)]-top
                cmds.append(f"{i*.2:.2f} crop y 'clip(ih*({top:.6f}+({delta:.6f})*min(1,5*t-{i}))-oh*.34,0,ih-oh)';")
        (folder/'follow.cmd').write_text(chr(10).join(cmds))
        pan='sendcmd=f=follow.cmd,'
    scale=zoom/100
    vf=f"fps=30,{pan}crop=w='trunc(min(iw,ih*9/16)/{scale}/2)*2':h='trunc(min(ih,iw*16/9)/{scale}/2)*2':x='clip(iw*({center})-ow/2,0,iw-ow)':y=0,scale=1080:1920:flags=lanczos,setsar=1,ass=fala.ass{fontes}"
    if perfil is not None:
        vf=vf.split(',ass=fala.ass')[0]
    jumps=[(x[1]+.42,y[0]-.44) for x,y in zip(words,words[1:]) if shorten and y[0]-x[1]>2.6]
    keep='*'.join(f'not(between(t,{a:.3f},{b:.3f}))' for a,b in jumps)
    video_jump=f",select='{keep}',setpts=N/30/TB" if jumps else ''
    audio_jump=f",aresample=48000,asetnsamples=n=1600:p=0,aselect='{keep}',asetpts=N/SR/TB" if jumps else ''
    seek=[]
    if Path(source).is_absolute():
        seek=['-ss',str(start),'-t',str(duration+.2)]
        start=0
    limites=['-filter_threads','2','-threads:v','2'] if os.getenv('CORTES_ECO') else []
    sp.run([FF,'-v','error','-nostdin','-y',*limites,*seek,'-i',source,
            '-map','0:v:0','-map','0:a:0','-vf',f'trim=start={start}:duration={duration},setpts=PTS-STARTPTS,{vf}{video_jump}',
            '-af',f'atrim=start={start}:duration={duration},asetpts=PTS-STARTPTS,afade=in:d=0.04,afade=out:st={max(0,duration-.09)}:d=0.08{audio_jump}',
            '-c:v','libx264','-threads','2' if os.getenv('CORTES_ECO') else '3','-preset','fast','-crf','16','-profile:v','high','-pix_fmt','yuv420p','-c:a','aac','-b:a','160k','-movflags','+faststart','processando.mp4'],cwd=folder,check=True)
    if jumps:
        def shift(t):
            return t-sum(max(0,min(b,t)-a) for a,b in jumps)
        words=[[shift(a),shift(b),s] for a,b,s in words]
        ass=captions(words,shift(duration),estilo)
    if fontes and not (dest.parent/'.fontes').exists():
        copiar_fonte(estilo.fonte,dest.parent)
    dest.with_suffix('.ass').write_text(ass)
    dest.with_suffix('.json').write_text(json.dumps(words,ensure_ascii=False,indent=1))
    if perfil is None:
        shutil.move(folder/'processando.mp4',dest.with_suffix('.mp4'))
    else:
        from montagem import finalizar
        shutil.move(folder/'processando.mp4',dest.with_suffix('.base.mp4'))
        finalizar(dest.parent.parent.parent,dest,estilo,perfil)
