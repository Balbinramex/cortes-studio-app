# Gerado a partir do motor comum de títulos.
import re
from motion import clock

def quebra(palavras,unir=()):
    # Equilibre o texto sem inverter palavras nem alterar os tempos.
    if len(palavras)<2:return 0
    return min((i for i in range(1,len(palavras)) if i not in unir),default=0,key=lambda i:
               abs(len(' '.join(palavras[:i]))-len(' '.join(palavras[i:]))))

def contraste(bgr):
    b,g,r=bytes.fromhex(bgr)
    return '101018' if 299*r+587*g+114*b>=145000 else 'FFFFFF'


TITULOS = (
    "papel","marca","jornal","cinema","placa","eco","contorno","minimal","urgente","citacao","neon","documento",
    "kraft","vidro","ouro","fita","lousa","tech","sunset","revista","alerta","sutil"
)
ENTRADAS_TITULO = ("nenhuma","fade","pop","subir","deslizar")
SAIDAS_TITULO = ("nenhuma","fade","descer")

_ESTILO_PADRAO = {
    'papel':    dict(fundo='#DA2027', cor='#FFFFFF', fonte='Arial', italico=False, peso='bold', contorno=0, contorno_cor='#101010', sombra=0, sombra_cor='#000000'),
    'marca':    dict(fundo='#FFE642', cor='#111416', fonte='Arial', italico=True,  peso='bold', contorno=0, contorno_cor='#101010', sombra=0, sombra_cor='#000000'),
    'jornal':   dict(fundo='#FFF6E9', cor='#2A2124', fonte='Times New Roman', italico=False, peso='bold', contorno=0, contorno_cor='#2A2124', sombra=0, sombra_cor='#000000'),
    'placa':    dict(fundo='#121921', cor='#FFFFFF', fonte='Arial', italico=False, peso='bold', contorno=0, contorno_cor='#53DDFF', sombra=0, sombra_cor='#000000'),
    'cinema':   dict(fundo='transparent', cor='#FFDCAD', fonte='Times New Roman', italico=True, peso='bold', contorno=2, contorno_cor='#080B13', sombra=4, sombra_cor='#000000'),
    'eco':      dict(fundo='transparent', cor='#FFFFFF', fonte='Arial', italico=True, peso='bold', contorno=3, contorno_cor='#251932', sombra=9, sombra_cor='#EF3278'),
    'contorno': dict(fundo='transparent', cor='#FFFFFF', fonte='Arial', italico=False, peso='bold', contorno=8, contorno_cor='#101010', sombra=2, sombra_cor='#000000'),
    'minimal':  dict(fundo='transparent', cor='#FFFFFF', fonte='Arial', italico=False, peso='bold', contorno=1, contorno_cor='#000000', sombra=3, sombra_cor='#000000'),
    'urgente':  dict(fundo='#B80E14', cor='#FFFFFF', fonte='Arial', italico=False, peso='bold', contorno=0, contorno_cor='#FFFFFF', sombra=4, sombra_cor='#000000'),
    'citacao':  dict(fundo='#181410', cor='#F6E7C8', fonte='Times New Roman', italico=True, peso='normal', contorno=0, contorno_cor='#E8C985', sombra=2, sombra_cor='#000000'),
    'neon':     dict(fundo='transparent', cor='#FFFFFF', fonte='Arial', italico=False, peso='bold', contorno=5, contorno_cor='#00D4FF', sombra=0, sombra_cor='#00D4FF'),
    'documento':dict(fundo='#EFECE4', cor='#1B1B1B', fonte='Times New Roman', italico=False, peso='bold', contorno=0, contorno_cor='#1B1B1B', sombra=4, sombra_cor='#000000'),
    'kraft':    dict(fundo='#B98D5D', cor='#1D140C', fonte='Times New Roman', italico=False, peso='bold', contorno=0, contorno_cor='#5A3E24', sombra=3, sombra_cor='#1D140C'),
    'vidro':    dict(fundo='#1C2230', cor='#F5F7FA', fonte='Arial', italico=False, peso='bold', contorno=0, contorno_cor='#8FB4FF', sombra=2, sombra_cor='#000000'),
    'ouro':     dict(fundo='#11100E', cor='#F0D28A', fonte='Times New Roman', italico=False, peso='bold', contorno=1, contorno_cor='#C9A14B', sombra=3, sombra_cor='#000000'),
    'fita':     dict(fundo='#8F1422', cor='#FFF5F5', fonte='Arial', italico=True, peso='bold', contorno=0, contorno_cor='#FFD6D6', sombra=2, sombra_cor='#000000'),
    'lousa':    dict(fundo='#1E3A2F', cor='#F4F6EE', fonte='Arial', italico=False, peso='bold', contorno=0, contorno_cor='#E8F0E2', sombra=2, sombra_cor='#0A1712'),
    'tech':     dict(fundo='#0B1418', cor='#55F2B0', fonte='Arial', italico=False, peso='bold', contorno=0, contorno_cor='#55F2B0', sombra=0, sombra_cor='#000000'),
    'sunset':   dict(fundo='#D94E28', cor='#FFF7ED', fonte='Arial', italico=False, peso='bold', contorno=0, contorno_cor='#FFD08A', sombra=3, sombra_cor='#421107'),
    'revista':  dict(fundo='#FAF6F0', cor='#111111', fonte='Times New Roman', italico=True, peso='bold', contorno=0, contorno_cor='#C81E37', sombra=0, sombra_cor='#000000'),
    'alerta':   dict(fundo='#F5C400', cor='#121212', fonte='Arial', italico=False, peso='bold', contorno=0, contorno_cor='#121212', sombra=2, sombra_cor='#000000'),
    'sutil':    dict(fundo='transparent', cor='#F8F8F8', fonte='Arial', italico=False, peso='normal', contorno=1, contorno_cor='#000000', sombra=6, sombra_cor='#000000'),
}


def _hex_bgr(cor, padrao='FFFFFF'):
    if isinstance(cor,str) and re.fullmatch(r'#[0-9a-fA-F]{6}',cor):
        h=cor[1:]
        return (h[4:6]+h[2:4]+h[0:2]).upper()
    return padrao


def _alpha_ass(pct):
    # pct: 0 (invisível) .. 100 (opaco) -> ASS 00 (opaco) .. FF (invisível)
    p=max(0,min(100,int(round(pct))))
    return f'{round(255*(100-p)/100):02X}'


def _resolver_fonte(chave, opcoes_fontes, estilo):
    padrao=_ESTILO_PADRAO.get(estilo,_ESTILO_PADRAO['papel'])['fonte']
    if not chave or chave in ('padrao','original') or not opcoes_fontes:
        return padrao, None, None, None
    arq=opcoes_fontes.get(chave)
    if not arq:
        return padrao, None, None, None
    try:
        from PIL import ImageFont
        face=ImageFont.truetype(str(arq),100)
        family,variant=face.getname()
        if not family.strip() or re.search(r'[,{}\\\x00-\x1f]',family):
            return padrao, None, None, None
        vl=(variant or '').lower()
        return family, face, any(k in vl for k in ('bold','black','heavy')), ('italic' in vl or 'oblique' in vl)
    except Exception:
        return padrao, None, None, None


def _hex_ok(v):
    return isinstance(v,str) and bool(re.fullmatch(r'#[0-9a-fA-F]{6}',v))


def validar_titulo(v,duracao):
    if not isinstance(v,dict):raise ValueError('Título inválido.')
    bruto=v.get('texto')
    if not isinstance(bruto,str):raise ValueError('Digite o texto do título.')
    linhas_raw=[' '.join(ln.split()) for ln in bruto.replace('\r\n','\n').replace('\r','\n').split('\n')]
    linhas_raw=[ln for ln in linhas_raw if ln]
    texto='\n'.join(linhas_raw)
    if not texto or len(texto)>120 or re.search(r'[{}\\]',texto) or any(not c.isprintable() and c!='\n' for c in texto):
        raise ValueError('Use até 120 caracteres no título, sem chaves ou barra invertida.')
    x,y=v.get('x',540),v.get('y',255)
    if type(x) not in (int,float) or type(y) not in (int,float):
        raise ValueError('Posição do título inválida.')
    x,y=int(round(x)),int(round(y))
    if not 60<=x<=1020 or not 80<=y<=1840:
        raise ValueError('Posição do título inválida.')
    estilo=v.get('estilo','papel')
    if estilo not in TITULOS:raise ValueError('Estilo de título inválido.')
    out=dict(texto=texto,x=x,y=y,estilo=estilo)
    if isinstance(v.get('id'),str) and re.fullmatch(r'[A-Za-z0-9_-]{1,32}',v['id']):
        out['id']=v['id']
    # Tempo (início / fim)
    inicio=float(v.get('inicio',0) or 0)
    fim_raw=v.get('fim',duracao)
    fim=float(duracao if fim_raw is None else fim_raw)
    inicio=max(0.0,min(float(duracao)-0.1,inicio))
    fim=max(inicio+0.1,min(float(duracao),fim))
    out['inicio']=round(inicio,3)
    out['fim']=round(fim,3)
    # Fonte e tipografia
    if isinstance(v.get('fonte'),str) and len(v['fonte'])<=100 and not re.search(r'[/\\:{}]',v['fonte']):
        out['fonte']=v['fonte']
    auto=v.get('auto_tamanho',True)
    out['auto_tamanho']=bool(auto) if type(auto) is bool else True
    if 'tamanho' in v and type(v['tamanho']) in (int,float):
        out['tamanho']=max(24,min(180,int(round(v['tamanho']))))
    if v.get('peso') in ('normal','bold'):
        out['peso']=v['peso']
    if type(v.get('italico')) is bool:
        out['italico']=v['italico']
    if v.get('alinhamento') in ('left','center','right'):
        out['alinhamento']=v['alinhamento']
    if type(v.get('espaco_letras')) in (int,float):
        out['espaco_letras']=round(max(-4.0,min(20.0,float(v['espaco_letras']))),1)
    if type(v.get('entrelinha')) in (int,float):
        out['entrelinha']=round(max(0.8,min(1.8,float(v['entrelinha']))),2)
    # Cores, contorno, sombra, fundo, opacidade e rotação
    if _hex_ok(v.get('cor')):out['cor']=v['cor'].upper()
    if v.get('fundo')=='transparent' or _hex_ok(v.get('fundo')):
        out['fundo']='transparent' if v['fundo']=='transparent' else v['fundo'].upper()
    if type(v.get('fundo_opacidade')) in (int,float):
        out['fundo_opacidade']=max(0,min(100,int(round(v['fundo_opacidade']))))
    if _hex_ok(v.get('contorno_cor')):out['contorno_cor']=v['contorno_cor'].upper()
    if type(v.get('contorno')) in (int,float):
        out['contorno']=max(0,min(16,int(round(v['contorno']))))
    if type(v.get('sombra')) in (int,float):
        out['sombra']=max(0,min(20,int(round(v['sombra']))))
    if _hex_ok(v.get('sombra_cor')):out['sombra_cor']=v['sombra_cor'].upper()
    if type(v.get('opacidade')) in (int,float):
        out['opacidade']=max(10,min(100,int(round(v['opacidade']))))
    if type(v.get('rotacao')) in (int,float):
        out['rotacao']=round(max(-45.0,min(45.0,float(v['rotacao']))),1)
    # Destaque individual de palavras
    total_pal=len(texto.split())
    if isinstance(v.get('destaques'),list):
        out['destaques']=sorted({int(k) for k in v['destaques'] if type(k)==int and 0<=k<total_pal})
    if _hex_ok(v.get('destaque_cor')):
        out['destaque_cor']=v['destaque_cor'].upper()
    # Animações de entrada / saída
    if v.get('entrada') in ENTRADAS_TITULO:out['entrada']=v['entrada']
    if v.get('saida') in SAIDAS_TITULO:out['saida']=v['saida']
    if type(v.get('caixa_alta')) is bool:out['caixa_alta']=v['caixa_alta']
    return out


def papel(v, opcoes_fontes=None):
    estilo=v.get('estilo','papel')
    cfg=_ESTILO_PADRAO.get(estilo,_ESTILO_PADRAO['papel'])
    caixa_alta=v.get('caixa_alta', True if estilo not in ('citacao',) else False)
    bruto=v['texto'].upper() if caixa_alta else v['texto']
    if '\n' in bruto:
        linhas=[ln for ln in bruto.split('\n') if ln.strip()]
    else:
        palavras=bruto.split()
        i=quebra(palavras) if len(bruto)>18 else 0
        linhas=[' '.join(palavras[:i]),' '.join(palavras[i:])] if i else [bruto]

    familia,face,face_bold,face_italic=_resolver_fonte(v.get('fonte'),opcoes_fontes,estilo)
    auto=v.get('auto_tamanho',True)
    if face is not None:
        larguras=[max(1,face.getlength(t)) for t in linhas]
        max_larg=max(larguras)
        tam_auto=min(94,max(24,int(84000/max_larg)))
        tam=tam_auto if auto or 'tamanho' not in v else int(v['tamanho'])
        pix_w=max(face.getlength(t)*tam/100 for t in linhas)
        asc,desc=face.getmetrics()
        # libass \fs define altura da linha (ascent+descent), enquanto CSS font-size define o quadrado em.
        # Compensar essa razão garante que o tamanho visual no MP4 seja idêntico ao da prévia CSS.
        fs_ratio=max(1.0,min(1.45,(asc+desc)/100.0)) if (asc+desc)>0 else 1.0
    else:
        largura=max(max(1.0,sum(1 if c in 'MW@%' else .38 if c in ' I.,!:' else .74 for c in t)) for t in linhas)
        tam_auto=min(94,max(24,int(840/largura)))
        tam=tam_auto if auto or 'tamanho' not in v else int(v['tamanho'])
        pix_w=largura*tam
        fs_ratio=1.12

    ass_fs=max(1,round(tam*fs_ratio))
    espaco_letras=float(v.get('espaco_letras',0) or 0)
    entrelinha=float(v.get('entrelinha',1.02 if estilo in ('papel','marca','jornal','placa') else 1.08))
    if espaco_letras>0:
        pix_w+=max(0,max(len(t)-1 for t in linhas))*espaco_letras

    pad_x=round(tam*0.30) if estilo not in ('cinema','eco','contorno','minimal','neon','sutil') else 14
    w=min(510,max(64,round(pix_w/2)+pad_x))
    h=max(28,round(tam*len(linhas)*entrelinha*0.50)+round(tam*0.24))
    x=max(min(w+16,540),min(max(1064-w,540),v['x']))
    y=v['y']

    inicio=float(v.get('inicio',0) or 0)
    fim=float(v.get('fim',1) or 1)
    opacidade=int(v.get('opacidade',100))
    fundo_op=int(v.get('fundo_opacidade',100))
    rot=float(v.get('rotacao',0) or 0)
    alin=v.get('alinhamento','center')
    an_code={'left':4,'center':5,'right':6}[alin]

    cor_hex=v.get('cor',cfg['cor'])
    fundo_hex=v.get('fundo',cfg['fundo'])
    contorno_px=int(v.get('contorno',cfg['contorno']))
    contorno_cor=v.get('contorno_cor',cfg['contorno_cor'])
    sombra_px=int(v.get('sombra',cfg['sombra']))
    sombra_cor=v.get('sombra_cor',cfg['sombra_cor'])

    bold=1 if v.get('peso',cfg['peso'])=='bold' else 0
    italico=1 if v.get('italico',cfg['italico']) else 0
    if face_bold is not None and 'peso' not in v:
        bold=1 if face_bold else 0
    if face_italic is not None and 'italico' not in v:
        italico=1 if face_italic else 0

    tinta=_hex_bgr(cor_hex)
    destaque_bgr=_hex_bgr(v.get('destaque_cor','#FFDC65'))
    destaques=set(v.get('destaques') or ())
    alfa_txt=_alpha_ass(opacidade)
    alfa_fundo=_alpha_ass(round(opacidade*fundo_op/100))

    # Animações de entrada / saída
    entrada=v.get('entrada','nenhuma')
    saida_fx=v.get('saida','nenhuma')
    dur_ms=max(100,round((fim-inicio)*1000))
    anim=''
    fad_in=220 if entrada=='fade' else 0
    fad_out=220 if saida_fx=='fade' else 0
    if fad_in or fad_out:
        anim+=rf'\fad({fad_in},{fad_out})'
    if entrada=='pop':
        anim+=r'\fscx78\fscy78\t(0,140,\fscx106\fscy106)\t(140,240,\fscx100\fscy100)'
    rot_tag=rf'\frz{-rot:.1f}' if abs(rot)>=0.1 else ''
    fsp_tag=rf'\fsp{espaco_letras:.1f}' if abs(espaco_letras)>=0.1 else ''

    # Silhueta orgânica de papel rasgado (24 pontos com micro-irregularidades nas bordas)
    borda=[
        (0,6),(w//3,1),(2*w//3,3),(w,0),(4*w//3,2),(5*w//3,1),(2*w-2,5),
        (2*w-5,h//3),(2*w,2*h//3),(2*w-6,h),(2*w-1,4*h//3),(2*w-5,5*h//3),(2*w-3,2*h-22),
        (2*w-24,2*h),(5*w//3,2*h-3),(4*w//3,2*h-1),(w,2*h-4),(2*w//3,2*h-1),(w//3,2*h-3),(3,2*h-1),
        (7,5*h//3),(1,4*h//3),(6,h),(0,2*h//3),(5,h//3)
    ]
    caixa=[(0,0),(2*w,0),(2*w,2*h),(0,2*h)]
    t_ini,t_fim=clock(inicio),clock(fim)

    def evento(camada,tags,conteudo):
        return f"Dialogue: {camada},{t_ini},{t_fim},Voz,,0,0,0,,{{\\bord0\\shad0\\i0\\b0\\alpha&H00&{tags}}}{conteudo}\n"
    def pos_tag(px,py,extra_dy=0):
        dy_in=48 if entrada=='subir' else 0
        dx_in=-90 if entrada=='deslizar' else 0
        if entrada in ('subir','deslizar'):
            return rf'\move({px+dx_in},{py+dy_in+extra_dy},{px},{py+extra_dy},0,{min(240,dur_ms)})'
        if saida_fx=='descer':
            return rf'\move({px},{py+extra_dy},{px},{py+extra_dy+42},{max(0,dur_ms-240)},{dur_ms})'
        return rf'\pos({px},{py+extra_dy})'
    def forma(pontos,cor_bgr,dy=0,alfa_override=None):
        # Ancorado no CENTRO (\an5) igual ao texto: \fscx/\fscy/\frz/\move escalam juntos sem descolar!
        caminho='m '+' l '.join(f'{a} {b}' for a,b in pontos)
        a_tag=alfa_override if alfa_override is not None else alfa_fundo
        return evento(2,rf'\an5{pos_tag(x,y,dy)}\org({x},{y}){rot_tag}\1c&H{cor_bgr}&\1a&H{a_tag}&{anim}\p1',caminho)

    s=''
    if fundo_hex!='transparent' and fundo_op>0:
        fundo_bgr=_hex_bgr(fundo_hex)
        if estilo=='papel':
            # Camadas idênticas de caixa [0..2w, 0..2h] ancoradas em \an5\pos(x,y):
            # sombra dupla + papel orgânico rasgado escalam 100% travados ao texto em qualquer transição!
            s=forma(borda,'12090B',12,alfa_override=_alpha_ass(round(opacidade*fundo_op*0.42/100)))
            s+=forma(borda,'1A0C0E',5,alfa_override=_alpha_ass(round(opacidade*fundo_op*0.72/100)))
            s+=forma(borda,fundo_bgr)
        elif estilo=='marca':
            s=forma([(0,10),(2*w-12,0),(2*w,2*h-10),(9,2*h)],fundo_bgr)
        elif estilo=='jornal':
            s=forma(caixa,fundo_bgr)
        elif estilo=='placa':
            s=forma(caixa,fundo_bgr)
        elif estilo=='urgente':
            s=forma(caixa,fundo_bgr)
        elif estilo=='citacao':
            s=forma(caixa,fundo_bgr)
        elif estilo=='documento':
            s=forma(caixa,'222222',8)+forma(caixa,fundo_bgr)
        elif estilo=='kraft':
            s=forma(borda,'24160A',6)+forma(borda,fundo_bgr)
        elif estilo=='vidro':
            s=forma(caixa,fundo_bgr,alfa_override=_alpha_ass(round(opacidade*fundo_op*0.72/100)))
        elif estilo=='ouro':
            s=forma(caixa,fundo_bgr)
        elif estilo=='fita':
            s=forma([(0,6),(2*w,0),(2*w-10,2*h),(6,2*h-4)],fundo_bgr)
        elif estilo=='lousa':
            s=forma(caixa,'0A1712',6)+forma(caixa,fundo_bgr)
        elif estilo=='tech':
            s=forma(caixa,fundo_bgr)
        elif estilo=='sunset':
            s=forma(caixa,'071142',6)+forma(caixa,fundo_bgr)
        elif estilo=='revista':
            s=forma(caixa,fundo_bgr)
        elif estilo=='alerta':
            s=forma(caixa,fundo_bgr)
        else:
            s=forma(caixa,fundo_bgr)

    fonte_tags=rf'\fn{familia}\b{bold}\i{italico}'
    if contorno_px>0:
        fonte_tags+=rf'\bord{contorno_px}\3c&H{_hex_bgr(contorno_cor)}&\3a&H{alfa_txt}&'
    if sombra_px>0:
        fonte_tags+=rf'\shad{sombra_px}\4c&H{_hex_bgr(sombra_cor)}&\4a&H{alfa_txt}&'
    if estilo=='cinema':
        fonte_tags+=r'\blur1'
    elif estilo=='neon':
        fonte_tags+=r'\blur4'

    tx=x if alin=='center' else (x-w+pad_x if alin=='left' else x+w-pad_x)
    # Todas as linhas em UM único evento \an5 com \N: escala, rotação e transição travadas 100% juntas ao fundo!
    idx_global=0
    linhas_ass=[]
    for ln in linhas:
        if destaques:
            partes=[]
            for tok in ln.split():
                c=destaque_bgr if idx_global in destaques else tinta
                partes.append(rf'{{\1c&H{c}&}}{tok}')
                idx_global+=1
            linhas_ass.append(' '.join(partes))
        else:
            linhas_ass.append(ln)
    conteudo=r'\N'.join(linhas_ass)
    s+=evento(3,rf'\an{an_code}{pos_tag(tx,y)}\org({x},{y}){rot_tag}{fonte_tags}{fsp_tag}\fs{ass_fs}\1c&H{tinta}&\1a&H{alfa_txt}&{anim}\q2',conteudo)
    return s
