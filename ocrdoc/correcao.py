# -*- coding: utf-8 -*-
"""Correcao por hipotese, nunca por adivinhacao.

Regra do projeto, em uma frase: so se corrige o que o proprio campo sabe provar,
e so quando exatamente uma hipotese fecha a prova. Duas hipoteses validas viram
ambiguidade e vao para revisao humana. Nenhuma correcao acontece calada.
"""

import itertools

from . import validacao

#: Confusoes classicas de OCR, nos dois sentidos.
CONFUSOES = {
    "8": "B", "B": "8",
    "0": "O", "O": "0",
    "1": "l", "l": "1",
    "5": "S", "S": "5",
    "6": "G", "G": "6",
    "2": "Z", "Z": "2",
}

#: Confusoes de dois caracteres (o classico "rn" lido como "m").
DIGRAFOS = (("rn", "m"), ("m", "rn"))

#: Caractere que o motor devolve quando nao conseguiu ler (mancha, borrao).
ILEGIVEL = "?"

#: Alfabeto esperado por tipo de campo. Caractere de dentro do alfabeto e tido
#: como lido corretamente; caractere de fora e que vira hipotese. Sem isso, um
#: codigo de barras de 44 digitos geraria milhoes de leituras alternativas
#: inuteis — e um digito lido num campo numerico raramente e o erro.
ALFABETOS = {
    "cpf": "0123456789.-",
    "cnpj": "0123456789./-",
    "boleto": "0123456789",
    "cep": "0123456789-",
    "data": "0123456789/",
    "valor": "0123456789.,",
}
DIGITOS = "0123456789"

#: Teto de hipoteses testadas por campo; acima disso o campo vai para humano.
LIMITE_HIPOTESES = 20000

STATUS_OK = "ok"
STATUS_CORRIGIDO = "corrigido"
STATUS_AMBIGUO = "ambiguo"
STATUS_INVALIDO = "invalido"
STATUS_SEM_PROVA = "sem_prova"


class Resultado:
    """Desfecho da analise de um campo lido pelo OCR."""

    def __init__(self, status, lido, final, hipoteses=(), testadas=0, motivo=""):
        self.status = status
        self.lido = lido
        self.final = final
        self.hipoteses = list(hipoteses)
        self.testadas = testadas
        self.motivo = motivo

    @property
    def corrigido(self):
        """Houve troca de caractere aprovada pela prova estrutural?"""
        return self.status == STATUS_CORRIGIDO

    @property
    def para_humano(self):
        """O campo precisa de olho humano?"""
        return self.status in (STATUS_AMBIGUO, STATUS_INVALIDO, STATUS_SEM_PROVA)

    def __repr__(self):
        return "Resultado({}, {!r} -> {!r})".format(self.status, self.lido, self.final)


def _bases_por_digrafo(texto):
    """Variantes do texto trocando 'rn' por 'm' e vice-versa (uma troca por vez)."""
    bases = [texto]
    for origem, destino in DIGRAFOS:
        inicio = 0
        while True:
            posicao = texto.find(origem, inicio)
            if posicao < 0:
                break
            bases.append(texto[:posicao] + destino + texto[posicao + len(origem):])
            inicio = posicao + 1
    vistos = []
    for item in bases:
        if item not in vistos:
            vistos.append(item)
    return vistos


def _alternativas(caractere, alfabeto=None):
    """Leituras alternativas plausiveis para um caractere lido.

    Sem alfabeto (campo livre), so as confusoes classicas. Com alfabeto, o
    caractere valido e mantido como esta e o invalido vira hipotese: a troca
    classica quando ela existe, qualquer digito quando o motor nao leu nada.
    """
    if alfabeto is None:
        trocado = CONFUSOES.get(caractere)
        return [caractere, trocado] if trocado else [caractere]
    if caractere in alfabeto:
        return [caractere]
    trocado = CONFUSOES.get(caractere)
    if trocado and trocado in alfabeto:
        return [trocado]
    return list(alfabeto)


def contar_hipoteses(texto, alfabeto=None):
    """Quantas leituras alternativas o texto admite (produto das posicoes)."""
    total = 0
    for base in _bases_por_digrafo(texto):
        parcial = 1
        for caractere in base:
            parcial *= len(_alternativas(caractere, alfabeto))
            if parcial > LIMITE_HIPOTESES:
                return LIMITE_HIPOTESES + 1
        total += parcial
    return total


def gerar_hipoteses(texto, alfabeto=None, limite=LIMITE_HIPOTESES):
    """Gera as leituras alternativas do texto, comecando pela lida como esta."""
    vistos = set()
    saida = []
    for base in _bases_por_digrafo(texto):
        opcoes = [_alternativas(caractere, alfabeto) for caractere in base]
        for combinacao in itertools.product(*opcoes):
            candidato = "".join(combinacao)
            if candidato in vistos:
                continue
            vistos.add(candidato)
            saida.append(candidato)
            if len(saida) >= limite:
                return saida
    return saida


def analisar(tipo, lido):
    """Decide o destino de um campo lido: aceitar, corrigir ou mandar para humano.

    Devolve um :class:`Resultado`. A unica situacao em que o texto muda e quando
    exatamente uma hipotese fecha a prova estrutural do tipo.
    """
    lido = "" if lido is None else lido
    alfabeto = ALFABETOS.get(tipo)
    limpo = alfabeto is None or all(c in alfabeto for c in lido)
    if limpo and validacao.validar(tipo, lido):
        return Resultado(STATUS_OK, lido, lido, [lido], 1, "leitura ja valida")

    if not validacao.verificavel(tipo):
        return Resultado(
            STATUS_SEM_PROVA, lido, lido, [], 0,
            "campo sem prova estrutural: correcao automatica proibida",
        )

    if contar_hipoteses(lido, alfabeto) > LIMITE_HIPOTESES:
        return Resultado(
            STATUS_AMBIGUO, lido, lido, [], LIMITE_HIPOTESES,
            "leitura degradada demais: acima de {} hipoteses".format(LIMITE_HIPOTESES),
        )

    hipoteses = gerar_hipoteses(lido, alfabeto)
    validas = [h for h in hipoteses if validacao.validar(tipo, h)]

    if len(validas) == 1:
        return Resultado(
            STATUS_CORRIGIDO, lido, validas[0], validas, len(hipoteses),
            "unica hipotese que fecha {}".format(validacao.prova_de(tipo)),
        )
    if len(validas) > 1:
        return Resultado(
            STATUS_AMBIGUO, lido, lido, validas, len(hipoteses),
            "{} hipoteses fecham {} — sem criterio para escolher".format(
                len(validas), validacao.prova_de(tipo)
            ),
        )
    return Resultado(
        STATUS_INVALIDO, lido, lido, [], len(hipoteses),
        "nenhuma hipotese fecha {}".format(validacao.prova_de(tipo)),
    )
