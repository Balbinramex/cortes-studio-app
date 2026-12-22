"""Revisão de texto sem exclusão de áudio, com cópia atômica na fila."""
import re, tempfile, time, os, shutil
from pathlib import Path
from uuid import uuid4
from curadoria import ler, salvar
from montagem import finalizar, publicar_local
from estilos import Estilo,fonte_da_sessao

def linhas(base):
    w=ler(base.with_suffix('.json'))
    if not w or not base.with_suffix('.base.mp4').is_file():
        raise ValueError('Este vídeo não tem a base sem legendas. Importe o original para poder corrigir.')
    return w

def visual(base):
    p=ler(base.with_suffix('.visual.json'))
    if p is not None:return p
    # Antes da 0.9.9 o estilo só aparecia no próprio ASS.
    p={}
    if base.with_suffix('.ass').is_file():
        s=base.with_suffix('.ass').read_text()
        m=re.search(r'\\move\(530,\d+,530,(\d+)|\\pos\(540,(\d+)',s)
        if m:p['altura']=int(m[1] or m[2])
        m=re.search(r'\\1c&H([A-Fa-f0-9]{6})&',s)
        if m:p['cor']='#'+m[1][4:]+m[1][2:4]+m[1][:2]
        if r'\bord5' in s:p['estilo']='impacto'
        elif r'\bord3' in s:p['estilo']='limpo'
        elif r'\bord4' in s:p['palavra']=True
        elif r'\move(' in s:
            m=re.search(r'\\fs(\d+)\\blur',s)
            if m:p['tamanho']=max(70,min(130,round(int(m[1])*100/88)))
    return p

def corrigir(raiz,base,item,alteracoes):
    w=linhas(base)
    if not isinstance(alteracoes,dict) or not alteracoes:raise ValueError('Edite pelo menos uma linha.')
    for i,txt in alteracoes.items():
        if not re.fullmatch(r'0|[1-9]\d{0,4}',i) or int(i)>=len(w):raise ValueError('Linha inválida.')
        if not isinstance(txt,str) or not 1<=len(txt.strip())<=72 or not txt.isprintable() or re.search(r'[{}\\]',txt):
            raise ValueError('Digite de 1 a 72 caracteres por linha, sem chaves ou barras invertidas.')
        w[int(i)][2]=txt.strip()
    m=ler(base.with_suffix('.meta.json'))
    p=visual(base)
    p.update(nome=item.get('perfil',''),tom=m.get('tom',''))
    est=Estilo(p.get('estilo','studio'),p.get('tamanho',100),p.get('altura',1250),fonte_da_sessao(base.parent),p.get('cor'))
    destino=raiz/'Meus Cortes'/(time.strftime('%Y%m%d-%H%M%S')+'-'+uuid4().hex[:8])
    with tempfile.TemporaryDirectory(dir=raiz) as tmp:
        pasta=Path(tmp)/'versao'
        pasta.mkdir()
        novo=pasta/'corte-001'
        try:os.link(base.with_suffix('.base.mp4'),novo.with_suffix('.base.mp4'))
        except OSError:shutil.copyfile(base.with_suffix('.base.mp4'),novo.with_suffix('.base.mp4'))
        salvar(novo.with_suffix('.json'),w)
        finalizar(raiz,novo,est,p)
        titulo=m['title'].removesuffix(' · Revisado')+' · Revisado'
        publicar_local(novo,m['source'],m.get('offset',0),'Legenda corrigida',m.get('demo',False),(titulo,item['post']),p)
        pasta.rename(destino)
    return destino.name+'-corte-001'
