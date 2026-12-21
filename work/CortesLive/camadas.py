"""Efeitos não destrutivos em cima de um corte vertical já legendado."""
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
import subprocess as sp,json,sys,os,shutil,math,re
from motion import FF,header,clock
from estilos import Estilo, copiar_fonte, fonte_da_sessao
from banco import buscar,salvar,listar

def escrever(path,texto,a,b,y,estilo=Estilo()):
    msg=' '.join(re.sub(r'[{}\\]','',texto).upper().split())
    if not msg or len(msg)>24:raise ValueError('Use até 24 caracteres no lettering.')
    size=min(355,round(995/max(1,sum(.34 if c in "IÍ !'|." else 1.04 if c in "WM" else .72 for c in msg))))
    if estilo.fonte:
        size=estilo.ajustar(msg,size)
    # Um filete antecede a tipografia e se expande em 240 ms.
    def linha(z,s):return f'Dialogue: {z},{clock(a)},{clock(b)},Voz,,0,0,0,,{s}\n'
    style=rf'{{\an5\move(505,{y+52},536,{y},0,240)\fs{size}\b1\i1\1c&HE8FF91&\3c&H241407&\shad3\bord2.2\fscx91\fscy91\t(0,240,\fscx100\fscy100)\fad(90,145)}}'
    barra=rf'{{\an7\pos(72,{y+round(size*.45)})\p1\1c&HDCDE40&\bord0\shad0\fscx1\t(0,240,\fscx100)\fad(30,165)}}m 0 0 l 933 0 931 7 -2 7'
    fundo=''
    for top in range(0,1140,8):
        opacity=.83*max(0,min(1,(y+310-top)/212,(top-y+310)/212 if y>290 else 1))
        if opacity<.015:continue
        fade=round(255*(1-opacity))
        fundo+=linha(0,rf'{{\an7\pos(0,{top})\p1\1c&H211003&\1a&H{fade:02X}&\bord0\shad0\fad(90,145)}}m 0 0 l 1080 0 1080 8 0 8')
    if estilo.fonte:
        style=style.replace(r'\b1\i1','')
    path.write_text(estilo.cabecalho(header)+fundo+linha(1,barra)+linha(2,style+msg))

def mascara(src,a,n,d):
    import numpy as np,cv2,onnxruntime as ort
    model=Path(os.getenv('CORTES_ENGINE',Path.home()/'.local/share/cortes-studio/engine'))/'assets/models/selfie_multiclass_256x256.onnx'
    if not model.is_file():raise ValueError('Modelo de recorte ausente. Desative a máscara para usar o texto na frente.')
    opts=ort.SessionOptions()
    opts.intra_op_num_threads=3
    opts.log_severity_level=3
    cv2.setNumThreads(1)
    session=ort.InferenceSession(str(model),opts,providers=['CPUExecutionProvider'])
    key=session.get_inputs()[0].name
    prev=None
    good=0
    cmd=[FF,'-v','error','-nostdin','-threads','2','-ss',str(a),'-i',str(src),'-frames:v',str(n),'-vf','fps=30,scale=256:256:flags=area','-pix_fmt','rgb24','-f','rawvideo','-']
    with sp.Popen(cmd,stdout=sp.PIPE,cwd=d) as child, (d/'alpha.raw').open('wb') as f:
        for _ in range(n):
            frame=child.stdout.read(256*256*3)
            if len(frame)!=256*256*3:
                if prev is None:break
                mat=prev
            else:
                img=np.frombuffer(frame,np.uint8).reshape(1,256,256,3).astype('float32')/127.5-1
                pred=session.run(None,{key:img})[0][0]
                prob=np.exp(pred-pred.max(axis=2,keepdims=True))
                mat=1-prob[:,:,0]/prob.sum(axis=2)
                mat=cv2.GaussianBlur(np.clip((mat-.48)*3.0+.5,0,1),(3,3),.62)
                if prev is not None:mat=.85*mat+.15*prev
                prev=mat
            good+=int(.012<mat.mean()<.94)
            f.write((mat*255).astype(np.uint8).tobytes())
        if child.wait() or good<n*.52:raise ValueError('Não encontrei uma pessoa nítida nesse trecho. Ajuste o momento ou desligue a máscara.')

def render(src,dest,inicio,duracao,texto='',foto=None,profundo=False,y=255,copy=None):
    src=src.resolve(strict=True)
    dest=dest.resolve()
    dest.parent.mkdir(parents=True,exist_ok=True)
    if dest.with_suffix('.mp4').exists():raise ValueError('O destino já existe. O original foi preservado.')
    meta=json.loads(src.with_suffix('.meta.json').read_text())
    total=meta['duration']
    a=round(float(inicio)*30)/30
    n=min(round(float(duracao)*30),round((total-a)*30))
    b=a+n/30
    y=int(y)
    if not 0<=a<total or not 9<=n<=360 or not 120<=y<=950:raise ValueError('Escolha um trecho entre 0,3 e 12 segundos dentro do corte.')
    if profundo and foto:raise ValueError('Use a máscara em um trecho sem B-roll.')
    if not texto.strip() and not foto:raise ValueError('Selecione uma foto ou escreva um lettering.')
    with TemporaryDirectory(dir=dest.parent) as temp:
        d=Path(temp)
        fonte=fonte_da_sessao(src.parent)
        fontes=copiar_fonte(fonte,d)
        inputs=['-threads','2','-i',str(src)]
        filters=['[0:v]setpts=PTS-STARTPTS,fps=30,setsar=1,format=yuv420p[base]']
        last='base'
        if foto:
            if not src.with_suffix('.ass').exists():raise ValueError('Falta a legenda ASS do corte.')
            shutil.copyfile(src.with_suffix('.ass'),d/'voz.ass')
            inputs+=['-i',foto['path']]
            filters.append(f"[1:v]scale=2160:3840:force_original_aspect_ratio=increase,crop=2160:3840,setsar=1,zoompan=z='1+0.055*on/{n}':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d={n}:s=1080x1920:fps=30,format=yuv420p,eq=brightness=-0.055,setpts=PTS+{a}/TB,ass=voz.ass{fontes}[pic]")
            filters.append(f"[base][pic]overlay=enable='gte(t,{a})*lt(t,{b})':eof_action=pass:repeatlast=0[insert]")
            last='insert'
        if texto.strip():
            escrever(d/'titulo.ass',texto,a,b,y,Estilo(fonte=fonte))
            if profundo:
                mascara(src,a,n,d)
                inputs+=['-f','rawvideo','-pix_fmt','gray','-video_size','256x256','-framerate','30','-i','alpha.raw']
                filters+= [f'[{last}]split=2[plate][orig]', f'[plate]ass=titulo.ass{fontes}[let]',
                           f'[orig]trim=start_frame={round(a*30)}:end_frame={round(a*30)+n},setpts=PTS-STARTPTS[rec]',
                           f'[{2 if foto else 1}:v]scale=1080:1920:flags=bilinear,format=gray[matte]',
                           f'[rec][matte]alphamerge=shortest=1,setpts=PTS+{a}/TB[front]',
                           f"[let][front]overlay=eof_action=pass:repeatlast=0:enable='gte(t,{a})*lt(t,{b})'[out]"]
            else:filters.append(f'[{last}]ass=titulo.ass{fontes}[out]')
            last='out'
        cmd=[FF,'-hide_banner','-nostdin','-v','error','-filter_complex_threads','2',*inputs,'-filter_complex',';'.join(filters),'-map','['+last+']','-map','0:a:0','-map_metadata','-1','-map_chapters','-1','-c:v','libx264','-crf','18','-preset','veryfast','-threads','4','-pix_fmt','yuv420p','-c:a','copy','-movflags','+faststart','video.mp4']
        sp.run(cmd,cwd=d,check=True)
        info=json.loads(sp.check_output(['ffprobe','-v','error','-of','json','-show_entries','stream=codec_type,duration,width,height','video.mp4'],cwd=d))
        streams={s['codec_type']:s for s in info['streams']}
        if any(abs(float(streams[k]['duration'])-total)>.14 for k in ('audio','video')) or streams['video']['width']!=1080 or streams['video']['height']!=1920:
            raise ValueError('Falha na validação do vídeo. O original foi preservado.')
        sp.run([FF,'-v','error','-ss',str(a+(b-a)/2),'-i','video.mp4','-frames:v','1','-vf','scale=270:480','video.jpg'],cwd=d,check=True)
        meta['title']+=' · Edição'
        if copy is not None:meta['copy']=copy
        meta.setdefault('layers',[]).append(dict(start=a,end=b,text=texto,depth=profundo,y=y,photo=foto))
        meta['method']='Edição visual'
        copiar_fonte(fonte,dest.parent)
        for ext in ['.json','.srt','.ass']:
            if src.with_suffix(ext).is_file():shutil.copy2(src.with_suffix(ext),dest.with_suffix(ext))
        for ext in ['.mp4','.jpg']:(d/('video'+ext)).rename(dest.with_suffix(ext))
        (d/'meta').write_text(json.dumps(meta,ensure_ascii=False,indent=2))
        (d/'meta').rename(dest.with_suffix('.meta.json'))
    return dest.with_suffix('.mp4')

def cli(cmd,root,*args):
    root=Path(root).resolve()
    folder=root/'Banco de imagens'
    if cmd=='buscar':return buscar(folder,args[0])
    if cmd=='salvar':return [salvar(folder,Path(args[0]))]
    if cmd=='listar':return listar(folder)
    if cmd=='render':
        path,start,dur,text,photo,depth,y,copy=args
        src=Path(path).resolve(strict=True)
        if src.parent.parent!=root/'Meus Cortes' or src.suffix!='.mp4':raise ValueError('Escolha um corte da fila.')
        import time
        dest=root/'Meus Cortes'/(time.strftime('%Y%m%d-%H%M%S')+'-'+uuid4().hex[:7])/'corte-001'
        image=salvar(folder,Path(photo)) if photo else None
        return str(render(src,dest,start,dur,text,image,depth=='1',y,copy))
    raise ValueError('Ação desconhecida.')

if __name__=='__main__':
    try:print(json.dumps({'value':cli(*sys.argv[1:])},ensure_ascii=False))
    except Exception as e:
        import traceback
        traceback.print_exc(file=sys.stderr)
        print(json.dumps({'error':str(e)[:190] if isinstance(e,ValueError) else 'Falha ao buscar ou renderizar. Confira a conexão e os arquivos do projeto.'},ensure_ascii=False))
        sys.exit(1)
