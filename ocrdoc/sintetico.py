# -*- coding: utf-8 -*-
"""Documentos sinteticos: comprovantes e boletos ficticios desenhados por codigo.

Nada aqui vem de documento real. A pagina e uma matriz de tons de cinza escrita
com uma fonte bitmap, e depois e propositalmente estragada: contraste irregular,
ruido, manchas e uma via "fotografada torta" com alguns graus de rotacao.

O plano de degradacao de cada documento e explicito (lista ``danos``) para o
demo ser reproduzivel — o motor de OCR nao ve esse plano, ele so recebe
caracteres para estragar.
"""

import math
import os
import random

from . import imagem as img
from . import validacao
from .motor import Palavra

ESCALA = 3
AVANCO = (5 + 1) * ESCALA
ALTURA_LINHA_TEXTO = 7 * ESCALA
LARGURA_PAGINA = 900
ALTURA_PAGINA = 560
MARGEM_X = 50
MARGEM_Y = 44
ESPACO_LINHA = 40
COLUNA_VALOR = MARGEM_X + 16 * AVANCO

NOMES = [
    "MARIA DA SILVA SANTOS", "JOAO PEREIRA LIMA", "ANA CAROLINA MOURA",
    "CARLOS EDUARDO ROCHA", "FERNANDA GOMES ALVES", "RICARDO NUNES BARROS",
]
EMPRESAS = [
    "COMERCIAL AURORA LTDA", "TRANSPORTES MIRANTE ME", "PAPELARIA CENTRAL EIRELI",
    "SERVICOS ORION LTDA", "DISTRIBUIDORA VALE AZUL", "OFICINA RONDA MECANICA",
]


class Documento:
    """Um documento sintetico: pagina desenhavel + gabarito de campos."""

    def __init__(self, doc_id, tipo, palavras_base, campos, nivel_ruido, rotacao, manchas,
                 deslocamento=(0, 0)):
        self.id = doc_id
        self.tipo = tipo
        self.palavras_base = palavras_base
        self.campos = campos
        self.nivel_ruido = nivel_ruido
        self.rotacao = rotacao
        self.manchas = manchas
        self.deslocamento = deslocamento
        self.danos = {}
        self.caminho_png = None
        self._digitalizadas = None

    @property
    def ancoras(self):
        """Todos os rotulos conhecidos do documento (servem de parada na leitura)."""
        return [campo["ancora"] for campo in self.campos.values()]

    def palavras_digitalizadas(self):
        """Gabarito com as caixas ja giradas — o documento na mesa, torto."""
        if self._digitalizadas is None:
            radianos = math.radians(self.rotacao)
            cos_a, sen_a = math.cos(radianos), math.sin(radianos)
            cx, cy = LARGURA_PAGINA / 2.0, ALTURA_PAGINA / 2.0
            saida = []
            desloca_x, desloca_y = self.deslocamento
            for palavra in self.palavras_base:
                dx, dy = palavra.x - cx, palavra.y - cy
                nx = int(cx + dx * cos_a - dy * sen_a) + desloca_x
                ny = int(cy + dx * sen_a + dy * cos_a) + desloca_y
                saida.append(Palavra(palavra.texto, nx, ny, palavra.largura, palavra.altura))
            self._digitalizadas = saida
        return self._digitalizadas

    def marcar_dano(self, campo, indice_caractere, tipo_dano):
        """Programa um dano no n-esimo caractere do valor de um campo."""
        percorridos = 0
        for indice_palavra in self.campos[campo]["palavras"]:
            texto = self.palavras_base[indice_palavra].texto
            if percorridos + len(texto) > indice_caractere:
                posicao = indice_caractere - percorridos
                self.danos[(indice_palavra, posicao)] = tipo_dano
                if tipo_dano == "ilegivel":
                    palavra = self.palavras_base[indice_palavra]
                    self.manchas.append((
                        palavra.x + self.deslocamento[0] + posicao * AVANCO + AVANCO // 2,
                        palavra.y + self.deslocamento[1] + ALTURA_LINHA_TEXTO // 2,
                        18,
                    ))
                return True
            percorridos += len(texto)
        return False

    def renderizar(self):
        """Desenha a pagina, suja e gira — devolve a :class:`Imagem`."""
        pagina = img.Imagem(LARGURA_PAGINA, ALTURA_PAGINA)
        pagina.retangulo(20, 20, LARGURA_PAGINA - 20, 22, 90)
        pagina.retangulo(20, ALTURA_PAGINA - 22, LARGURA_PAGINA - 20, ALTURA_PAGINA - 20, 90)
        desloca_x, desloca_y = self.deslocamento
        for palavra in self.palavras_base:
            pagina.texto(palavra.x + desloca_x, palavra.y + desloca_y, palavra.texto,
                         ESCALA, tinta=35)
        pagina.linha_h(MARGEM_X, LARGURA_PAGINA - MARGEM_X, MARGEM_Y + 30, 150)
        for cx, cy, raio in self.manchas:
            pagina.mancha(cx, cy, raio, forca=135)
        pagina.contraste(1.0 - 0.06 * self.nivel_ruido, brilho=-4 * self.nivel_ruido)
        pagina.ruido(0.004 * self.nivel_ruido, random.Random("ruido|" + self.id))
        if abs(self.rotacao) > 0.01:
            pagina = pagina.girar(self.rotacao)
        return pagina

    def salvar_png(self, pasta):
        """Grava o PNG do documento e guarda o caminho (usado pelo motor real)."""
        os.makedirs(pasta, exist_ok=True)
        self.caminho_png = os.path.join(pasta, "{}.png".format(self.id))
        self.renderizar().salvar(self.caminho_png)
        return self.caminho_png


def _escrever(palavras, x, y, texto):
    """Coloca um trecho na pagina, devolvendo os indices das palavras criadas."""
    indices = []
    cursor = x
    for pedaco in texto.split(" "):
        if not pedaco:
            cursor += AVANCO
            continue
        largura = len(pedaco) * AVANCO - ESCALA
        indices.append(len(palavras))
        palavras.append(Palavra(pedaco, cursor, y, largura, ALTURA_LINHA_TEXTO))
        cursor += largura + AVANCO
    return indices


def _cpf_valido(aleatorio):
    """Sorteia um CPF ficticio com DV correto."""
    base = "".join(str(aleatorio.randint(0, 9)) for _ in range(9))
    numero = base + validacao._dv_cpf(base)
    return "{}.{}.{}-{}".format(numero[:3], numero[3:6], numero[6:9], numero[9:])


def _cnpj_valido(aleatorio):
    """Sorteia um CNPJ ficticio com DV correto."""
    base = "".join(str(aleatorio.randint(0, 9)) for _ in range(8)) + "0001"
    numero = base + validacao._dv_cnpj(base)
    return "{}.{}.{}/{}-{}".format(
        numero[:2], numero[2:5], numero[5:8], numero[8:12], numero[12:]
    )


def _valor(aleatorio):
    """Sorteia um valor em reais no formato brasileiro."""
    centavos = aleatorio.randint(3_000, 900_000)
    inteiro, resto = divmod(centavos, 100)
    milhares = "{:,}".format(inteiro).replace(",", ".")
    return "{},{:02d}".format(milhares, resto), centavos


def _data(aleatorio):
    """Sorteia uma data plausivel de novembro/dezembro de 2026."""
    dia = aleatorio.randint(1, 28)
    mes = aleatorio.choice((11, 12))
    return "{:02d}/{:02d}/2026".format(dia, mes)


def _cep(aleatorio):
    """Sorteia um CEP ficticio."""
    return "{:05d}-{:03d}".format(aleatorio.randint(1000, 99999), aleatorio.randint(0, 999))


def _comprovante(doc_id, aleatorio, nivel_ruido, rotacao):
    """Monta um comprovante de pagamento ficticio."""
    palavras = []
    campos = {}
    y = MARGEM_Y
    _escrever(palavras, MARGEM_X, y, "COMPROVANTE DE PAGAMENTO")
    y += ESPACO_LINHA + 16
    valor, _ = _valor(aleatorio)
    linhas = [
        ("pagador", "texto", "PAGADOR:", aleatorio.choice(NOMES)),
        ("cpf", "cpf", "CPF:", _cpf_valido(aleatorio)),
        ("data", "data", "DATA:", _data(aleatorio)),
        ("valor", "valor", "VALOR:", valor),
        ("cep", "cep", "CEP:", _cep(aleatorio)),
    ]
    for nome, tipo, rotulo, texto in linhas:
        _escrever(palavras, MARGEM_X, y, rotulo)
        indices = _escrever(palavras, COLUNA_VALOR, y, texto)
        campos[nome] = {
            "tipo": tipo, "ancora": rotulo.rstrip(":"), "direcao": "direita",
            "verdade": texto, "palavras": indices,
        }
        y += ESPACO_LINHA
    y += 12
    _escrever(palavras, MARGEM_X, y, "AUTENTICACAO MECANICA - VIA DO CLIENTE")
    return Documento(doc_id, "comprovante", palavras, campos, nivel_ruido, rotacao, [])


def _boleto(doc_id, aleatorio, nivel_ruido, rotacao):
    """Monta um boleto bancario ficticio, com codigo de barras de DV valido."""
    palavras = []
    campos = {}
    y = MARGEM_Y
    _escrever(palavras, MARGEM_X, y, "BOLETO BANCARIO - FICHA DE COMPENSACAO")
    y += ESPACO_LINHA + 16
    valor, centavos = _valor(aleatorio)
    barras = validacao.monta_boleto(
        str(aleatorio.choice((104, 237, 341))), "9", aleatorio.randint(9000, 9900),
        centavos, "".join(str(aleatorio.randint(0, 9)) for _ in range(25)),
    )
    linhas = [
        ("beneficiario", "texto", "BENEFICIARIO:", aleatorio.choice(EMPRESAS)),
        ("cnpj", "cnpj", "CNPJ:", _cnpj_valido(aleatorio)),
        ("vencimento", "data", "VENCIMENTO:", _data(aleatorio)),
        ("valor", "valor", "VALOR:", valor),
        ("cep", "cep", "CEP:", _cep(aleatorio)),
    ]
    for nome, tipo, rotulo, texto in linhas:
        _escrever(palavras, MARGEM_X, y, rotulo)
        indices = _escrever(palavras, COLUNA_VALOR, y, texto)
        campos[nome] = {
            "tipo": tipo, "ancora": rotulo.rstrip(":"), "direcao": "direita",
            "verdade": texto, "palavras": indices,
        }
        y += ESPACO_LINHA
    y += 10
    _escrever(palavras, MARGEM_X, y, "CODIGO DE BARRAS:")
    y += ESPACO_LINHA - 6
    indices = _escrever(palavras, MARGEM_X, y, barras)
    campos["barras"] = {
        "tipo": "boleto", "ancora": "CODIGO", "direcao": "abaixo",
        "verdade": barras, "palavras": indices,
    }
    return Documento(doc_id, "boleto", palavras, campos, nivel_ruido, rotacao, [])


#: Lote do demo: 12 documentos com plano de degradacao declarado.
#: Cada linha e (id, tipo, nivel de ruido, rotacao, deslocamento, danos), e cada
#: dano e (campo, indice do caractere no valor, tipo de dano).
LOTE = [
    ("DOC-001", "comprovante", 1, 0.0, (0, 0), []),
    ("DOC-002", "comprovante", 2, 0.6, (0, 0), [("cpf", 4, "confusao")]),
    ("DOC-003", "boleto", 2, -0.8, (4, -3), [("barras", 12, "confusao")]),
    ("DOC-004", "comprovante", 3, 1.2, (0, 6), [("data", 1, "confusao")]),
    ("DOC-005", "boleto", 2, 0.5, (-6, 2), [("cnpj", 6, "confusao")]),
    ("DOC-006", "comprovante", 3, -1.5, (8, -4), [("cep", 3, "confusao")]),
    ("DOC-007", "boleto", 6, 2.6, (34, 26),
     [("barras", 9, "ilegivel"), ("barras", 33, "ilegivel")]),
    ("DOC-008", "comprovante", 5, 1.8, (-18, 14),
     [("cpf", 2, "ilegivel"), ("cpf", 9, "ilegivel")]),
    ("DOC-009", "comprovante", 3, 0.7, (0, 0), [("valor", 2, "confusao")]),
    ("DOC-010", "boleto", 4, -1.1, (12, 9), [("cnpj", 6, "confusao")]),
    ("DOC-011", "comprovante", 4, 1.4, (-9, 5), [("cpf", 8, "ilegivel")]),
    ("DOC-012", "boleto", 3, -2.2, (16, -11),
     [("barras", 5, "confusao"), ("barras", 20, "confusao")]),
]


def gerar_lote(semente=20261109, pasta=None):
    """Gera os 12 documentos do demo, gravando os PNGs se ``pasta`` for dada."""
    documentos = []
    for doc_id, tipo, nivel, rotacao, deslocamento, danos in LOTE:
        aleatorio = random.Random("{}|{}".format(semente, doc_id))
        construtor = _comprovante if tipo == "comprovante" else _boleto
        documento = construtor(doc_id, aleatorio, nivel, rotacao)
        documento.deslocamento = deslocamento
        for campo, indice, dano in danos:
            documento.marcar_dano(campo, indice, dano)
        if pasta:
            documento.salvar_png(pasta)
        documentos.append(documento)
    return documentos
