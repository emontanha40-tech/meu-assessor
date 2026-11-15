"""Testes puros: não importam aplicação, banco ou configuração real."""
import importlib.util
from pathlib import Path
import sys
import unittest

PATH = Path(__file__).resolve().parents[2] / "app/assessor/politica_operacional.py"
SPEC = importlib.util.spec_from_file_location("politica_lightsail_test", PATH)
POL = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = POL
SPEC.loader.exec_module(POL)


class PoliticaTest(unittest.TestCase):
    def test_padrao_recusa_todos_os_efeitos(self):
        for efeito in POL.Efeito:
            with self.subTest(efeito=efeito):
                with self.assertRaises(POL.OperacaoNaoAutorizada):
                    POL.PoliticaOperacional().exigir(efeito)

    def test_producao_sem_permissao_continua_fechada(self):
        for efeito in POL.Efeito:
            with self.assertRaises(POL.OperacaoNaoAutorizada):
                POL.PoliticaOperacional("producao").exigir(efeito)

    def test_permissao_individual_nao_libera_outros_efeitos(self):
        p = POL.PoliticaOperacional("producao", frozenset({POL.Efeito.OAUTH}))
        p.exigir(POL.Efeito.OAUTH)
        with self.assertRaises(POL.OperacaoNaoAutorizada):
            p.exigir(POL.Efeito.WHATSAPP)

    def test_homologacao_contraditoria_recusada(self):
        with self.assertRaises(ValueError):
            POL.PoliticaOperacional("homologacao", frozenset({POL.Efeito.IA}))

    def test_modo_e_permissoes_invalidos(self):
        for modo, permissoes in [("", frozenset()), ("teste", frozenset()),
                                 ("producao", {POL.Efeito.IA}),
                                 ("producao", frozenset({"ia"}))]:
            with self.assertRaises(ValueError):
                POL.PoliticaOperacional(modo, permissoes)

    def test_entrada_desconhecida_recusada_sem_copiar_conteudo(self):
        with self.assertRaises(POL.OperacaoNaoAutorizada) as erro:
            POL.PoliticaOperacional().exigir("SEGREDO-FICTICIO")
        self.assertNotIn("SEGREDO-FICTICIO", str(erro.exception))
