"""Acompanha o rosto mais visível em uma câmera de palco, sem identificação."""
from pathlib import Path
import subprocess as sp, sys
import cv2, numpy as np
cv2.setNumThreads(2)
def detect(source,offset,duration,model,ff):
    detector=cv2.FaceDetectorYN.create(model,'',(640,360),.63)
    pos=[]
    media=['-ss',str(offset),'-i',source] if Path(source).is_absolute() else ['-i',source,'-ss',str(offset)]
    with sp.Popen([ff,'-v','error','-threads','2',*media,'-t',str(duration),'-an','-vf','fps=5,scale=640:360','-f','rawvideo','-pix_fmt','bgr24','-'],stdout=sp.PIPE) as p:
        while True:
            raw=p.stdout.read(640*360*3)
            if not raw: break
            img=np.frombuffer(raw,np.uint8).reshape((360,640,3))
            faces=detector.detect(img)[1]
            picks=[f for f in faces if 0<f[1]+f[3]/2<255 and f[2]>16] if faces is not None else []
            if picks:
                f=max(picks,key=lambda f:f[2]*f[3]*f[-1])
                pos.append(float((f[0]+.5*f[2])/640))
            else: pos.append(np.nan)
        if p.wait(): raise RuntimeError('Falha na análise de rosto.')
    p=np.array(pos); ok=np.isfinite(p)
    if not ok.any(): return []
    p=np.interp(np.arange(len(p)),np.where(ok)[0],p[ok])
    z=np.pad(p,(2,2),mode='edge')
    m=np.array([np.median(z[i:i+5]) for i in range(len(p))])
    sm=np.convolve(np.pad(m,(2,2),mode='edge'),np.array([1,2,3,2,1])/9,mode='valid')
    return sm.tolist()
if __name__=='__main__':
    v=detect(sys.argv[1],float(sys.argv[2]),float(sys.argv[3]),sys.argv[4],sys.argv[5])
    for i in range(0,len(v),5):print(i/5,[round(t,3) for t in v[i:i+5]])
