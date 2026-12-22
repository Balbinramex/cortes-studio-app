"""Textos de publicação locais. A transcrição fica separada do rascunho."""
import json
from pathlib import Path
import re
import subprocess
from palavras import tokens

AJUDANTE = Path(__file__).resolve().parents[2] / 'MacOS' / 'TextoPost'

# Cada leitura pede um conjunto de pistas na mesma fala. Os cinco campos são
# abertura, aplicação, convite, título e descrição curta. Nenhum é uma citação.
PAUTAS = [
    (('desconto','cliente|servico|proposta|venda'),
     'O desconto sai do preço. O trabalho sai de onde?',
     'Imagina fechar por menos hoje e descobrir na sexta que a diferença vai sair do seu fim de semana.',
     'Que parte da entrega você renegociaria primeiro?',
     'Quem paga pelo desconto que você deu?',
     'Antes de baixar o preço, coloque lado a lado o valor, o prazo e o que o cliente vai receber.'),
    (('lucro|lucrava|lucrar|lucrei','vendas|vender|vendia|faturamento'),
     'A agenda lotou. E o caixa?',
     'Uma venda a mais pode trazer frete extra, comissão e hora extra. É assim que dá pra vender mais e terminar o mês com menos dinheiro.',
     'Quanto sobrou de verdade na sua última venda?',
     'O custo que passa despercebido quando as vendas crescem',
     'Refaça a conta de um pedido incluindo o tempo gasto depois da entrega.'),
    (('agenda|rotina','horario|semana|minutos|compromissos'),
     'Tem compromisso que só perde horário porque foi marcado com você mesmo.',
     'Chega um pedido de última hora e lá se vai o tempo que você tinha separado pra cuidar do que importa. No calendário, parecia que ia dar.',
     'Qual horário você vai proteger essa semana?',
     'Qual compromisso some primeiro da sua agenda?',
     'Reserve um horário e decida de antemão o que pode justificar uma troca.'),
    (('reuniao','perguntei|pergunta','resposta|diferente'),
     'A reunião termina e a melhor ideia chega por mensagem no caminho de casa.',
     'Tem gente que precisa de silêncio pra organizar o que quer dizer. Se a decisão fecha junto com a reunião, essa pessoa perde a chance de contribuir.',
     'Quem ainda teria algo a acrescentar amanhã?',
     'A ideia que chegou depois da reunião',
     'Deixe um espaço pra respostas por escrito antes de bater o martelo.'),
]

def normal(s):
    return ' '.join(tokens(s))


def eco(texto, fala):
    """Rejeita frases inteiras curtas ou qualquer sequência de seis palavras."""
    fonte = ' ' + normal(fala) + ' '
    for linha in re.split(r'[.!?\n]+', texto):
        palavras = tokens(linha)
        n = min(6, len(palavras))
        if n >= 3 and any(' '+' '.join(palavras[i:i+n])+' ' in fonte
                          for i in range(len(palavras)-n+1)):
            return True
    return False


def pauta(fala):
    t = normal(fala)
    for pistas, *campos in PAUTAS:
        if all(re.search(r'\b(?:'+x+r')\b',t) for x in pistas):
            return campos


def local(fala,tom,tecnica):
    if not AJUDANTE.is_file():
        return None
    pedido = dict(fala=fala[:2400],tom=tom or 'Conversacional',tecnica=tecnica[:350])
    try:
        r = subprocess.run([str(AJUDANTE)], input=json.dumps(pedido,ensure_ascii=False),
                           capture_output=True,text=True,timeout=22,check=True)
        dados=json.loads(r.stdout)
    except (OSError,ValueError,subprocess.SubprocessError):
        return None
    if not isinstance(dados,list) or len(dados)!=5 or not all(isinstance(s,str) for s in dados):
        return None
    linhas=[' '.join(s.split()) for s in dados]
    if not all(6<=len(s)<=lim for s,lim in zip(linhas,(130,310,155,92,200))):
        return None
    tudo=' '.join(linhas)
    if (len(set(map(normal,linhas)))!=5 or not linhas[2].endswith('?')
            or re.search(r'[#@]|https?://|\b(?:gancho|cta|transcri[cç][aã]o|legenda|shorts|reels)\b',tudo,re.I)
            or set(re.findall(r'\d+',tudo))-set(re.findall(r'\d+',fala))
            or eco('\n'.join(linhas),fala)):
        return None
    return linhas


def sugestoes(fala,titulo='',scores=(),tom='',*,tecnica='',automatico=False):
    if not fala.strip() and not automatico:
        raise ValueError('Confira a transcrição antes de sugerir uma legenda.')
    partes=pauta(fala)
    origem='Aplicação editorial'
    if partes and eco('\n'.join(partes),fala):
        partes=None
    if not partes and len(tokens(fala))>=8:
        partes=local(fala,tom,tecnica)
        origem='Rascunho local'
    if not partes:
        if automatico:
            return dict(reels='',shorts='',motivo='Revise a fala antes de escrever.')
        raise ValueError('Não encontrei um ângulo seguro para essa fala. Revise o trecho ou escreva o texto na fila.')
    gancho,exemplo,convite,titulo_curto,dica=partes
    if origem=='Aplicação editorial':
        if tom=='Direto':
            convite=dica
        elif tom=='Didático':
            exemplo,convite=dica,convite
    reels='\n\n'.join([gancho,exemplo,convite])
    shorts=titulo_curto+'\n\n'+dica
    return dict(reels=reels,shorts=shorts,motivo=origem+' · Confira o contexto antes de publicar.')


def do_corte(meta, raiz):
    from curadoria import perfil_ativo
    fala=' '.join(c['text'] for c in meta['cues'])
    return sugestoes(fala,meta['title'],meta['scores'],meta.get('tom') or perfil_ativo(raiz).get('tom',''))


if __name__=='__main__':
    import sys
    caminho=Path(sys.argv[1])
    print(json.dumps(do_corte(json.loads(caminho.read_text(encoding='utf8')),caminho.parents[2])))
