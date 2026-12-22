"""Sugestões locais para a publicação. Mantém números e afirmações da fala."""
import json
import re
from pathlib import Path
from palavras import tokens


def limpar(s):
    s = ' '.join(s.split()).strip()
    if s.startswith('“') and s.endswith('”'):
        s=s[1:-1]
    s = re.sub(r'^uma coisa que .*? é que (?=quanto mais )','',s,flags=re.I)
    s = re.sub(r'^(?:e aí, |então, |olha só, |gente, |bom, |anota aí[,.] |a minha pergunta é )', '', s, flags=re.I)
    s = re.sub(r'^(o que|qual|como) que ', r'\1 ', s, flags=re.I)
    return s[:1].upper()+s[1:]


def chave(s):
    return ' '.join(tokens(s))


def frases(fala):
    # Alguns reconhecedores preservam as maiúsculas entre frases, sem os pontos.
    fala = re.sub(r'(?<=[a-záéíóúãõâêôç]) (?=(?:Você |Vocês |Eu |Nós |No dia |Na hora |Quando eu |Tudo |Existe ))', '. ', fala)
    fala = re.sub(r'([Qq]uanto mais [^,.?!]{4,80}) Mais ',r'\1, mais ',fala)
    for bruto in re.split(r'(?<=[.!?])\s+|(?<=[.!?]”)\s+', fala):
        s = limpar(bruto)
        if s.count('“')!=s.count('”') or s.count('"')%2:
            continue
        if not s or re.search(r'\b(?:bom dia|boa (?:tarde|noite)|sejam? bem.vind|microfone|anota ai|diga amem|quem ta ouvindo|se inscrev|deixa o like|tamo junto|vou te falar nessa)',chave(s)):
            continue
        if len(tokens(s)) < 3 or len(s) > 320:
            continue
        if s.endswith((',', ':', ';')) or re.search(r'\b(que|com|por|porque|e|mas|de|para|se|o|a|um|uma|do|da)$',s,re.I):
            continue
        yield s


def parecidas(a,b):
    x,y = set(tokens(a)),set(tokens(b))
    if (x ^ y) & {'nao','nunca','jamais','sem'}:
        return False
    return bool(x and y and len(x & y) >= .78*min(len(x),len(y)))


def convite(fala,tom):
    t = chave(fala)
    # Uma ação por texto. Selecionar o convite pelo assunto e pelo tom do perfil.
    temas = [
        (r'comunidade\w*|pertencer|pertencimento', 'O que faz você querer continuar em uma comunidade?', 'Compartilhe com quem constrói uma comunidade com você.'),
        (r'negociacao|proposta', 'Qual pergunta já mudou o rumo de uma negociação sua?', 'Salve para a próxima negociação.'),
        (r'marca|brand|marca pessoal', 'Qual é a primeira palavra que você quer que seu cliente associe à sua marca?', 'Pergunte a um cliente o que ele lembra quando ouve o nome da sua marca.'),
        (r'fomo|ficar de fora', 'Quando foi que o medo de ficar de fora pesou na sua escolha?', 'Pense na última vez em que o medo de ficar de fora influenciou sua escolha.'),
        (r'ouvir (?:os? )?(?:seus? )?clientes?|pesquisa de (?:nps|satisfacao)', 'O que um cliente já te contou que você não esperava ouvir?', 'Pergunte a um cliente o que ele mudaria na experiência que teve.'),
        (r'concorrente|atendimento', 'Em que ponto do atendimento você já desistiu de uma compra?', 'Revise uma conversa em que a venda parou no atendimento.'),
        (r'desconto', 'O que você costuma responder quando pedem desconto?', 'Salve para a próxima negociação.'),
        (r'venda', 'Que pergunta você faz depois de ouvir um “não”?', 'Na próxima negociação, pergunte o que pesou na decisão.'),
        (r'evento|bastidores|palco', 'Que parte dos bastidores você gostaria de ver?', 'Conte o que você quer ver dos bastidores.'),
        (r'preco', 'O que você responde quando alguém questiona o preço?', 'Salve para a próxima negociação.'),
        (r'clientes?|vendas', 'Qual foi a última resposta de um cliente que mudou sua forma de trabalhar?', 'Na próxima conversa, faça uma pergunta a mais antes de encerrar.'),
        (r'equipe|lideranca|empresa|negocio', 'O que sua equipe já consegue decidir sem você?', 'Leve essa reflexão para a próxima reunião da equipe.'),
        (r'medo|coragem', 'O que você faria hoje se o medo pesasse menos?', 'Escolha uma decisão que o medo tem adiado.'),
        (r'desafios?|pressao|dificuldade\w*|pressionad\w*|dia mau', 'O que você descobriu sobre si quando a pressão aumentou?', 'Pense em como você reagiu ao último desafio.'),
        (r'passos?|pratica|metodo|comece', 'Qual passo você consegue testar hoje?', 'Salve para consultar na hora de praticar.'),
        (r'uma vez|certa vez|quando eu|lembro', 'Quando você viveu algo parecido?', 'Conte como você lidou com uma situação parecida.'),
        (r'erro|discordo|verdade|engano', 'Em que situação você faria diferente?', 'Comente o que você faria diferente.'),
    ]
    pergunta,acao = 'Que situação da sua vida veio à cabeça?', 'Compartilhe com quem vive esse momento.'
    for padrao,p,a in temas:
        if re.search(r'\b(?:'+padrao+r')\b',t):
            pergunta,acao = p,a
            break
    if tom == 'Didático':
        return 'Pense em um exemplo concreto. '+pergunta
    return acao if tom == 'Direto' else pergunta


def sugestoes(fala,titulo='',scores=(),tom=''):
    partes = list(frases(fala))
    # Pontuação da abertura e do fechamento, nunca a nota total como promessa.
    forte = scores[0] >= 25 if scores else bool(partes and partes[0].endswith('?'))
    fechado = len(scores) < 2 or scores[1] >= 20
    if partes and not fechado and not partes[-1].endswith(('.','!','?','”')):
        partes.pop()
    titulo = limpar(titulo.split(' · Edição')[0]) if not titulo.endswith('…') else ''
    if len(tokens(titulo))<3 or len(titulo)>92 or not list(frases(titulo)):
        titulo = ''
    if not partes and titulo and '“' in fala and '”' in fala:
        citacao = re.search('“[^“”]{15,240}”',fala)
        if citacao:
            partes=[citacao.group()]
    if not partes:
        # Não completar à força uma transcrição curta, truncada ou sem pontuação.
        literal = ' '.join(fala.split()).strip(' ,')
        if not literal:
            raise ValueError('Confira a transcrição antes de sugerir uma legenda.')
        trecho = literal if len(literal)<=280 else literal[:277].rsplit(' ',1)[0]+'…'
        curta = titulo or (trecho if len(trecho)<=92 else trecho[:89].rsplit(' ',1)[0]+'…')
        return dict(reels=trecho,shorts=curta,motivo='Pouca fala completa. Revise este trecho antes de publicar.')

    def peso(i):
        s = partes[i]
        t = chave(s)
        pontos = 3*(len(s)<=92) + 2*(i==0 and forte) + 2*(i==len(partes)-1 and fechado)
        pontos += 4*bool(re.search(r'\b(mas|erro|medo|porque|nunca|sempre|quando|se voce|quanto mais|ninguem)\b',t))
        pontos += 3*bool(re.search(r'\b(\d+|primeiro|segundo|tres|dois|duas|comece|pergunto|significa)\b',t))
        if titulo and re.search(r'\b(?:três|dois|duas|quatro|cinco|[2-5])\b',titulo,re.I):
            pontos += 12*bool(re.fullmatch(r'[^,]{2,40}, [^,]{2,40} e [^,]{2,40}[.!]',s))
        if i and re.match(r'^(mas|so que|porem|no entanto|na verdade)\b',t):
            pontos -= 10
        pontos -= 5*bool(re.match(r'(?:e |entao |isso |ela |eles |ele |porque |ou seja |eu vou |uma coisa )',t))
        return pontos

    perguntas = [s for s in partes if s.endswith('?') and len(s)<=110 and not re.search(r'\b(isso|aquilo|ele|ela|elas|eles)\b',chave(s))]
    afirmacoes = [i for i,s in enumerate(partes) if not s.endswith('?')]
    ordem = sorted(afirmacoes,key=peso,reverse=True)
    if titulo and (titulo.endswith('?') or all(not parecidas(titulo,s) for s in partes) or ('“' in partes[0] and len(partes)==1)):
        gancho = titulo
    elif perguntas and (forte or not ordem):
        gancho = perguntas[0]
    else:
        gancho = next((partes[i] for i in ordem if len(partes[i])<=105),titulo or partes[0])
    if len(gancho)>110:
        gancho = titulo or partes[0]
    # Não separar a pergunta da resposta nem começar uma história pela conclusão.
    if gancho in partes and gancho.endswith('?'):
        k = partes.index(gancho)
        ordem = [i for i in afirmacoes if i>k] + [i for i in ordem if i<k]
    apoio = next((partes[i] for i in ordem if not parecidas(gancho,partes[i])), '')
    # Quando a pergunta é sobre o público, use a situação narrada como exemplo.
    if titulo and gancho==titulo:
        exemplo = next((s for s in partes if re.search(r'\b(?:por exemplo|uma vez|naquela hora|ela pegou|ele pegou|eu comecei|eu pergunto)\b',chave(s)) and len(s)<150 and s.count(',')<=2 and not s.endswith('?')), '')
        if exemplo and not parecidas(exemplo,gancho):
            apoio = exemplo
    if re.search(r'\bpergunta\b', chave(gancho)):
        pergunta = re.search(r'(?:me diz|me diga|perguntei|pergunto)[, :“]+([^?!“”]{12,125}\?)',fala,re.I)
        if pergunta:
            apoio = limpar(pergunta.group(1))
    if not apoio and len(partes)>1 and not gancho.endswith('?'):
        apoio = next((s for s in perguntas if not parecidas(gancho,s)), '')
    if not apoio and len(partes)==1 and partes[0].startswith('“') and gancho!=partes[0]:
        apoio=partes[0]
    if not apoio and not gancho.endswith('?') and len(gancho)>110:
        apoio,gancho = gancho,''
    # Preserve o raciocínio mesmo quando o locutor se corrige ou faz uma ressalva.
    if gancho in partes and not gancho.endswith('?'):
        pos = partes.index(gancho)
        if pos+1<len(partes) and re.match(r'^(mas|só que|porém|no entanto|na verdade)\b',partes[pos+1],re.I):
            apoio = partes[pos+1]
    final = convite(fala,tom)
    if apoio.endswith('?') and tom!='Direto':
        final = convite(fala,'Direto')
    if (not apoio and gancho.endswith('?')) or chave(final) in (chave(gancho),chave(apoio)):
        final = ''
    def unir(*blocos):
        return '\n\n'.join(s for s in blocos if s)
    reels = unir(gancho,apoio,final)
    curta = gancho or apoio
    if len(curta)>92:
        curta = curta[:89].rsplit(' ',1)[0].rstrip('.,:')+'…'
    shorts = unir(curta, apoio if gancho and len(apoio)<=145 else '')
    if reels==shorts and apoio and not gancho.endswith('?'):
        shorts=curta
    if gancho.endswith('?'):
        motivo = 'A pergunta abre a conversa. A fala traz o contexto.'
    elif re.search(r'\b(mas|nunca|ninguem|porem|so que)\b',chave(gancho+' '+apoio)):
        motivo = 'O contraste chama atenção para a virada da fala.'
    else:
        motivo = 'A ideia central vem antes do convite ao leitor.'
    if apoio.endswith('?'):
        motivo = 'A pergunta do próprio corte dá ao leitor um exemplo para usar.'
    if not apoio:
        motivo = 'Gancho curto baseado na fala. Confira o contexto antes de publicar.'
    return dict(reels=reels,shorts=shorts,motivo=motivo)


def do_corte(meta, raiz):
    from curadoria import perfil_ativo
    fala = ' '.join(c['text'] for c in meta['cues'])
    return sugestoes(fala,meta['title'],meta['scores'],meta.get('tom') or perfil_ativo(raiz).get('tom',''))


if __name__ == '__main__':
    import sys
    caminho = Path(sys.argv[1])
    print(json.dumps(do_corte(json.loads(caminho.read_text(encoding='utf8')),caminho.parents[2])))
