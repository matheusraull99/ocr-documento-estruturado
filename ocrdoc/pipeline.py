# -*- coding: utf-8 -*-
"""Pipeline: OCR -> ancora -> validacao -> correcao provada -> fila de revisao.

Regras que o pipeline nao quebra:

* nenhuma correcao silenciosa — toda troca de caractere vira uma linha de log
  com o antes, o depois e a prova que autorizou a troca;
* campo sem prova estrutural nunca e corrigido, so encaminhado;
* mais de uma hipotese valida e ambiguidade, e ambiguidade e assunto de humano.
"""

import os

from . import ancora as ancora_mod
from . import correcao

#: Abaixo desta confianca o campo vai para revisao humana mesmo se valido.
LIMIAR_CONFIANCA = 0.75


class CampoExtraido:
    """Um campo depois de lido, validado e (talvez) corrigido."""

    def __init__(self, documento_id, nome, tipo, lido, resultado, confianca, palavras, verdade):
        self.documento_id = documento_id
        self.nome = nome
        self.tipo = tipo
        self.lido = lido
        self.valor = resultado.final
        self.resultado = resultado
        self.confianca = confianca
        self.palavras = palavras
        self.verdade = verdade

    @property
    def status(self):
        """Status vindo da analise estrutural."""
        return self.resultado.status

    @property
    def correto(self):
        """O valor final bate com o gabarito do documento sintetico?"""
        return self.valor == self.verdade

    @property
    def precisa_humano(self):
        """Vai para a fila: sem prova, ambiguo, invalido ou confianca baixa."""
        return self.resultado.para_humano or self.confianca < LIMIAR_CONFIANCA


class Processamento:
    """Resultado do lote inteiro: campos, correcoes, fila e log."""

    def __init__(self, motor):
        self.motor = motor
        self.campos = []
        self.correcoes = []
        self.fila = []
        self.log = []

    def registrar(self, nivel, mensagem):
        """Grava uma linha de log estruturada (nivel + mensagem)."""
        self.log.append((nivel, mensagem))
        return mensagem

    @property
    def documentos(self):
        """Ids dos documentos processados, em ordem."""
        vistos = []
        for campo in self.campos:
            if campo.documento_id not in vistos:
                vistos.append(campo.documento_id)
        return vistos

    def resumo(self):
        """Numeros do lote, para o relatorio final do demo."""
        ambiguos = [c for c in self.campos if c.status == correcao.STATUS_AMBIGUO]
        invalidos = [c for c in self.campos if c.status == correcao.STATUS_INVALIDO]
        sem_prova = [c for c in self.campos if c.status == correcao.STATUS_SEM_PROVA]
        return {
            "documentos": len(self.documentos),
            "campos": len(self.campos),
            "ok": sum(1 for c in self.campos if c.status == correcao.STATUS_OK),
            "corrigidos": len(self.correcoes),
            "ambiguos": len(ambiguos),
            "invalidos": len(invalidos),
            "sem_prova": len(sem_prova),
            "fila": len(self.fila),
            "automaticos": sum(1 for c in self.campos if not c.precisa_humano),
            "corretos": sum(1 for c in self.campos if c.correto),
            "hipoteses": sum(c.resultado.testadas for c in self.campos),
        }


def _confianca(base, resultado):
    """Confianca final do campo: a prova estrutural sobe, a duvida derruba."""
    if resultado.status == correcao.STATUS_OK:
        return round(base, 3)
    if resultado.status == correcao.STATUS_CORRIGIDO:
        return round(min(0.93, base + 0.30), 3)
    return round(min(base, 0.45), 3)


def processar_documento(documento, motor, processamento, pasta_recortes=None):
    """Le um documento e devolve seus campos ja validados."""
    palavras = motor.ler(documento)
    extraidos = []
    for nome, configuracao in documento.campos.items():
        texto, usadas = ancora_mod.extrair(
            palavras, configuracao["ancora"], configuracao["direcao"],
            outras_ancoras=[a for a in documento.ancoras if a != configuracao["ancora"]],
        )
        resultado = correcao.analisar(configuracao["tipo"], texto)
        base = min([p.confianca for p in usadas], default=0.0)
        campo = CampoExtraido(
            documento.id, nome, configuracao["tipo"], texto, resultado,
            _confianca(base, resultado), usadas, configuracao["verdade"],
        )
        extraidos.append(campo)
        processamento.campos.append(campo)

        if campo.status == correcao.STATUS_CORRIGIDO:
            processamento.correcoes.append(campo)
            processamento.registrar("OK", "{} {}: {} -> {} ({})".format(
                documento.id, nome, campo.lido, campo.valor, resultado.motivo))
        elif campo.status == correcao.STATUS_OK and campo.lido != campo.verdade:
            processamento.registrar("ERRO", "{} {}: leitura invalida passou como valida".format(
                documento.id, nome))

        if campo.precisa_humano:
            recorte = _recortar(documento, campo, pasta_recortes)
            processamento.fila.append((campo, recorte))
            processamento.registrar("WARN", "{} {}: revisao humana — {}".format(
                documento.id, nome, resultado.motivo or "confianca baixa"))
    return extraidos


def _recortar(documento, campo, pasta):
    """Grava o recorte do trecho do campo, para o humano ver o que o OCR viu."""
    if not pasta or not campo.palavras:
        return None
    os.makedirs(pasta, exist_ok=True)
    x0 = min(p.x for p in campo.palavras)
    y0 = min(p.y for p in campo.palavras)
    x1 = max(p.x + p.largura for p in campo.palavras)
    y1 = max(p.y + p.altura for p in campo.palavras)
    caminho = os.path.join(pasta, "{}-{}.png".format(documento.id, campo.nome))
    documento.renderizar().recortar(x0, y0, x1 - x0, y1 - y0, margem=10).salvar(caminho)
    return caminho


def processar_lote(documentos, motor, pasta_recortes=None):
    """Processa varios documentos com o mesmo motor."""
    processamento = Processamento(motor)
    for documento in documentos:
        processar_documento(documento, motor, processamento, pasta_recortes)
    return processamento
