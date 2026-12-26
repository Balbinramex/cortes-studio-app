"""Sincronização local por palavra. Não envia áudio a serviços externos."""
from difflib import SequenceMatcher
from functools import lru_cache
from pathlib import Path
import subprocess
import os, re, tempfile, threading, unicodedata

_lock = threading.Lock()


def chave(s):
    return re.sub('[^a-z0-9]', '', unicodedata.normalize('NFKD',s.casefold()))


@lru_cache(maxsize=4)
def _ouvir(video, mtime, duracao, modelo):
    from live import listen
    with tempfile.TemporaryDirectory() as pasta:
        return listen(Path(pasta),[],0,modelo,file=video,limit=duracao)


def evidencias(base, duracao, modelo=None):
    from curadoria import ler
    original=ler(base.with_suffix('.json')) or []
    if original and all(len(t.split())==1 and a<b for a,b,t in original):
        return original
    video=base.with_suffix('.base.mp4')
    if not video.is_file():
        video=base.with_suffix('.mp4')
    modelo=Path(modelo or os.getenv('MODELO_CORTES') or Path(__file__).with_name('rapido.bin'))
    if not 0<duracao<=600:
        return original
    try:
        with _lock:
            return _ouvir(video.resolve(), video.stat().st_mtime_ns, duracao, modelo.resolve()) or original
    except (OSError, RuntimeError, ValueError, ImportError, subprocess.SubprocessError):
        return original


def alinhar(linhas, palavras):
    """Mantém a revisão textual. Só usa âncoras compatíveis com a janela da fala."""
    saida=[]
    estimadas=total=0
    for linha in linhas:
        a,b,frase=linha[:3]
        tokens=frase.split()
        n=len(tokens)
        total+=n
        fonte=[(x,chave(t)) for x,y,t in palavras if a-.08<=x<b and y>a and len(t.split())==1 and chave(t)]
        pontos={0:a,n:b}
        if n>1:
            matcher=SequenceMatcher(None,[chave(t) for t in tokens],[s for _,s in fonte],autojunk=False)
            for i,j,tamanho in matcher.get_matching_blocks():
                for k in range(tamanho):
                    pos=i+k
                    tempo=round(fonte[j+k][0],3)
                    ant=max(z for z in pontos if z<n)
                    if pos>ant and tempo-pontos[ant]>=.02*(pos-ant) and b-tempo>=.02*(n-pos):
                        pontos[pos]=tempo
            estimadas+=n+1-len(pontos)
            # Só interpola o intervalo sem referência, sem deslocar as demais palavras.
            indices=sorted(pontos)
            for esq,dir in zip(indices,indices[1:]):
                pesos=[max(2,len(chave(t))) for t in tokens[esq:dir]]
                for k in range(esq+1,dir):
                    pontos[k]=round(pontos[esq]+(pontos[dir]-pontos[esq])*sum(pesos[:k-esq])/sum(pesos),3)
        saida.append([pontos[i] for i in range(n)])
    return dict(inicios=saida,estimadas=estimadas,total=total)


def realce(w,d,est,fonte):
    from motion import groups,header,clock
    partes=[est.cabecalho(header)]
    blocos=list(groups(w))
    linhas=[]
    for i,g in enumerate(blocos):
        a=g[0][0]
        b=min(d,blocos[i+1][0][0] if i+1<len(blocos) else d,g[-1][1]+.25)
        if b<=a:continue
        linhas.append([a,b,' '.join(t for _,_,t in g)])
    tempos=alinhar(linhas,fonte)['inicios']
    cor=est.destaque[0] if est.cor else '47D9FF'
    for (a,b,t),inicios in zip(linhas,tempos):
        itens=(t.upper() if est.nome=='impacto' else t).split()
        tamanho=est.ajustar(t,round(90*est.tamanho/100))
        tags=rf'{{\an5\pos(540,{est.altura})\fs{tamanho}\bord4\shad2}}'
        for k,(inicio,fim) in enumerate(zip(inicios,inicios[1:]+[b])):
            if clock(inicio)==clock(fim):continue
            corte=len(t.split('\n')[0].split()) if '\n' in t else -1
            texto=''.join(('' if j==0 else r'\N' if j==corte else ' ')+r'{\1c&H'+(cor if j==k else 'FFFFFF')+r'&\u'+str(int(j==k))+'}'+re.sub(r'[{}\\\r\n]','',s) for j,s in enumerate(itens))
            partes.append(f'Dialogue: 1,{clock(inicio)},{clock(fim)},Voz,,0,0,0,,{tags}{texto}\n')
    return ''.join(partes)
