# -*- coding: utf-8 -*-
"""Testes do lote inteiro, sempre com o motor simulado (sem Tesseract instalado)."""

import unittest

from ocrdoc import correcao, motor, pipeline, sintetico


class TesteLote(unittest.TestCase):
    """O lote de 12 documentos, processado sem gravar nada em disco."""

    @classmethod
    def setUpClass(cls):
        cls.documentos = sintetico.gerar_lote()
        cls.motor = motor.MotorSimulado()
        cls.processado = pipeline.processar_lote(cls.documentos, cls.motor)
        cls.resumo = cls.processado.resumo()

    def test_motor_simulado_nao_depende_do_tesseract(self):
        self.assertFalse(self.motor.real)
        self.assertIs(motor.escolher_motor(forcar_simulado=True).__class__,
                      motor.MotorSimulado)

    def test_motor_simulado_e_deterministico(self):
        primeira = [p.texto for p in motor.MotorSimulado().ler(self.documentos[6])]
        segunda = [p.texto for p in motor.MotorSimulado().ler(self.documentos[6])]
        self.assertEqual(primeira, segunda)

    def test_o_ocr_realmente_erra_alguma_coisa(self):
        self.assertGreater(self.resumo["corrigidos"], 0)
        self.assertGreater(self.resumo["fila"], 0)

    def test_nenhuma_correcao_silenciosa(self):
        for campo in self.processado.correcoes:
            self.assertNotEqual(campo.lido, campo.valor)
            self.assertTrue(campo.resultado.motivo)
            registrado = any(
                campo.documento_id in mensagem and campo.lido in mensagem
                and campo.valor in mensagem
                for nivel, mensagem in self.processado.log if nivel == "OK"
            )
            self.assertTrue(registrado, "correcao sem linha de log: {}".format(campo.nome))

    def test_toda_correcao_bate_com_o_gabarito(self):
        for campo in self.processado.correcoes:
            self.assertEqual(campo.valor, campo.verdade)

    def test_nenhum_campo_aceito_automaticamente_esta_errado(self):
        errados = [c for c in self.processado.campos if not c.correto and not c.precisa_humano]
        self.assertEqual(errados, [])

    def test_campo_ambiguo_ou_sem_prova_entra_na_fila(self):
        duvidosos = [c for c in self.processado.campos
                     if c.status in (correcao.STATUS_AMBIGUO, correcao.STATUS_SEM_PROVA,
                                     correcao.STATUS_INVALIDO)]
        self.assertTrue(duvidosos)
        na_fila = {id(c) for c, _ in self.processado.fila}
        for campo in duvidosos:
            self.assertIn(id(campo), na_fila)

    def test_valor_nunca_e_corrigido_por_falta_de_prova(self):
        valores = [c for c in self.processado.campos if c.tipo == "valor"]
        self.assertTrue(valores)
        for campo in valores:
            self.assertEqual(campo.lido, campo.valor)

    def test_confianca_cai_no_campo_que_precisa_de_humano(self):
        for campo, _ in self.processado.fila:
            self.assertLessEqual(campo.confianca, pipeline.LIMIAR_CONFIANCA)

    def test_resumo_fecha_a_conta_dos_campos(self):
        soma = (self.resumo["ok"] + self.resumo["corrigidos"] + self.resumo["ambiguos"]
                + self.resumo["invalidos"] + self.resumo["sem_prova"])
        self.assertEqual(soma, self.resumo["campos"])
        self.assertEqual(self.resumo["documentos"], 12)


class TesteDocumentosSinteticos(unittest.TestCase):
    """Os documentos gerados sao ficticios, validos e realmente sujos."""

    @classmethod
    def setUpClass(cls):
        cls.documentos = sintetico.gerar_lote()

    def test_lote_com_a_mesma_semente_e_identico(self):
        outro = sintetico.gerar_lote()
        self.assertEqual([d.id for d in self.documentos], [d.id for d in outro])
        def gabarito(lote):
            """Todos os campos-verdade do lote, em forma comparavel."""
            return [sorted((n, c["verdade"]) for n, c in d.campos.items()) for d in lote]

        self.assertEqual(gabarito(self.documentos), gabarito(outro))

    def test_gabarito_dos_campos_verificaveis_e_valido(self):
        from ocrdoc import validacao

        for documento in self.documentos:
            for nome, configuracao in documento.campos.items():
                if validacao.verificavel(configuracao["tipo"]):
                    self.assertTrue(
                        validacao.validar(configuracao["tipo"], configuracao["verdade"]),
                        "gabarito invalido em {} {}".format(documento.id, nome))

    def test_ha_vias_fotografadas_tortas(self):
        tortas = [d for d in self.documentos if abs(d.rotacao) >= 1.0]
        self.assertGreaterEqual(len(tortas), 3)

    def test_nao_gravar_pasta_significa_nao_tocar_no_disco(self):
        for documento in self.documentos:
            self.assertIsNone(documento.caminho_png)


if __name__ == "__main__":
    unittest.main()
