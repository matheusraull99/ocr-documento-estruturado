# -*- coding: utf-8 -*-
"""Testes da extracao por ancora textual — o que sobrevive a folha torta."""

import unittest

from ocrdoc import ancora, motor


def palavra(texto, x, y):
    """Atalho para montar uma palavra lida com caixa plausivel."""
    return motor.Palavra(texto, x, y, 12 * len(texto), 18, 0.95)


class TesteAncoraBasica(unittest.TestCase):
    """Achar o rotulo e ler o que vem em volta."""

    def setUp(self):
        self.palavras = [
            palavra("VALOR:", 100, 100), palavra("1.234,56", 220, 100),
            palavra("CPF:", 100, 140), palavra("529.982.247-25", 220, 140),
            palavra("VENCIMENTO:", 100, 180), palavra("25/11/2026", 320, 180),
        ]

    def test_le_o_que_vem_a_direita_do_rotulo(self):
        texto, _ = ancora.extrair(self.palavras, "VALOR:", "direita")
        self.assertEqual(texto, "1.234,56")

    def test_le_a_linha_de_baixo_quando_a_direcao_e_abaixo(self):
        texto, _ = ancora.extrair(self.palavras, "VALOR:", "abaixo")
        self.assertEqual(texto, "CPF: 529.982.247-25")

    def test_rotulo_inexistente_devolve_vazio_em_vez_de_chutar(self):
        texto, usadas = ancora.extrair(self.palavras, "SACADO:", "direita")
        self.assertEqual(texto, "")
        self.assertEqual(usadas, [])

    def test_leitura_para_ao_encontrar_outro_rotulo_conhecido(self):
        linha_cheia = [
            palavra("CPF:", 100, 100), palavra("529.982.247-25", 200, 100),
            palavra("VALOR:", 400, 100), palavra("1.234,56", 500, 100),
        ]
        texto, _ = ancora.extrair(linha_cheia, "CPF:", "direita",
                                  outras_ancoras=["VALOR:"])
        self.assertEqual(texto, "529.982.247-25")


class TesteAncoraSobreviveAoDeslocamento(unittest.TestCase):
    """Pagina deslocada quebra coordenada fixa, nao quebra ancora."""

    def setUp(self):
        self.palavras = [
            palavra("VALOR:", 100, 100), palavra("1.234,56", 220, 100),
            palavra("CPF:", 100, 140), palavra("529.982.247-25", 220, 140),
        ]
        self.caixa = (212, 92, 340, 122)

    def test_coordenada_fixa_funciona_na_pagina_reta(self):
        self.assertEqual(ancora.extrair_por_coordenada(self.palavras, self.caixa),
                         "1.234,56")

    def test_coordenada_fixa_perde_o_campo_quando_a_pagina_anda(self):
        deslocadas = [p.deslocada(37, 23) for p in self.palavras]
        self.assertNotEqual(ancora.extrair_por_coordenada(deslocadas, self.caixa),
                            "1.234,56")

    def test_ancora_le_o_mesmo_com_a_pagina_deslocada(self):
        deslocadas = [p.deslocada(37, 23) for p in self.palavras]
        original, _ = ancora.extrair(self.palavras, "VALOR:", "direita")
        movida, _ = ancora.extrair(deslocadas, "VALOR:", "direita")
        self.assertEqual(movida, original)

    def test_ancora_le_o_mesmo_com_a_pagina_inclinada(self):
        inclinadas = [p.deslocada(0, int(p.x * 0.03)) for p in self.palavras]
        texto, _ = ancora.extrair(inclinadas, "VALOR:", "direita")
        self.assertEqual(texto, "1.234,56")


class TesteAncoraMalLida(unittest.TestCase):
    """O proprio rotulo pode chegar torto do OCR."""

    def test_rotulo_com_confusao_classica_ainda_e_reconhecido(self):
        self.assertTrue(ancora.parece_ancora("VAL0R:", "VALOR:"))
        self.assertTrue(ancora.parece_ancora("CNPJ", "CNPJ:"))

    def test_rotulo_diferente_demais_nao_e_confundido(self):
        self.assertFalse(ancora.parece_ancora("SACADO:", "VALOR:"))

    def test_extrai_mesmo_com_o_rotulo_lido_errado(self):
        palavras = [palavra("VAL0R:", 100, 100), palavra("1.234,56", 220, 100)]
        texto, _ = ancora.extrair(palavras, "VALOR:", "direita")
        self.assertEqual(texto, "1.234,56")


if __name__ == "__main__":
    unittest.main()
