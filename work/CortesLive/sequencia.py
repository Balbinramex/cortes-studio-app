"""Montagem de takes com marcação na gravação original e legendas revisáveis."""
import os, json, tempfile, subprocess as sp, re, shutil
from pathlib import Path
from motion import FF,clock,header
from editorial import indexar,tempo
def animar(cues):
    ass=[header]
    def draw(layer,a,b,body):
        ass.append(f"Dialogue: {layer},{clock(a)},{clock(b)},Voz,,0,0,0,,{body}\n")
    for cue in cues:
        a,b,txt,hot=cue
        txt=re.sub(r'[{}\\\r\n]','',txt)
        ratio=sum(0.33 if c in ' ilí.,:!t' else 0.88 if c in 'WwmM' else 0.64 for c in txt)
        sz=min(101 if hot else 84,int(858/max(1,ratio)))
        x,y=521,1250
        if hot:
            w=min(570,int(sz*ratio*.61))
            draw(1,a,b,rf'{{\an7\pos({x-w//2},{y+sz//2+3})\1c&HDDDE40&\p1\shad0\bord0\fscx1\t(0,180,\fscx100)\fad(20,65)}}m 0 0 l {w} 0 {w-6} 7 -6 7')
        tag=r'\1c&HECFF89&' if hot else r'\1c&HFFFFFF&'
        draw(2,a,b,rf'{{\an5\move({x},{y+14},{x},{y},0,95)\fs{sz}\bord3\3c&H110905&\3a&H30&\shad3\blur0.55\fscx96\fscy96\t(0,105,\fscx100\fscy100)\fad(30,42){tag}}}'+txt)
    return ''.join(ass)

def montar(dest,spans,titulo,copy,evento,seguir=False):
    dest.parent.mkdir(exist_ok=True,parents=True)
    motion={}
    inputs=[]; filters=[]; refs=[]; cues=[]; cursor=0; orig=[]
    for i,(p,a,b,zoom,bites) in enumerate(spans):
        p=Path(p).resolve(strict=True)
        n=round((b-a)*30)
        if n<=0 or a<0 or zoom<1: raise ValueError('Intervalo inválido.')
        dur=n/30
        inputs.extend(['-threads','2','-ss',str(a),'-t',str(dur+.10),'-i',str(p)])
        w=2*int(540*zoom); h=2*int(960*zoom)
        crop="crop=1080:1920"
        if seguir and os.getenv('YUNET'):
            from foco import detect
            positions=detect(str(p),a,dur,os.environ['YUNET'],FF)
            if positions:
                cmds=[]
                for k,x in enumerate(positions):
                    y=positions[min(k+1,len(positions)-1)]
                    cmds.append(f"{k*.2:.2f} crop@track{i} x 'clip(iw*({x:.6f}+({y-x:.6f})*clip(t*5-{k},0,1))-ow/2,0,iw-ow)';")
                motion[i]='\n'.join(cmds)
                crop=f"sendcmd=f=pan{i}.cmd,crop@track{i}=1080:1920"
        filters.append(f'[{i}:v:0]setpts=PTS-STARTPTS,fps=30,trim=end_frame={n},setpts=N/(30*TB),scale={w}:{h}:force_original_aspect_ratio=increase:flags=bicubic,{crop},setsar=1,format=yuv420p[v{i}]')
        filters.append(f'[{i}:a:0]aresample=48000,atrim=duration={dur},asetpts=PTS-STARTPTS,apad=whole_dur={dur},atrim=duration={dur},afade=t=in:d=0.009,afade=t=out:st={dur-.015}:d=0.014[a{i}]')
        refs.append(f'[v{i}][a{i}]')
        for j,(at,txt) in enumerate(bites):
            t=cursor+max(0,at-a)
            end=cursor+(min(dur,bites[j+1][0]-a) if j+1<len(bites) else dur)
            if end-t<.15: raise ValueError(txt)
            cues.append([round(t,3),round(end,3),txt.lstrip('*'),txt.startswith('*')])
        orig.append(dict(file=p.name,start=a,end=round(a+dur,4),zoom=zoom))
        cursor+=dur
    filters.append(''.join(refs)+f'concat=n={len(spans)}:v=1:a=1[v][a]')
    filters.append('[v]ass=voz.ass[out]')
    filters.append(f'[a]highpass=f=65,volume=-0.9dB,alimiter=limit=0.84:level=false:latency=1,afade=t=out:st={cursor-.12}:d=0.11[audio]')
    with tempfile.TemporaryDirectory(dir=dest.parent) as temp:
        t=Path(temp)
        for i,m in motion.items():(t/f"pan{i}.cmd").write_text(m)
        (t/'voz.ass').write_text(animar(cues))
        sp.run([FF,'-nostdin','-v','warning','-filter_complex_threads','2',*inputs,'-filter_complex',';'.join(filters),'-map','[out]','-map','[audio]','-map_metadata','-1','-map_chapters','-1','-c:v','libx264','-threads','4','-pix_fmt','yuv420p','-preset','veryfast','-crf','18','-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709','-c:a','aac','-b:a','192k','-movflags','+faststart','video.mp4'],cwd=t,check=True)
        dest.with_suffix('.json').write_text(json.dumps([v[:3] for v in cues],ensure_ascii=False))
        shutil.move(t/'voz.ass',dest.with_suffix('.ass'))
        shutil.move(t/'video.mp4',dest.with_suffix('.mp4'))
        meta=indexar(dest,evento,orig[0]['start'],'Revisão de imagem e voz',custom=(titulo,copy))
        meta['cues']=[dict(start=a,end=b,text=s) for a,b,s,_ in cues]
        meta['takes']=orig
        dest.with_suffix('.srt').write_text(''.join(f'{i}\n{tempo(a)} --> {tempo(b)}\n{s}\n\n' for i,(a,b,s,_) in enumerate(cues,1)))
        aux=dest.with_suffix('.tmp')
        aux.write_text(json.dumps(meta,ensure_ascii=False,indent=1))
        aux.replace(dest.with_suffix('.meta.json'))
        print(dest.name,meta['duration'],round(cursor,2),flush=True)
