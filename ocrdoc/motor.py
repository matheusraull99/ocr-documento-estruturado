# -*- coding: utf-8 -*-
"""Motor de OCR atras de uma interface.

O robo nunca fala com o Tesseract direto. Ele pede palavras com caixa e
confianca a um motor. Se `pytesseract` e o binario do Tesseract existirem na
maquina, o motor real le o PNG de verdade. Se nao existirem, entra um motor
simulado deterministico que injeta os erros classicos de OCR (8/B, 0/O, 1/l,
5/S, rn/m) e marca como ilegivel o que caiu embaixo de mancha.

O ponto do projeto e a camada em volta do OCR: com motor real ou simulado, a
extracao por ancora, a validacao estrutural e a fila de revisao sao as mesmas.
"""

import random

from . import correcao


class Palavra:
    """Uma palavra lida pelo OCR, com caixa e confianca."""

    __slots__ = ("texto", "x", "y", "largura", "altura", "confianca")

    def __init__(self, texto, x, y, largura, altura, confianca=1.0):
        self.texto = texto
        self.x = x
        self.y = y
        self.largura = largura
        self.altura = altura
        self.confianca = confianca

    def deslocada(self, dx, dy):
        """Copia da palavra movida no plano (usada em teste de deslocamento)."""
        return Palavra(self.texto, self.x + dx, self.y + dy, self.largura, self.altura,
                       self.confianca)

    def __repr__(self):
        return "Palavra({!r}, {}, {})".format(self.texto, self.x, self.y)


class MotorSimulado:
    """Motor deterministico: degrada o gabarito do documento sintetico.

    Nao enxerga campos nem semantica — mexe em caracteres, como um OCR de
    verdade faria. A mesma semente devolve sempre a mesma leitura.
    """

    nome = "simulado"
    real = False

    def __init__(self, semente=20261109, ruido_base=0.012):
        self.semente = semente
        self.ruido_base = ruido_base

    def ler(self, documento):
        """Devolve as palavras lidas do documento (ja com os erros injetados)."""
        palavras = []
        for indice, base in enumerate(documento.palavras_digitalizadas()):
            aleatorio = random.Random("{}|{}|{}".format(self.semente, documento.id, indice))
            caracteres = list(base.texto)
            ilegiveis = 0
            for posicao in range(len(caracteres)):
                dano = documento.danos.get((indice, posicao))
                atual = caracteres[posicao]
                if dano == "ilegivel":
                    caracteres[posicao] = correcao.ILEGIVEL
                    ilegiveis += 1
                elif dano == "confusao" and atual in correcao.CONFUSOES:
                    caracteres[posicao] = correcao.CONFUSOES[atual]
                elif aleatorio.random() < self.ruido_base * documento.nivel_ruido:
                    if atual in correcao.CONFUSOES:
                        caracteres[posicao] = correcao.CONFUSOES[atual]
            texto = "".join(caracteres)
            confianca = 0.99 - 0.03 * documento.nivel_ruido - 0.22 * ilegiveis
            palavras.append(
                Palavra(texto, base.x, base.y, base.largura, base.altura,
                        round(max(0.05, confianca), 3))
            )
        return palavras


class MotorTesseract:
    """Motor real: le o PNG com pytesseract e devolve palavras com caixa."""

    nome = "tesseract"
    real = True

    def __init__(self, idioma="por", config="--psm 6"):
        import pytesseract  # importado aqui de proposito: dependencia opcional

        self._pytesseract = pytesseract
        self.idioma = idioma
        self.config = config

    def ler(self, documento):
        """OCR de verdade sobre o PNG ja gravado do documento."""
        from PIL import Image

        with Image.open(documento.caminho_png) as imagem:
            dados = self._pytesseract.image_to_data(
                imagem, lang=self.idioma, config=self.config,
                output_type=self._pytesseract.Output.DICT,
            )
        palavras = []
        for i, texto in enumerate(dados["text"]):
            if not texto.strip():
                continue
            confianca = float(dados["conf"][i])
            palavras.append(Palavra(
                texto.strip(), int(dados["left"][i]), int(dados["top"][i]),
                int(dados["width"][i]), int(dados["height"][i]),
                round(max(0.0, confianca) / 100.0, 3),
            ))
        return palavras


def tesseract_disponivel():
    """Ha pytesseract E binario do Tesseract respondendo nesta maquina?"""
    try:
        import pytesseract  # noqa: F401  (so verificamos a presenca)

        pytesseract.get_tesseract_version()
        return True
    except Exception:
        return False


def escolher_motor(semente=20261109, forcar_simulado=False):
    """Escolhe o motor real quando ele existe; caso contrario, o simulado."""
    if not forcar_simulado and tesseract_disponivel():
        try:
            return MotorTesseract()
        except Exception:
            pass
    return MotorSimulado(semente=semente)
