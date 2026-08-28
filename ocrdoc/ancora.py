# -*- coding: utf-8 -*-
"""Extracao por ancora textual, nao por coordenada absoluta.

Documento digitalizado anda. Uma via fotografada torta desloca tudo alguns
pixels e gira o resto. Procurar o rotulo "VALOR:" e ler o que vem a direita (ou
na linha de baixo) sobrevive a isso; recortar o retangulo (x=420, y=310)
sobrevive ate a primeira folha alimentada torta no scanner.
"""

TROCA_CANONICA = {
    "0": "O", "8": "B", "5": "S", "1": "I", "l": "I", "6": "G", "2": "Z", "m": "M",
}


def canonizar(texto):
    """Forma comparavel de um rotulo, absorvendo as confusoes tipicas de OCR."""
    limpo = "".join(c for c in (texto or "").upper() if c.isalnum())
    return "".join(TROCA_CANONICA.get(c, TROCA_CANONICA.get(c.lower(), c)) for c in limpo)


def distancia(a, b):
    """Distancia de edicao simples entre duas strings curtas."""
    if a == b:
        return 0
    anterior = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        atual = [i]
        for j, cb in enumerate(b, 1):
            atual.append(min(anterior[j] + 1, atual[j - 1] + 1, anterior[j - 1] + (ca != cb)))
        anterior = atual
    return anterior[-1]


def parece_ancora(palavra, ancora, tolerancia=1):
    """A palavra lida corresponde ao rotulo procurado, mesmo mal lida?"""
    alvo = canonizar(ancora)
    lida = canonizar(palavra)
    if not lida:
        return False
    return distancia(lida, alvo) <= tolerancia


def agrupar_linhas(palavras, tolerancia_y=12, inclinacao=0.12):
    """Agrupa palavras em linhas por proximidade vertical.

    A tolerancia cresce com a distancia horizontal (``inclinacao``): numa via
    fotografada torta, a mesma linha desce alguns pixels a cada centena de
    pixels para a direita. Sem isso, o rotulo e o valor caem em linhas
    diferentes e a extracao por ancora perde o campo.
    """
    restantes = sorted(palavras, key=lambda p: (p.y, p.x))
    linhas = []
    for palavra in restantes:
        centro_atual = palavra.y + palavra.altura / 2
        for linha in linhas:
            vizinha = min(linha, key=lambda p: abs(p.x - palavra.x))
            centro = vizinha.y + vizinha.altura / 2
            limite = tolerancia_y + inclinacao * abs(vizinha.x - palavra.x)
            if abs(centro_atual - centro) <= limite:
                linha.append(palavra)
                break
        else:
            linhas.append([palavra])
    for linha in linhas:
        linha.sort(key=lambda p: p.x)
    linhas.sort(key=lambda linha: min(p.y for p in linha))
    return linhas


def localizar_ancora(palavras, ancora):
    """Devolve (indice_da_linha, indice_na_linha, linhas) do rotulo procurado."""
    linhas = agrupar_linhas(palavras)
    for i, linha in enumerate(linhas):
        for j, palavra in enumerate(linha):
            if parece_ancora(palavra.texto, ancora):
                return i, j, linhas
    return None, None, linhas


def extrair(palavras, ancora, direcao="direita", maximo=6, outras_ancoras=()):
    """Extrai o valor ligado a um rotulo.

    ``direcao='direita'`` le o restante da linha do rotulo; ``'abaixo'`` le a
    linha seguinte inteira. A leitura para quando encontra outro rotulo conhecido.
    Devolve ``(texto, [palavras usadas])`` — texto vazio se o rotulo nao aparece.
    """
    i, j, linhas = localizar_ancora(palavras, ancora)
    if i is None:
        return "", []

    if direcao == "abaixo":
        if i + 1 >= len(linhas):
            return "", []
        candidatas = linhas[i + 1][:maximo]
    else:
        candidatas = linhas[i][j + 1:j + 1 + maximo]

    usadas = []
    for palavra in candidatas:
        if any(parece_ancora(palavra.texto, outra) for outra in outras_ancoras):
            break
        usadas.append(palavra)
    return " ".join(p.texto for p in usadas), usadas


def extrair_por_coordenada(palavras, caixa):
    """Extracao ingenua por retangulo fixo — existe para mostrar que ela quebra."""
    x0, y0, x1, y1 = caixa
    dentro = [
        p for p in palavras
        if x0 <= p.x + p.largura / 2 <= x1 and y0 <= p.y + p.altura / 2 <= y1
    ]
    dentro.sort(key=lambda p: (p.y, p.x))
    return " ".join(p.texto for p in dentro)
