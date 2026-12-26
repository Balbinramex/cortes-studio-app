"""Revisão de texto sem exclusão de áudio, com cópia atômica na fila."""
import re, tempfile, time, os, shutil
from pathlib import Path
from uuid import uuid4
from curadoria import ler, salvar
from montagem import finalizar, publicar_local, letreiros, fontes_render
from titulos import TITULOS,validar_titulo
from estilos import Estilo,fonte_da_sessao

def linhas(base):
    w=ler(base.with_suffix('.json'))
    if not w or not base.with_suffix('.base.mp4').is_file():
        raise ValueError('Este vídeo não tem a base sem legendas. Importe o original para poder corrigir.')
    return w

def visual(base):
    p=ler(base.with_suffix('.visual.json'))
    if p is not None:
        if p.get('estilo') in ('impacto','limpo') and not p.get('cor_editada'):p['cor']=None
        return p
    # Antes da 0.9.9 o estilo só aparecia no próprio ASS.
    p={}
    if base.with_suffix('.ass').is_file():
        s=base.with_suffix('.ass').read_text()
        m=re.search(r'\\move\(530,\d+,530,(\d+)|\\pos\(540,(\d+)',s)
        if m:p['altura']=int(m[1] or m[2])
        m=re.search(r'\\1c&H([A-Fa-f0-9]{6})&',next((linha for linha in s.splitlines() if linha.startswith('Dialogue: 1') and r'\1c&H' in linha and 'FFFFFF' not in linha),''))
        if m:p['cor']='#'+m[1][4:]+m[1][2:4]+m[1][:2]
        if r'\bord5' in s:p['estilo']='impacto'
        elif r'\bord3' in s:p['estilo']='limpo'
        elif r'\bord4' in s:p['palavra']=True
        elif r'\move(' in s:
            m=re.search(r'\\fs(\d+)\\blur',s)
            if m:p['tamanho']=max(70,min(130,round(int(m[1])*100/88)))
    if p.get('estilo') in ('impacto','limpo') or p.get('cor','').upper()=='#9FEAFF':p['cor']=None
    return p

def fontes(raiz,base):
    # O cliente escolhe uma chave do catálogo. Nunca aceita caminhos de arquivos da requisição.
    from curadoria import perfil_ativo
    opcoes={'original':fonte_da_sessao(base.parent),'padrao':None}
    ativa=perfil_ativo(raiz).get('fonte')
    if ativa and Path(ativa).is_file():opcoes['perfil']=Path(ativa)
    pastas=[Path.home()/'Library/Fonts',Path('/System/Library/Fonts/Supplemental'),
            Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts',raiz/'Fontes']
    for pasta in pastas:
        if not pasta.is_dir():continue
        for arq in sorted(pasta.iterdir()):
            if arq.suffix.lower() not in ('.ttf','.otf') or arq.is_symlink() or not arq.is_file():continue
            if pasta.name=='Supplemental' or pasta==pastas[2]:
                if arq.stem.lower() not in ('arial bold','arial','arialbd','impact','georgia bold','georgiab','verdanab','verdana bold'):continue
            if any(c in arq.name for c in '/\\:') or len(arq.name)>100:continue
            opcoes.setdefault(arq.name,arq)
    return opcoes

def preferencias(raiz,base):
    p=visual(base)
    return dict(estilo=p.get('estilo','studio'),cor=p.get('cor'),altura=p.get('altura',1250),
                tamanho=p.get('tamanho',100),palavra=bool(p.get('palavra')),realce=bool(p.get('realce')),fonte='original',
                fontes=list(fontes(raiz,base)),ocultas=p.get("ocultas",[]),estilosTitulo=TITULOS,titulos=p.get('titulos',[]),
                duracao=ler(base.with_suffix('.meta.json'),{}).get('duration') or linhas(base)[-1][1])

def preparar(raiz,base,alteracoes,aparencia):
    w=linhas(base)
    if not isinstance(alteracoes,dict):raise ValueError('Confira as legendas.')
    p=visual(base)
    if not isinstance(aparencia,dict) or set(aparencia)-{'estilo','cor','tamanho','altura','palavra','fonte','realce','titulos','ocultas'}:
        raise ValueError('Ajustes de legenda inválidos.')
    chave=aparencia.get('fonte','original')
    opcoes=fontes(raiz,base)
    if not isinstance(chave,str) or chave not in opcoes:raise ValueError('Selecione uma fonte da lista.')
    if type(aparencia.get('realce',False)) is not bool:raise ValueError('Modo de destaque inválido.')
    p.update(aparencia)
    ocultas=p.get('ocultas',[])
    if not isinstance(ocultas,list) or any(type(i)!=int or not 0<=i<len(w) for i in ocultas):
        raise ValueError('Confira as legendas ocultas.')
    if 'titulos' in p:
        lista=p['titulos']
        if not isinstance(lista,list) or len(lista)>8:raise ValueError('Use até oito títulos.')
        duracao=ler(base.with_suffix('.meta.json'),{}).get('duration') or w[-1][1]
        for t in lista:
            if not isinstance(t,dict) or not isinstance(t.get('fonte','padrao'),str) or t.get('fonte','padrao') not in opcoes:
                raise ValueError('Selecione uma fonte disponível para o título.')
            a,b=t.get('inicio',0),t.get('fim',duracao)
            if not all(type(x) in (int,float) for x in [a,b]) or not 0<=a<b<=duracao:
                raise ValueError('Confira o início e o fim do título.')
        p['titulos']=[validar_titulo(t,duracao) for t in lista]
        p['_fontesTitulo']=opcoes
    if (any(type(p.get(k,0)) is not int for k in ('altura','tamanho')) or
        type(p.get('palavra',False)) is not bool or (p.get('cor') is not None and not isinstance(p['cor'],str))):
        raise ValueError('Confira o tamanho, posição e cor.')
    est=Estilo(p.get('estilo','studio'),p.get('tamanho',100),p.get('altura',1250),opcoes[chave],p.get('cor'),True)
    for i,txt in alteracoes.items():
        if not re.fullmatch(r'0|[1-9]\d{0,4}',i) or int(i)>=len(w):raise ValueError('Linha inválida.')
        if not isinstance(txt,str) or not 1<=len(txt.strip())<=72 or not txt.replace('\n',' ').isprintable() or txt.count('\n')>1 or any(not parte.strip() for parte in txt.split('\n')) or re.search(r'[{}\\]',txt):
            raise ValueError('Digite de 1 a 72 caracteres por linha, sem chaves ou barras invertidas.')
        w[int(i)][2]=txt.strip()
    if p.get('realce'):
        from sincronia import evidencias
        p['_fonte_tempo']=evidencias(base,ler(base.with_suffix('.meta.json'),{}).get('duration',w[-1][1]),raiz/'work/CortesLive/rapido.bin')
    return w,p,est

def previa(raiz,base,d):
    import base64,subprocess
    from motion import FF,captions
    from montagem import falado,visiveis
    w,p,est=preparar(raiz,base,d.get('alteracoes',{}),d.get('aparencia',{}))
    indice=d.get('indice',0)
    if type(indice) is not int or not 0<=indice<len(w):raise ValueError('Escolha uma fala.')
    a,b,_=w[indice]
    instante=max(.0,a+min(.22,max(.045,(b-a)/2)))
    alvo=d.get('titulo')
    if type(alvo) is int and 0<=alvo<len(p.get('titulos',[])):
        t=p['titulos'][alvo]
        instante=t['inicio']+min(.55,(t['fim']-t['inicio'])/2)
    duracao=max(w[-1][1]+.4,instante+.1)
    with tempfile.TemporaryDirectory(dir=raiz) as tmp:
        caminho=Path(tmp)
        ass=(falado if p.get('palavra') else captions)(visiveis(w,p),duracao,est)
        if p.get('realce'):
            from sincronia import realce
            ass=realce(visiveis(w,p),duracao,est,p['_fonte_tempo'])
        ass+=letreiros(p)
        (caminho/'fala.ass').write_text(ass,encoding='utf8')
        filtro=f'setpts=PTS+{instante:.4f}/TB,ass=fala.ass'+fontes_render(est,p,caminho)+',scale=432:768'
        r=subprocess.run([FF,'-nostdin','-v','error','-threads','2','-ss',str(instante),'-i',str(base.with_suffix('.base.mp4').resolve()),
                          '-an','-vf',filtro,'-frames:v','1','-q:v','3','-f','image2pipe','-c:v','mjpeg','pipe:1'],
                         cwd=tmp,capture_output=True,timeout=18)
        if r.returncode or not r.stdout:raise ValueError('Não foi possível mostrar este quadro. Selecione outra fala.')
        return 'data:image/jpeg;base64,'+base64.b64encode(r.stdout).decode('ascii')

def corrigir(raiz,base,item,alteracoes,aparencia=None):
    if not alteracoes and not aparencia:raise ValueError('Edite uma linha ou altere o estilo da legenda.')
    w,p,est=preparar(raiz,base,alteracoes,{} if aparencia is None else aparencia)
    m=ler(base.with_suffix('.meta.json'))
    p.update(nome=item.get('perfil',''),tom=m.get('tom',''))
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
