"""Busca literal no texto reconhecido. Todos os tempos usam o relógio da fonte."""
import re
import unicodedata


def tokens(texto):
    s = unicodedata.normalize('NFD', texto.casefold())
    return re.findall(r'[^\W_]+', ''.join(c for c in s if not unicodedata.combining(c)))


def preparar(texto):
    if not texto.strip():
        return {}
    if len(texto) > 1000:
        raise ValueError('Use até 1.000 caracteres em Palavras-chave.')
    indice = {}
    for termo in re.split(r'[,;\n]', texto):
        chave = tuple(tokens(termo))
        if not chave:
            continue
        if len(chave) > 12:
            raise ValueError('Separe as expressões por vírgulas. Use até 12 palavras por expressão.')
        indice.setdefault(chave[0], {})[chave] = ' '.join(termo.split())
    if not indice:
        raise ValueError('Preencha Palavras-chave com uma palavra ou deixe o campo vazio.')
    return indice


def ocorrencias(w, indice):
    # Um segmento do reconhecedor pode corresponder a mais de uma palavra.
    itens, pos = [], []
    for i, (_, _, fala) in enumerate(w):
        for token in tokens(fala):
            itens.append(token)
            pos.append(i)
    for k, token in enumerate(itens):
        for chave, nome in indice.get(token, {}).items():
            if tuple(itens[k:k+len(chave)]) != chave:
                continue
            i, j = pos[k], pos[k+len(chave)-1]
            if w[j][1] - w[i][0] <= 24 and all(w[n][0]-w[n-1][1] <= 3 for n in range(i+1, j+1)):
                yield i, j, nome


def selecionar(w, indice, ate=None):
    """ate marca a última fala estável na live. None indica fim da gravação."""
    grupos = []
    for i, j, nome in ocorrencias(w, indice):
        a, b = w[i][0], w[j][1]
        if grupos and a <= grupos[-1][2] and b <= w[grupos[-1][0]][0] + 45:
            g = grupos[-1]
            g[1] = max(g[1], j)
            g[2] = min(w[g[0]][0] + 45, max(g[2], b + 20))
            if nome not in g[3]:
                g[3].append(nome)
        else:
            grupos.append([i, j, b + 20, [nome]])
    resultado = []
    anterior = -1
    for i, j, fim, nomes in grupos:
        if ate is not None and fim > ate:
            break
        inicio = w[i][0] - 12
        a, b = i, j
        while a > anterior + 1 and w[a-1][0] >= inicio:
            a -= 1
        while b+1 < len(w) and w[b+1][1] <= fim:
            b += 1
        # Prefira uma frase inteira perto da borda sem excluir a ocorrência.
        for n in range(a, i):
            if w[n][1] > inicio+3:
                break
            if w[n][2].endswith(('.', '!', '?')) or w[n+1][0]-w[n][1] >= .65:
                a = n+1
                break
        for n in range(b, j-1, -1):
            if w[n][1] < fim-3:
                break
            if w[n][2].endswith(('.', '!', '?')):
                b = n
                break
        resultado.append((a, b, 'Palavra-chave • ' + ', '.join(nomes)))
        anterior = b
    return resultado
