# -*- coding: utf-8 -*-
"""Testes da regra central: so se corrige o que a prova estrutural autoriza."""

import unittest

from ocrdoc import correcao, validacao


class TesteHipoteseUnica(unittest.TestCase):
    """Uma hipotese que fecha o DV e prova suficiente para corrigir."""

    def test_cpf_com_letra_no_lugar_do_digito_e_corrigido(self):
        valido = "529.982.247-25"
        lido = valido.replace("5", "S", 1)
        resultado = correcao.analisar("cpf", lido)
        self.assertEqual(resultado.status, correcao.STATUS_CORRIGIDO)
        self.assertEqual(resultado.final, valido)
        self.assertTrue(validacao.cpf_valido(resultado.final))

    def test_cnpj_com_l_no_lugar_de_1_e_corrigido(self):
        valido = "11.222.333/0001-81"
        lido = "11.222.333/000l-81"
        resultado = correcao.analisar("cnpj", lido)
        self.assertEqual(resultado.status, correcao.STATUS_CORRIGIDO)
        self.assertEqual(resultado.final, valido)

    def test_boleto_com_O_no_lugar_de_zero_e_corrigido(self):
        valido = validacao.monta_boleto("341", "9", 9123, 152340, "1" * 25)
        posicao = valido.index("0")
        lido = valido[:posicao] + "O" + valido[posicao + 1:]
        resultado = correcao.analisar("boleto", lido)
        self.assertEqual(resultado.status, correcao.STATUS_CORRIGIDO)
        self.assertEqual(resultado.final, valido)

    def test_data_com_Z_no_lugar_de_2_e_corrigida(self):
        resultado = correcao.analisar("data", "25/11/Z026")
        self.assertEqual(resultado.status, correcao.STATUS_CORRIGIDO)
        self.assertEqual(resultado.final, "25/11/2026")

    def test_correcao_sempre_traz_o_antes_o_depois_e_o_motivo(self):
        resultado = correcao.analisar("cnpj", "11.222.333/000l-81")
        self.assertEqual(resultado.lido, "11.222.333/000l-81")
        self.assertNotEqual(resultado.lido, resultado.final)
        self.assertIn("DV do CNPJ", resultado.motivo)
        self.assertGreaterEqual(resultado.testadas, 1)

    def test_leitura_ja_valida_nao_vira_correcao(self):
        resultado = correcao.analisar("cpf", "529.982.247-25")
        self.assertEqual(resultado.status, correcao.STATUS_OK)
        self.assertFalse(resultado.corrigido)
        self.assertEqual(resultado.lido, resultado.final)


class TesteAmbiguidade(unittest.TestCase):
    """Mais de uma hipotese valida nao se resolve no chute."""

    def test_cpf_com_dois_ilegiveis_vira_ambiguidade(self):
        resultado = correcao.analisar("cpf", "49?.464.2?4-08")
        self.assertEqual(resultado.status, correcao.STATUS_AMBIGUO)
        self.assertGreater(len(resultado.hipoteses), 1)
        self.assertTrue(all(validacao.cpf_valido(h) for h in resultado.hipoteses))

    def test_campo_ambiguo_nao_muda_o_texto_e_vai_para_humano(self):
        resultado = correcao.analisar("cpf", "49?.464.2?4-08")
        self.assertEqual(resultado.final, resultado.lido)
        self.assertTrue(resultado.para_humano)
        self.assertFalse(resultado.corrigido)

    def test_leitura_degradada_demais_nao_explode_em_hipoteses(self):
        resultado = correcao.analisar("boleto", "?" * 44)
        self.assertEqual(resultado.status, correcao.STATUS_AMBIGUO)
        self.assertEqual(resultado.final, resultado.lido)
        self.assertIn("hipoteses", resultado.motivo)

    def test_nenhuma_hipotese_fecha_vira_invalido_e_nao_corrige(self):
        resultado = correcao.analisar("data", "99/99/2026")
        self.assertEqual(resultado.status, correcao.STATUS_INVALIDO)
        self.assertEqual(resultado.final, resultado.lido)
        self.assertTrue(resultado.para_humano)


class TesteSemProva(unittest.TestCase):
    """Campo sem prova estrutural nunca e corrigido automaticamente."""

    def test_valor_lido_errado_nao_e_corrigido(self):
        resultado = correcao.analisar("valor", "3.S64,52")
        self.assertEqual(resultado.status, correcao.STATUS_SEM_PROVA)
        self.assertEqual(resultado.final, "3.S64,52")
        self.assertTrue(resultado.para_humano)

    def test_texto_livre_passa_como_veio_e_nao_e_verificavel(self):
        resultado = correcao.analisar("texto", "RUA das FIores")
        self.assertEqual(resultado.final, "RUA das FIores")
        self.assertFalse(resultado.corrigido)
        self.assertFalse(validacao.verificavel("texto"))


class TesteGeracaoDeHipoteses(unittest.TestCase):
    """O gerador de hipoteses tem que ser contido e cobrir o digrafo rn/m."""

    def test_alfabeto_do_campo_segura_a_explosao_combinatoria(self):
        codigo = validacao.monta_boleto("341", "9", 9123, 152340, "1" * 25)
        lido = codigo.replace("0", "O", 1)
        self.assertEqual(correcao.contar_hipoteses(lido, correcao.ALFABETOS["boleto"]), 1)

    def test_ilegivel_abre_todos_os_digitos(self):
        self.assertEqual(correcao.contar_hipoteses("??", correcao.ALFABETOS["boleto"]), 100)

    def test_digrafo_rn_vira_m_e_vice_versa(self):
        hipoteses = correcao.gerar_hipoteses("rnar")
        self.assertIn("mar", hipoteses)
        self.assertIn("rnar", hipoteses)

    def test_primeira_hipotese_e_sempre_a_leitura_como_veio(self):
        self.assertEqual(correcao.gerar_hipoteses("B8")[0], "B8")


if __name__ == "__main__":
    unittest.main()
