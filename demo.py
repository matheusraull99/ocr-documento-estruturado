# -*- coding: utf-8 -*-
"""Demo de ponta a ponta: gera documentos sinteticos, le, valida e corrige.

Roda offline e sem servico pago. Se o Tesseract estiver instalado, o OCR e real;
se nao estiver, entra o motor simulado deterministico — o demo diz qual rodou.

    python demo.py
"""

import os
import shutil
import sys
import time

from ocrdoc import ancora, correcao, motor, pipeline, sintetico

PASTA_SAIDA = "saidas"
PASTA_DOCS = os.path.join(PASTA_SAIDA, "documentos")
PASTA_RECORTES = os.path.join(PASTA_SAIDA, "revisao")


def linha(texto=""):
    """Imprime uma linha do log do demo."""
    print(texto)


def bloco(titulo):
    """Cabecalho de secao."""
    linha()
    linha("--- {} ---".format(titulo))


def main():
    """Executa o lote completo e imprime o relatorio."""
    inicio = time.time()
    if os.path.isdir(PASTA_SAIDA):
        shutil.rmtree(PASTA_SAIDA)

    linha("ocr-documento-estruturado — OCR com prova: ancora, DV e fila de revisao")

    bloco("1. documentos sinteticos (PNG desenhado por codigo, zlib+struct)")
    documentos = sintetico.gerar_lote(pasta=PASTA_DOCS)
    bytes_totais = sum(os.path.getsize(d.caminho_png) for d in documentos)
    comprovantes = sum(1 for d in documentos if d.tipo == "comprovante")
    linha("[OK] {} documentos gerados: {} comprovantes e {} boletos ({} KB de PNG)".format(
        len(documentos), comprovantes, len(documentos) - comprovantes, bytes_totais // 1024))
    tortos = [d for d in documentos if abs(d.rotacao) >= 1.0]
    linha("[OK] ruido, mancha e contraste aplicados; {} vias 'fotografadas tortas'".format(
        len(tortos)))
    linha("     pior rotacao: {} com {:+.1f} grau".format(
        max(tortos, key=lambda d: abs(d.rotacao)).id,
        max(d.rotacao for d in tortos if abs(d.rotacao) == max(abs(x.rotacao) for x in tortos))))

    bloco("2. motor de OCR")
    real = motor.tesseract_disponivel()
    escolhido = motor.escolher_motor()
    if real:
        linha("[OK] Tesseract encontrado nesta maquina: OCR real via pytesseract")
    else:
        linha("[WARN] Tesseract ausente nesta maquina — motor SIMULADO deterministico")
        linha("       injeta os erros classicos: 8/B, 0/O, 1/l, 5/S, 6/G, 2/Z e ilegivel '?'")
    linha("[OK] motor em uso: {} — a camada em volta do OCR e a mesma nos dois".format(
        escolhido.nome))

    bloco("3. extracao por ancora, validacao e correcao provada")
    processado = pipeline.processar_lote(documentos, escolhido, PASTA_RECORTES)
    resumo = processado.resumo()
    linha("[OK] {} campos extraidos de {} documentos por ancora textual".format(
        resumo["campos"], resumo["documentos"]))
    linha("[OK] {} campos ja vieram validos do OCR".format(resumo["ok"]))

    bloco("4. correcoes — cada uma com o antes, o depois e a prova")
    for campo in processado.correcoes[:6]:
        antes, depois = _realce(campo.lido, campo.valor)
        linha("[OK] {} {:<11} {} -> {}".format(
            campo.documento_id, campo.nome, antes, depois))
        linha("     {} ({} hipoteses testadas)".format(
            campo.resultado.motivo, campo.resultado.testadas))
    if len(processado.correcoes) > 6:
        linha("[OK] ... mais {} correcoes no log (nenhuma silenciosa)".format(
            len(processado.correcoes) - 6))

    bloco("5. ambiguidade nao se resolve no chute — vai para humano")
    for campo, recorte in processado.fila:
        if campo.status == correcao.STATUS_AMBIGUO:
            linha("[WARN] {} {}: {}".format(campo.documento_id, campo.nome, campo.lido))
            linha("       {}".format(campo.resultado.motivo))
            linha("       candidatas: {}".format(", ".join(
                h[-14:] for h in campo.resultado.hipoteses[:4])))
            linha("       recorte para o revisor: {}".format(recorte))

    bloco("6. campo sem prova estrutural nunca e corrigido")
    for campo, _ in processado.fila:
        if campo.status == correcao.STATUS_SEM_PROVA:
            linha("[WARN] {} {} '{}': sem prova estrutural — nao se corrige".format(
                campo.documento_id, campo.nome, campo.lido))
    linha("       valor nao tem DV: '3.S64,52' poderia ser 3.564,52 e ninguem prova")

    bloco("7. ancora x coordenada fixa, no mesmo documento torto")
    torto = max(documentos, key=lambda d: abs(d.rotacao))
    palavras = escolhido.ler(torto)
    nome_campo = "cnpj" if torto.tipo == "boleto" else "cpf"
    caixa_reta = _caixa_do_campo(torto, nome_campo)
    por_coordenada = ancora.extrair_por_coordenada(palavras, caixa_reta)
    por_ancora, _ = ancora.extrair(
        palavras, torto.campos[nome_campo]["ancora"], "direita",
        outras_ancoras=torto.ancoras)
    linha("[ERRO] recorte fixo (x,y de quando a folha estava reta) em {}: '{}'".format(
        torto.id, por_coordenada or "<vazio>"))
    linha("[OK] mesma pagina, extracao por ancora '{}': '{}'".format(
        torto.campos[nome_campo]["ancora"], por_ancora))
    deslocadas = [p.deslocada(37, 23) for p in palavras]
    deslocado, _ = ancora.extrair(
        deslocadas, torto.campos[nome_campo]["ancora"], "direita",
        outras_ancoras=torto.ancoras)
    linha("[OK] deslocando a pagina inteira em 37x23 px, a ancora le o mesmo: {}".format(
        deslocado == por_ancora))

    bloco("8. confianca por campo")
    linha("      documento  campo        confianca  status")
    for campo in processado.campos:
        if campo.status != correcao.STATUS_OK:
            linha("      {:<10} {:<12} {:>8.2f}   {}".format(
                campo.documento_id, campo.nome, campo.confianca, campo.status))

    bloco("resumo do lote")
    duracao = time.time() - inicio
    linha("documentos processados ......  {:>5}".format(resumo["documentos"]))
    linha("campos extraidos ............  {:>5}".format(resumo["campos"]))
    linha("validos direto do OCR .......  {:>5}".format(resumo["ok"]))
    linha("corrigidos com prova ........  {:>5}".format(resumo["corrigidos"]))
    linha("ambiguos (para humano) ......  {:>5}".format(resumo["ambiguos"]))
    linha("sem prova (para humano) .....  {:>5}".format(resumo["sem_prova"]))
    linha("fila de revisao humana ......  {:>5}".format(resumo["fila"]))
    linha("hipoteses testadas ..........  {:>5}".format(resumo["hipoteses"]))
    linha("linhas de log ...............  {:>5}".format(len(processado.log)))
    linha("tempo total .................  {:>5.2f}s".format(duracao))
    errados = [c for c in processado.campos if not c.correto and not c.precisa_humano]
    linha("[{}] {} de {} campos fecharam sozinhos e {} deles conferem com o original".format(
        "OK" if not errados else "ERRO", resumo["automaticos"], resumo["campos"],
        resumo["corretos"]))
    linha("[{}] correcoes silenciosas: {}".format(
        "OK" if not errados else "ERRO", len(errados)))
    return 0 if not errados else 1


def _realce(lido, final, janela=5):
    """Mostra so a vizinhanca do caractere trocado, quando o campo e longo."""
    if len(lido) <= 26:
        return lido, final
    diferentes = [i for i, (a, b) in enumerate(zip(lido, final)) if a != b]
    centro = diferentes[0] if diferentes else 0
    inicio = max(0, centro - janela)
    fim = min(len(lido), centro + janela + 1)
    molde = "..{}.." if inicio > 0 else "{}.."
    return molde.format(lido[inicio:fim]), molde.format(final[inicio:fim])


def _caixa_do_campo(documento, nome):
    """Retangulo onde o campo aparece num documento reto (coordenada absoluta)."""
    indices = documento.campos[nome]["palavras"]
    caixas = [documento.palavras_base[i] for i in indices]
    x0 = min(p.x for p in caixas) - 8
    y0 = min(p.y for p in caixas) - 8
    x1 = max(p.x + p.largura for p in caixas) + 8
    y1 = max(p.y + p.altura for p in caixas) + 8
    return (x0, y0, x1, y1)


if __name__ == "__main__":
    sys.exit(main())
