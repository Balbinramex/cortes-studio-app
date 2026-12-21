"""Triagem local por aparência e movimento. Nenhum nome ou voz é inferido."""
import os, subprocess as sp, json
from pathlib import Path
import cv2 as cv
import numpy as np
cv.setNumThreads(2)

def norm(a):
    return a/(np.linalg.norm(a)+1e-6)

def features(im,row):
    # YuNet em 5 pontos. Normaliza tamanho, inclinação e luz para a comparação.
    x,y,w,h=row[:4]
    eyes=row[4:8].reshape(2,2)
    dx,dy=eyes[1]-eyes[0]
    rot=np.clip(np.degrees(np.arctan2(dy,dx)),-25,25)
    aff=cv.getRotationMatrix2D((float(x+w/2),float(y+h*.49)),float(rot),64/float(h))
    aff[:,2]+=[32-(x+w/2),32-(y+h*.49)]
    patch=cv.warpAffine(im,aff,(64,64),borderMode=cv.BORDER_REPLICATE)
    gray=cv.cvtColor(patch,cv.COLOR_BGR2GRAY)
    gray=cv.GaussianBlur(gray,(5,5),1.15)
    gy,gx=np.gradient(gray.astype('float32'))
    angle=np.floor((np.arctan2(gy,gx)%np.pi)*9/np.pi).astype(int)%9
    m=np.hypot(gy,gx)
    yy,xx=np.indices((64,64))
    v=np.bincount((angle+9*(xx//16+4*(yy//16))).ravel(),weights=m.ravel(),minlength=144)
    v=v.reshape(-1,9)
    v=(v/(np.linalg.norm(v,axis=1,keepdims=True)+1)).flatten()
    a=cv.resize(gray[:,8:56],(12,16),interpolation=cv.INTER_AREA).astype('float32')
    # Mesmo peso para variações de luz no rosto e gradientes locais.
    return np.r_[.8*norm((a-a.mean()).ravel()), .6*norm(v-v.mean())],gray

class Referencias:
    def __init__(self,paths,model=None,grupo=False):
        self.grupo=grupo
        model=model or os.getenv('YUNET') or (Path(os.getenv('CORTES_ENGINE',Path.home()/'.local/share/cortes-studio/engine'))/'assets/models/face_detection_yunet_2023mar.onnx')
        if not Path(model).is_file(): raise ValueError("Detector de rostos ausente.")
        self.net=cv.FaceDetectorYN.create(str(model),'',(640,360),.73)
        feats=[]
        for p in paths:
            data=np.fromfile(p,dtype=np.uint8)
            im=cv.imdecode(data,cv.IMREAD_COLOR) if data.size else None
            if im is None: raise ValueError('Confira o formato da foto. Use JPEG, PNG ou WebP.')
            ratio=min(1.,640/max(im.shape[:2]))
            im=cv.resize(im,None,fx=ratio,fy=ratio,interpolation=cv.INTER_AREA)
            found=self.faces(im,True)
            if len(found)!=1: raise ValueError("Escolha uma foto nítida com apenas um rosto.")
            r=found[0]
            feats.append(features(im,r)[0])
            flip=cv.flip(im,1)
            others=self.faces(flip,True)
            if len(others)==1: feats.append(features(flip,others[0])[0])
        if not feats: raise ValueError('Escolha uma referência.')
        self.bank=np.array(feats)
    def faces(self,im,ref=False):
        h,w=im.shape[:2]
        self.net.setInputSize((w,h))
        results=self.net.detect(im)[1]
        if results is None:return []
        return [f for f in results if f[2]>=min(w,h)*.06 and f[3]>=(38 if ref else max(28,h*.062)) and f[1]+f[3]*.5<h*.88]
    def sample(self,im):
        h,w=im.shape[:2]
        detections=self.faces(im)
        matches=[]
        for r in detections:
            x=(r[0]+r[2]/2)/w
            if self.grupo:
                if not .04 <= x <= .96: continue
            elif not .10<=x<=.90 or (h>w and abs(x-.5)>.195):
                continue
            v,patch=features(im,r)
            sim=float(max(self.bank@v))
            matches.append((sim,float(x),float(r[3]/h),patch,float((r[1]+r[3]/2)/h)))
        if not matches:return (0.,.5,False,None,.5)
        matches.sort(key=lambda v:v[0],reverse=True)
        s,x,size,patch,y=matches[0]
        if self.grupo:
            # Um plano compartilhado só conta quando a melhor referência se destaca.
            if len(matches)>1 and not destaque(s,matches[1][0]):
                return 0.,.5,True,None,.5
            return s,x,False,patch,y
        other=any(z[2]>.68*size and .16<z[1]<.84 and abs(z[1]-x)>.065 for z in matches[1:])
        return s,x,other,patch,y

def destaque(melhor, segundo):
    return melhor>=.54 and melhor-segundo>=.075


def trajeto(rows, inicio, duracao, eixo=1):
    """Interpola o centro do alvo a 5 Hz sem recorrer ao maior rosto da cena."""
    base=int(inicio)
    pontos=[(i+.5+base-inicio,row[eixo]) for i,row in enumerate(rows)
            if row[0]>=.475 and not row[2]]
    if not pontos:
        return []
    t,x=zip(*pontos)
    # Descarta uma troca isolada de lado, mas mantém as mudanças de plano.
    centros=list(x)
    for i in range(1,len(x)-1):
        if abs(x[i-1]-x[i+1])<.10 and abs(x[i]-x[i-1])>.18:
            centros[i]=(x[i-1]+x[i+1])/2
    grid=np.arange(0,duracao,.2)
    pos=np.interp(grid,t,centros)
    for i in range(1,len(t)):
        if abs(centros[i]-centros[i-1])>.28:
            dentro=(grid>t[i-1]) & (grid<t[i])
            pos[dentro]=np.where(grid[dentro]<(t[i-1]+t[i])/2,centros[i-1],centros[i])
    return pos.tolist()


def frames(path,ff,start=0,duration=None,fast=True):
    """Amostras no tempo da mídia, mantendo a rotação e a proporção."""
    stream=str(path).startswith('concat:')
    cmd=[ff,'-nostdin','-v','error','-threads','2']
    if fast: cmd+=['-skip_frame','nokey']
    if not stream:cmd+=['-ss',str(start)]
    cmd+=['-i',str(path)]
    if stream:cmd+=['-ss',str(start)]
    if duration:cmd+=['-t',str(duration)]
    cmd+=['-an','-sn','-map','0:v:0','-vf','fps=1:start_time=0,scale=640:640:force_original_aspect_ratio=decrease:flags=fast_bilinear','-c:v','ppm','-f','image2pipe','-']
    with sp.Popen(cmd,stdout=sp.PIPE) as proc:
        try:
            while True:
                sig=proc.stdout.readline()
                if not sig:break
                if sig.strip()!=b'P6':raise ValueError('Amostra de vídeo inválida.')
                w,h=map(int,proc.stdout.readline().split())
                if proc.stdout.readline().strip()!=b'255' or max(w,h)>640: raise ValueError('Resolução de amostra inválida.')
                img=np.frombuffer(proc.stdout.read(w*h*3),dtype=np.uint8).reshape(h,w,3)
                yield cv.cvtColor(img,cv.COLOR_RGB2BGR)
            if proc.wait(): raise RuntimeError('Falha na leitura do vídeo.')
        finally:
            if proc.poll() is None:proc.terminate()

def medir(ref,frames,check=lambda:None):
    samples=[]
    prev=None
    for im in frames:
        check()
        s,x,other,g,y=ref.sample(im)
        mov=False
        if g is not None and prev is not None and s>=.44 and abs(prev[1]-x)<.22:
            delta=cv.absdiff(prev[0],g)
            mouth=float(delta[40:57,17:47].mean())
            forehead=float(delta[5:19,17:47].mean())
            mov=mouth>6 and mouth>.5*forehead
        prev=(g,x) if g is not None and s>=.44 else None
        samples.append((round(s,3),round(x,3),other,mov,round(y,3)))
    return samples

def criterio(rows):
    n=len(rows)
    ok=[i for i,(s,x,other,mov,*_) in enumerate(rows) if s>=.475 and not other]
    strong=sum(rows[i][0]>=.58 for i in ok)
    motion=sum(rows[i][3] for i in ok)
    competing=sum(row[2] for row in rows)
    why=''
    if not ok or len(ok)<max(4,.41*n) or strong<max(2,.12*n): why='pouca semelhança'
    elif competing>max(1,.22*n):why='mais de um rosto em destaque'
    elif motion<max(2,.12*n):why='movimento insuficiente'
    elif ok[0]>3 or n-1-ok[-1]>3 or max(np.diff(ok),default=0)>6: why='mudança de cena'
    return dict(passou=not why,motivo=why,segundos=n,semelhantes=len(ok),movimento=motion,
                centro=round(float(np.median([rows[i][1] for i in ok])),4) if ok else .5)

def zonas(rows):
    # Não atravesse uma troca de palestrante prolongada.
    prev=begin=None
    for i,(s,x,other,mov,*_) in enumerate(rows):
        if s<.475 or other:continue
        if prev is not None and i-prev>6:
            if prev+1-begin>=7:yield begin,prev+1
            begin=None
        if begin is None:begin=i
        prev=i
    if begin is not None and prev+1-begin>=7:yield begin,prev+1
