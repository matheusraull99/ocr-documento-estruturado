# -*- coding: utf-8 -*-
"""Imagem em tons de cinza escrita a mao com zlib + struct (sem Pillow).

Suficiente para o que o projeto precisa: desenhar texto com a fonte bitmap,
sujar a pagina (ruido, manchas, contraste), girar alguns graus e gravar PNG.
"""

import math
import struct
import zlib

from . import fonte

BRANCO = 255
PRETO = 0


class Imagem:
    """Matriz de tons de cinza (0=preto, 255=branco) com operacoes simples."""

    def __init__(self, largura, altura, fundo=BRANCO):
        self.largura = largura
        self.altura = altura
        self.pixels = [[fundo] * largura for _ in range(altura)]

    def ponto(self, x, y, valor):
        """Pinta um pixel, ignorando coordenadas fora da pagina."""
        if 0 <= x < self.largura and 0 <= y < self.altura:
            self.pixels[y][x] = max(0, min(255, valor))

    def ler(self, x, y):
        """Le um pixel; fora da pagina devolve branco."""
        if 0 <= x < self.largura and 0 <= y < self.altura:
            return self.pixels[y][x]
        return BRANCO

    def retangulo(self, x0, y0, x1, y1, valor):
        """Preenche um retangulo solido."""
        for y in range(y0, y1):
            for x in range(x0, x1):
                self.ponto(x, y, valor)

    def linha_h(self, x0, x1, y, valor=120, espessura=1):
        """Desenha uma linha horizontal (usada nos filetes do documento)."""
        for dy in range(espessura):
            for x in range(x0, x1):
                self.ponto(x, y + dy, valor)

    def texto(self, x, y, conteudo, escala=2, tinta=30):
        """Escreve texto com a fonte bitmap e devolve a caixa (x, y, w, h)."""
        cursor = x
        for caractere in conteudo:
            desenho = fonte.glifo(caractere)
            for linha_i, linha in enumerate(desenho):
                for coluna_i, marca in enumerate(linha):
                    if marca == "1":
                        self.retangulo(
                            cursor + coluna_i * escala,
                            y + linha_i * escala,
                            cursor + (coluna_i + 1) * escala,
                            y + (linha_i + 1) * escala,
                            tinta,
                        )
            cursor += (fonte.LARGURA + 1) * escala
        largura = cursor - x
        return (x, y, largura, fonte.ALTURA * escala)

    def recortar(self, x, y, largura, altura, margem=6):
        """Devolve uma nova Imagem com o pedaco pedido (com folga)."""
        x0 = max(0, x - margem)
        y0 = max(0, y - margem)
        x1 = min(self.largura, x + largura + margem)
        y1 = min(self.altura, y + altura + margem)
        recorte = Imagem(max(1, x1 - x0), max(1, y1 - y0))
        for yy in range(y0, y1):
            for xx in range(x0, x1):
                recorte.pixels[yy - y0][xx - x0] = self.pixels[yy][xx]
        return recorte

    def contraste(self, fator, brilho=0):
        """Achata ou estica o contraste em torno do cinza medio."""
        for y in range(self.altura):
            linha = self.pixels[y]
            for x in range(self.largura):
                valor = int(128 + (linha[x] - 128) * fator + brilho)
                linha[x] = max(0, min(255, valor))

    def ruido(self, intensidade, aleatorio):
        """Aplica ruido sal-e-pimenta leve, controlado pelo Random recebido."""
        for y in range(self.altura):
            linha = self.pixels[y]
            for x in range(self.largura):
                if aleatorio.random() < intensidade:
                    linha[x] = max(0, min(255, linha[x] + aleatorio.choice((-90, 90))))

    def mancha(self, cx, cy, raio, forca=70):
        """Escurece uma regiao circular, imitando sujeira ou sombra do celular."""
        for y in range(cy - raio, cy + raio):
            for x in range(cx - raio, cx + raio):
                distancia = math.hypot(x - cx, y - cy)
                if distancia <= raio:
                    peso = 1.0 - (distancia / raio)
                    self.ponto(x, y, self.ler(x, y) - int(forca * peso))

    def girar(self, graus):
        """Gira a pagina alguns graus (vizinho mais proximo), fundo branco."""
        radianos = math.radians(graus)
        cos_a, sen_a = math.cos(radianos), math.sin(radianos)
        cx, cy = self.largura / 2.0, self.altura / 2.0
        saida = Imagem(self.largura, self.altura)
        for y in range(self.altura):
            for x in range(self.largura):
                dx, dy = x - cx, y - cy
                ox = int(cx + dx * cos_a + dy * sen_a)
                oy = int(cy - dx * sen_a + dy * cos_a)
                if 0 <= ox < self.largura and 0 <= oy < self.altura:
                    saida.pixels[y][x] = self.pixels[oy][ox]
        return saida

    def para_png(self):
        """Serializa a imagem como PNG de 8 bits em tons de cinza."""
        cru = bytearray()
        for linha in self.pixels:
            cru.append(0)  # filtro "None" por linha
            cru.extend(linha)

        def bloco(tipo, dados):
            corpo = tipo + dados
            return (
                struct.pack(">I", len(dados))
                + corpo
                + struct.pack(">I", zlib.crc32(corpo) & 0xFFFFFFFF)
            )

        cabecalho = struct.pack(">IIBBBBB", self.largura, self.altura, 8, 0, 0, 0, 0)
        return (
            b"\x89PNG\r\n\x1a\n"
            + bloco(b"IHDR", cabecalho)
            + bloco(b"IDAT", zlib.compress(bytes(cru), 6))
            + bloco(b"IEND", b"")
        )

    def salvar(self, caminho):
        """Grava o PNG no disco."""
        with open(caminho, "wb") as arquivo:
            arquivo.write(self.para_png())
        return caminho
