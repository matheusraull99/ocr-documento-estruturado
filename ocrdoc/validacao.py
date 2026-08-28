# -*- coding: utf-8 -*-
"""Validacao estrutural dos campos.

Aqui mora a ideia central do projeto: alguns campos carregam sua propria prova.
CPF e CNPJ tem digito verificador, o codigo de barras do boleto tem DV modulo 11,
data tem calendario e CEP tem forma fixa. Um campo que se prova sozinho permite
testar hipoteses de leitura; um campo que nao se prova (valor, nome) nunca pode
ser corrigido automaticamente.
"""

import datetime
import re

SO_DIGITOS = re.compile(r"\D")


def digitos(texto):
    """Remove tudo que nao for digito."""
    return SO_DIGITOS.sub("", texto or "")


def _dv_cpf(base):
    """Calcula os dois digitos verificadores de um CPF a partir dos 9 primeiros."""
    resultado = base
    for tamanho in (10, 11):
        soma = sum(int(d) * (tamanho - i) for i, d in enumerate(resultado))
        resto = (soma * 10) % 11
        resultado += "0" if resto == 10 else str(resto)
    return resultado[9:]


def cpf_valido(texto):
    """CPF valido: 11 digitos, nao repetidos, com os dois DV fechando."""
    numero = digitos(texto)
    if len(numero) != 11 or numero == numero[0] * 11:
        return False
    return _dv_cpf(numero[:9]) == numero[9:]


def _dv_cnpj(base):
    """Calcula os dois digitos verificadores de um CNPJ a partir dos 12 primeiros."""
    resultado = base
    for pesos in ([5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2], [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]):
        soma = sum(int(d) * p for d, p in zip(resultado, pesos))
        resto = soma % 11
        resultado += "0" if resto < 2 else str(11 - resto)
    return resultado[12:]


def cnpj_valido(texto):
    """CNPJ valido: 14 digitos, nao repetidos, com os dois DV fechando."""
    numero = digitos(texto)
    if len(numero) != 14 or numero == numero[0] * 14:
        return False
    return _dv_cnpj(numero[:12]) == numero[12:]


def dv_boleto(sem_dv):
    """DV modulo 11 do codigo de barras (43 digitos sem o DV, pesos 2..9)."""
    peso = 2
    soma = 0
    for caractere in reversed(sem_dv):
        soma += int(caractere) * peso
        peso = 2 if peso == 9 else peso + 1
    resto = soma % 11
    dv = 11 - resto
    return "1" if dv in (0, 10, 11) else str(dv)


def boleto_valido(texto):
    """Codigo de barras de 44 digitos com o DV na 5a posicao fechando."""
    numero = digitos(texto)
    if len(numero) != 44 or not numero.isdigit():
        return False
    sem_dv = numero[:4] + numero[5:]
    return dv_boleto(sem_dv) == numero[4]


def monta_boleto(banco, moeda, fator, valor_centavos, campo_livre):
    """Monta um codigo de barras de 44 digitos ja com o DV correto."""
    corpo = "{}{}{:04d}{:010d}{}".format(banco, moeda, fator, valor_centavos, campo_livre)
    if len(corpo) != 43:
        raise ValueError("corpo do codigo de barras deve ter 43 digitos")
    return corpo[:4] + dv_boleto(corpo) + corpo[4:]


def data_valida(texto, minimo=datetime.date(2020, 1, 1), maximo=datetime.date(2035, 12, 31)):
    """Data dd/mm/aaaa que existe no calendario e cai numa faixa plausivel."""
    if not re.fullmatch(r"\d{2}/\d{2}/\d{4}", texto or ""):
        return False
    try:
        valor = datetime.datetime.strptime(texto, "%d/%m/%Y").date()
    except ValueError:
        return False
    return minimo <= valor <= maximo


def cep_valido(texto):
    """CEP no formato 00000-000 (forma fixa, sem DV)."""
    return bool(re.fullmatch(r"\d{5}-\d{3}", texto or ""))


def valor_valido(texto):
    """Valor monetario brasileiro: 1.234,56 (forma fixa, sem prova estrutural)."""
    return bool(re.fullmatch(r"\d{1,3}(\.\d{3})*,\d{2}", texto or ""))


#: Cada tipo diz se e verificavel (tem prova propria) e como se valida.
TIPOS = {
    "cpf": {"valida": cpf_valido, "verificavel": True, "prova": "DV do CPF"},
    "cnpj": {"valida": cnpj_valido, "verificavel": True, "prova": "DV do CNPJ"},
    "boleto": {"valida": boleto_valido, "verificavel": True, "prova": "DV modulo 11 do codigo de barras"},
    "data": {"valida": data_valida, "verificavel": True, "prova": "calendario"},
    "cep": {"valida": cep_valido, "verificavel": True, "prova": "forma 00000-000"},
    "valor": {"valida": valor_valido, "verificavel": False, "prova": "nenhuma"},
    "texto": {"valida": lambda t: bool((t or "").strip()), "verificavel": False, "prova": "nenhuma"},
}


def validar(tipo, texto):
    """Aplica a validacao do tipo; tipo desconhecido cai em 'texto'."""
    return TIPOS.get(tipo, TIPOS["texto"])["valida"](texto)


def verificavel(tipo):
    """Informa se o tipo tem prova estrutural (e, portanto, permite correcao)."""
    return TIPOS.get(tipo, TIPOS["texto"])["verificavel"]


def prova_de(tipo):
    """Nome legivel da prova estrutural do tipo, para o log."""
    return TIPOS.get(tipo, TIPOS["texto"])["prova"]
