# -*- coding: utf-8 -*-
"""Testes das provas estruturais (DV de CPF/CNPJ/boleto, data, CEP, valor)."""

import unittest

from ocrdoc import validacao


class TesteDocumentos(unittest.TestCase):
    """CPF e CNPJ so passam com os dois digitos verificadores fechando."""

    def test_cpf_com_dv_correto_passa(self):
        self.assertTrue(validacao.cpf_valido("529.982.247-25"))

    def test_cpf_com_um_digito_trocado_reprova(self):
        self.assertFalse(validacao.cpf_valido("529.982.247-24"))

    def test_cpf_de_digitos_repetidos_reprova(self):
        self.assertFalse(validacao.cpf_valido("111.111.111-11"))

    def test_cnpj_com_dv_correto_passa(self):
        self.assertTrue(validacao.cnpj_valido("11.222.333/0001-81"))

    def test_cnpj_com_digito_trocado_reprova(self):
        self.assertFalse(validacao.cnpj_valido("11.222.333/0001-82"))


class TesteBoleto(unittest.TestCase):
    """Codigo de barras: 44 digitos com DV modulo 11 na quinta posicao."""

    def setUp(self):
        self.codigo = validacao.monta_boleto("341", "9", 9123, 152340, "1" * 25)

    def test_codigo_montado_tem_44_digitos_e_e_valido(self):
        self.assertEqual(len(self.codigo), 44)
        self.assertTrue(validacao.boleto_valido(self.codigo))

    def test_qualquer_digito_trocado_derruba_o_dv(self):
        quebrados = 0
        for posicao in range(44):
            if posicao == 4:
                continue
            atual = self.codigo[posicao]
            trocado = "0" if atual != "0" else "1"
            candidato = self.codigo[:posicao] + trocado + self.codigo[posicao + 1:]
            if not validacao.boleto_valido(candidato):
                quebrados += 1
        self.assertEqual(quebrados, 43)

    def test_tamanho_errado_reprova(self):
        self.assertFalse(validacao.boleto_valido(self.codigo[:-1]))


class TesteFormatos(unittest.TestCase):
    """Data, CEP e valor: as provas mais simples do conjunto."""

    def test_data_existente_passa(self):
        self.assertTrue(validacao.data_valida("29/02/2024"))

    def test_data_inexistente_reprova(self):
        self.assertFalse(validacao.data_valida("31/11/2026"))
        self.assertFalse(validacao.data_valida("29/02/2026"))

    def test_data_fora_da_faixa_reprova(self):
        self.assertFalse(validacao.data_valida("01/01/1999"))

    def test_cep_e_valor_seguem_a_forma(self):
        self.assertTrue(validacao.cep_valido("86320-100"))
        self.assertFalse(validacao.cep_valido("8632O-100"))
        self.assertTrue(validacao.valor_valido("1.234,56"))
        self.assertFalse(validacao.valor_valido("1.2S4,56"))

    def test_valor_nao_e_verificavel_e_cpf_e(self):
        self.assertFalse(validacao.verificavel("valor"))
        self.assertTrue(validacao.verificavel("cpf"))


if __name__ == "__main__":
    unittest.main()
