"""Metadados da fila. A nota descreve o texto e as pausas, sem prever visualizações."""
import json, re, subprocess as sp, math, os
from pathlib import Path
from motion import FF,groups

def texto(words):
    return re.sub(r"\s+([!?,.:;])", r"\1", " ".join(x[2] for x in words)).strip()

def sugerir(words):
    fala=texto(words)
    frases=[x.strip() for x in re.split(r'(?<=[.?!])\s+',fala) if x.strip()]
    gancho=frases[0] if frases else fala
    pergunta=bool(re.match(r'^(como|por que|qual|quem|quando|onde|o que|será que|você (?:sabia|sabe|já))\b',gancho,re.I))
    if pergunta and ',' in gancho and not gancho.endswith('?'):
        partes=re.split(r',\s+(?=(?:é |são |tem |mas |então ))',gancho,1,flags=re.I)
        if len(partes)>1: gancho=partes[0].rstrip(',.')+'?'
    if len(gancho)>105:
        gancho=gancho[:100].rsplit(' ',1)[0].rstrip('.,:')+'…'
    titulo=gancho[0].upper()+gancho[1:] if gancho else "Trecho para revisar"
    if titulo.endswith('?'):
        cta='Como você responderia a essa pergunta?'
    elif re.search(r'\b(passos?|aprend[ae]|teste|estratégia|método|prática|comece)\b',fala,re.I):
        cta='Qual é o primeiro passo que você consegue dar hoje?'
    else: cta='Que experiência sua você lembrou ao ouvir isso?'
    extra=''
    if len(frases)>2 and len(frases[-1])>28 and len(frases[-1])<140 and frases[-1].lower()!=titulo.lower():
        extra='\n\n'+frases[-1]
    return titulo,titulo+extra+'\n\n'+cta

def nota(words,duration):
    texto_inicial=texto(words)[:115]
    forte=re.match(r'^(o que|como|quem|por que|qual|quando|sabe|imagina|você)\b',texto_inicial,re.I)
    pausa=sum(max(0,b[0]-a[1]-.55) for a,b in zip(words,words[1:]))
    taxa=len(texto(words).split())/max(.1,duration)
    abertura=30 if '?' in texto_inicial else 25 if forte else 13
    fim=25 if words[-1][2].endswith(('.','!')) else 10
    ritmo=max(0,25-round(2*pausa)-round(8*max(0,1.6-taxa,taxa-3.9)))
    tamanho=max(0,20-round(max(0,24-duration,duration-46)*.8))
    return [abertura,fim,ritmo,tamanho]

def tempo(t):
    n=max(0,round(t*1000))
    return f'{n//3600000:02}:{n//60000%60:02}:{n//1000%60:02},{n%1000:03}'

def indexar(dest,label,inicio=0.0,metodo='Local',demo=False,custom=()):
    mp4=dest.with_suffix('.mp4')
    words=json.loads(dest.with_suffix('.json').read_text())
    duration=float(sp.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',str(mp4)],text=True))
    if not words or not math.isfinite(duration) or duration<=0: raise ValueError('Corte vazio')
    title,copy=sugerir(words)
    if len(custom)==2: title,copy=custom
    scores=nota(words,duration)
    # Os tempos do SRT acompanham a fala. O ASS mantém o tratamento animado.
    gs=list(groups(words))
    pts=[row[0][0] for row in gs]+[duration]
    for k in range(len(gs)-1,-1,-1): pts[k]=max(0,min(pts[k],pts[k+1]-.4))
    for k in range(1,len(gs)): pts[k]=min(duration,max(pts[k],pts[k-1]+.35))
    cues=[]
    for k,row in enumerate(gs):
        a=pts[k]; b=min(pts[k+1],max(a+.54,row[-1][1]+.38))
        if b-a>=.04: cues.append(dict(start=round(a,3),end=round(b,3),text=texto(row)))
    dest.with_suffix('.srt').write_text(''.join(f"{i}\n{tempo(x['start'])} --> {tempo(x['end'])}\n{x['text']}\n\n" for i,x in enumerate(cues,1)))
    sp.run([FF,'-nostdin','-v','error','-y','-ss',str(min(1.6,duration/3)),'-i',str(mp4),'-frames:v','1','-vf','scale=270:480','-q:v','3',str(dest.with_suffix('.jpg'))],check=True)
    meta=dict(title=title,copy=copy,scores=scores,duration=duration,source=label,offset=inicio,method=metodo,demo=demo,cues=cues)
    tmp=dest.with_suffix('.meta.tmp')
    tmp.write_text(json.dumps(meta,ensure_ascii=False))
    tmp.replace(dest.with_suffix('.meta.json'))
    return meta
