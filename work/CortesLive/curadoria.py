"""Curadoria local, sem serviço remoto ou previsão de audiência."""
import json
from pathlib import Path
import re
import unicodedata
from uuid import uuid4
from editorial import nota, texto

def normal(s):
    return ' '.join(re.findall('[a-z0-9]+',unicodedata.normalize('NFD',s.lower()).encode('ascii','ignore').decode()))

def termos(s):
    return set(normal(s).split())-set('a o de da e as ou por que qual quem eu dos em para uma ate os com no na nos tem meu minha voce como aqui se do um ao das esse essa isso so mais seu sua ele ela pra ser foi vou muito esta quando'.split())

def ler(p, padrao=None):
    try:return json.loads(p.read_text(encoding='utf8'))
    except (OSError,ValueError):return padrao

def salvar(p, dados):
    p.parent.mkdir(exist_ok=True,parents=True,mode=0o700)
    tmp=p.with_name(uuid4().hex+'.tmp')
    tmp.write_text(json.dumps(dados,ensure_ascii=False,indent=1),encoding='utf8')
    tmp.replace(p)

def marcas(s):
    t=normal(s)
    itens=[]
    if '?' in s[:120] or re.match(r'(voce|como|por que|sabe|imagina|qual|o que|quem)\b',t):itens.append('Gancho')
    if re.search(r'\b(mentira|discordo|errado|ninguem fala|verdade|pior erro|polemica|contra|absurdo)\b',t):itens.append('Contraponto')
    if re.search(r'\b(uma vez|certa vez|quando eu|aconteceu|minha historia|lembro|um dia|naquela epoca)\b',t):itens.append('História')
    if '!' in s or re.search(r'\b(nunca|sempre|jamais|segredo|decisao|unica coisa|mudar|coragem|impossivel)\b',t):itens.append('Impacto')
    if re.search(r'\b(passos?|como fazer|comece|primeiro|aprenda|metodo|para isso)\b',t):itens.append('Prática')
    return itens or ['Reflexão']

def repetido(s,vistos):
    t=normal(s).split()
    partes=set(zip(t,t[1:],t[2:])) or set(t)
    for anterior in vistos:
        if len(partes&anterior)/max(1,len(partes|anterior))>=.66:
            return True
    vistos.append(partes)
    return False

def cta(s,tom):
    if tom=='Direto':return 'Qual decisão você vai tomar hoje?'
    if tom=='Didático':return 'Salve para praticar e conte qual passo funcionou para você.'
    if 'História' in marcas(s):return 'Quando você viveu algo parecido?'
    if 'Contraponto' in marcas(s):return 'Você concorda? Quero saber por quê.'
    return 'O que você faria nessa situação?'

def passa(s,d,p):
    alvo=termos(p.get('tema',''))
    return (p.get('minimo',0)<=d<=p.get('maximo',65) and
            (not alvo or bool(alvo & termos(s))) and
            (not p.get('tipo') or p['tipo'] in marcas(s)))

def indice(w):
    d=w[-1][1]-w[0][0]
    return min(100,sum(nota(w,d))+min(6,3*(len(marcas(texto(w)))-1)))

def principais(w,p):
    # A fala selecionada precisa terminar antes de um novo início.
    inicios=[0]+[i for i in range(1,len(w)) if w[i-1][2].endswith(('.','!','?')) or w[i][0]-w[i-1][1]>.84]
    saida=[]
    for i in inicios:
        if i>=len(w) or normal(w[i][2]) in ('e','mas','porque','que','entao','ou','ne'):continue
        for j in range(i+16,min(i+330,len(w))):
            d=w[j][1]-w[i][0]
            if d>65:break
            if d<9 or not w[j][2].endswith(('.','!')):continue
            trecho=w[i:j+1]
            s=texto(trecho)
            if not passa(s,d,p) or re.search(r'\b(microfone|se inscreve|boa noite chat)\b',s,re.I):continue
            if len(termos(s))<5 or len(set(normal(s).split()))<len(trecho)*.34:continue
            if re.search(r'\b(vou te falar|anota ai|primeiro ponto|vou te mostrar)\W*$',normal(s)):continue
            saida.append((indice(trecho),i,j,'Seleção editorial'))
    return saida

def melhores(w,p,permitido):
    from arquivo import por_ritmo
    candidatos=principais(w,p)
    avancar=0
    while avancar+17<=len(w):
        escolha=por_ritmo(w[avancar:],lambda a,b:True)
        if not escolha:break
        i,j,metodo=escolha
        i+=avancar;j+=avancar
        trecho=w[i:j+1]
        if passa(texto(trecho),trecho[-1][1]-trecho[0][0],p):
            candidatos.append((indice(trecho),i,j,metodo))
        avancar=j+1
    vistos=[]; escolhidos=[]
    for _,i,j,m in sorted(candidatos,reverse=True):
        if any(not (j<x or i>y) for x,y,_ in escolhidos):continue
        if permitido(w[i][0],w[j][1]) and not repetido(texto(w[i:j+1]),vistos):
            escolhidos.append((i,j,m))
            if len(escolhidos)>=p.get('quantidade',10):break
    return sorted(escolhidos)

def filas(raiz):
    vistos=[]
    for arq in sorted((raiz/'Meus Cortes').glob('*/corte-*.meta.json'),reverse=True):
        base=arq.parent/arq.name.removesuffix('.meta.json')
        if not base.with_suffix('.mp4').is_file() or not re.fullmatch(r'corte-\d+',base.name):continue
        m=ler(arq)
        if not m:continue
        fala=' '.join(x['text'] for x in m['cues'])
        id_=base.parent.name+'-'+base.name
        rev=ler(base.with_suffix('.review.json'),{})
        post=raiz/'Aprovados'/id_/'Texto.txt'
        yield base,dict(id=id_,titulo=m['title'],fala=fala,nota=min(100,max(0,sum(m['scores']))),partes=m['scores'],tempo=round(m['duration'],1),
            origem=m['source'],metodo=m.get('method',''),inicio=m.get('offset',0),marcas=marcas(fala),repetido=repetido(fala,vistos),
            etapa=rev.get('stage',int(post.is_file())),post=rev.get('copy',post.read_text(encoding='utf8') if post.is_file() else m['copy']),
            limpa=base.with_suffix('.base.mp4').is_file(),perfil=m.get('perfil',''),voz=m.get('voz',''))

def perfil_ativo(raiz):
    cfg=ler(raiz/'Preferencias'/'perfis.json',{})
    return cfg.get('perfis',{}).get(cfg.get('ativo'),{})

def preparar(args):
    if not args.saida: return
    p=perfil_ativo(args.saida.resolve().parent)
    args.perfil=p
    if not p:return
    from estilos import Estilo
    args.visual=Estilo(p['estilo'],p['tamanho'],p['altura'],Path(p['fonte']) if p.get('fonte') else None,p['cor'])
    if p.get('fotos') and not args.foto:
        args.foto=[Path(x) for x in p['fotos']]
        args.pessoa=p['nome']
        args.grupo=p['grupo']
        args.zoom=p['zoom'] if args.grupo else 100
    if p.get('economico'):
        import os
        os.environ['CORTES_ECO']='1'
