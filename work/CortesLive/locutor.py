"""Referência acústica opcional. Sinal para revisão, sem atribuição automática."""
from pathlib import Path
import hashlib,os,subprocess as sp
from functools import lru_cache
import numpy as np
from motion import FF

MODELO='wespeaker_en_voxceleb_resnet34_LM.onnx'
HASH='ce2c5db3fb2c438f1d58de35577c951bc27ea0d41ef74968de4a480a1a59e39b'

def caminho():
    return Path(os.environ.get('CORTES_VOZ',Path.home()/'.cortes-studio'/MODELO))

def instalar():
    from urllib.request import urlopen
    from tempfile import NamedTemporaryFile
    destino=caminho()
    if destino.exists():
        if hashlib.sha256(destino.read_bytes()).hexdigest()!=HASH:raise ValueError('Modelo existente diferente. Confira a pasta de modelos.')
        return 'Modelo de voz disponível.'
    url='https://huggingface.co/csukuangfj/speaker-embedding-models/resolve/7829dca2f727a909e19d85983779c16db91a8f98/'+MODELO
    with urlopen(url,timeout=90) as resposta:dados=resposta.read(90_000_000)
    if hashlib.sha256(dados).hexdigest()!=HASH:raise ValueError('Download incompleto ou modelo diferente.')
    destino.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    with NamedTemporaryFile(dir=destino.parent,delete=False) as tmp:tmp.write(dados)
    Path(tmp.name).replace(destino)
    return 'Modelo de voz instalado.'

def audio(path,d=12,hz=16000):
    b=sp.check_output([FF,'-v','error','-nostdin','-i',str(path),'-t',str(d),'-vn','-ar',str(hz),'-ac','1','-f','s16le','-'],timeout=100)
    return np.frombuffer(b,dtype='<i2').astype('float32')

@lru_cache(maxsize=1)
def rede():
    import onnxruntime as ort
    if hashlib.sha256(caminho().read_bytes()).hexdigest()!=HASH:raise ValueError('Modelo acústico incorreto.')
    opt=ort.SessionOptions()
    opt.intra_op_num_threads=opt.inter_op_num_threads=1
    return ort.InferenceSession(str(caminho()),opt,providers=['CPUExecutionProvider'])

def vetor(path):
    return assinatura(audio(path))

def assinatura(x):
    import kaldi_native_fbank as knf
    if len(x)<48000 or np.std(x)<60:raise ValueError('Escolha pelo menos 3 segundos de voz audível.')
    config=knf.FbankOptions()
    config.frame_opts.dither=0
    config.mel_opts.num_bins=80
    f=knf.OnlineFbank(config)
    f.accept_waveform(16000,x.tolist())
    mat=np.array([f.get_frame(i) for i in range(f.num_frames_ready)],dtype='float32')
    mat-=mat.mean(axis=0)
    v=rede().run(None,{'feats':mat[None]})[0][0]
    return v/(np.linalg.norm(v)+1e-9)


# Semelhança acústica é uma pista para revisão, não confirmação de identidade.
def alvo(perfil):
    if not perfil.get('voz') or perfil.get('filtrar_voz') is False:return None
    try:
        return vetor(perfil['voz'])
    except Exception as exc:
        raise SystemExit('Filtro de voz indisponível. Confira o modelo e a referência ou desative o filtro em Perfis.') from exc

def blocos_voz(path,referencia,duracao,check,inicio=0):
    cmd=[FF,'-v','error','-nostdin','-i',str(path),'-ss',str(inicio),'-t',str(duracao),
         '-vn','-ar','16000','-ac','1','-f','s16le','-']
    with sp.Popen(cmd,stdout=sp.PIPE,stderr=sp.DEVNULL) as proc:
        try:
            t=0
            while t<duracao:
                check()
                # Preserve pelo menos três segundos na última janela.
                janela=3 if duracao-t>=6 else duracao-t
                raw=proc.stdout.read(max(1,round(janela*16000))*2)
                if not raw:break
                x=np.frombuffer(raw,dtype='<i2').astype('float32')
                fim=min(duracao,t+len(x)/16000)
                sim=-1 if len(x)<48000 or np.std(x)<60 else float(referencia@assinatura(x))
                yield t,fim,sim
                t=fim
        except BaseException:
            if proc.poll() is None:proc.kill()
            raise
        if proc.wait()!=0:raise ValueError('Áudio incompleto na análise de voz.')

def intervalos_voz(blocos,minimo=9):
    inicio=None
    for a,b,s in blocos:
        if inicio is not None and a>fim+.05:
            if fim-inicio>=minimo:yield inicio,fim
            inicio=None
        if s>=.24:
            if inicio is None:inicio=a
            fim=b
        elif inicio is not None:
            if fim-inicio>=minimo:yield inicio,fim
            inicio=None
    if inicio is not None and fim-inicio>=minimo:yield inicio,fim

def fala_compativel(falas,blocos,offset,gatilhos):
    """Nunca una pessoas separadas por uma janela incompatível."""
    from palavras import ocorrencias
    candidatas=[]
    for a,b in intervalos_voz(blocos):
        trecho=[x for x in falas if offset+a<=x[0] and x[1]<=offset+b+.001]
        if not trecho:continue
        termos=list(dict.fromkeys(n for _,_,n in ocorrencias(trecho,gatilhos or {})))
        if gatilhos and not termos:continue
        if not gatilhos and len(trecho)!=len(falas):continue
        candidatas.append((trecho,termos))
    return max(candidatas,key=lambda v:len(v[0]),default=([],[]))

def comparar(ref,base):
    sim=float(vetor(ref)@vetor(base))
    return f'Semelhança de voz {sim:.2f} de 1 · confirme ouvindo o trecho'

def angulos(a,b,hz=8000):
    # As câmeras devem estar sincronizadas, com um microfone isolado por pessoa.
    blocos=min(len(a),len(b))//hz
    out=[];lado=False
    for i in range(blocos):
        x,y=(np.std(v[i*hz:(i+1)*hz]) for v in (a,b))
        if y>max(130,1.65*x):lado=True
        if x>max(130,1.65*y):lado=False
        if lado:
            if out and out[-1][1]==i:out[-1][1]+=1
            else:out.append([i,i+1])
    return [(x,y) for x,y in out if y-x>=2]

def multicamera(a,b,dest):
    from montagem import duracao,executar,codificar
    d=min(duracao(a),duracao(b))
    if not 3<=d<=1800:raise ValueError('Use câmeras sincronizadas com 3 segundos a 30 minutos.')
    mudancas=angulos(audio(a,d,8000),audio(b,d,8000))
    if not mudancas:raise ValueError('Sem alternância clara. Use um microfone separado em cada câmera.')
    usar='+'.join(f'between(t,{i},{j})' for i,j in mudancas)
    comp='scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30'
    vf=f"[0:v]{comp}[a];[1:v]{comp}[b];[a][b]overlay=enable='{usar}'[v];[0:a][1:a]amix=inputs=2:duration=shortest:normalize=1[audio]"
    executar(['-i',str(a),'-i',str(b),'-filter_complex',vf,'-map','[v]','-map','[audio]','-t',str(d),*codificar(),str(dest)],dest.parent)
    return len(mudancas)
