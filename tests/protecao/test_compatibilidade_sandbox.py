"""Investigação simulada: documenta limites atuais, sem aplicar a proposta de correção."""
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from protecao import compose_lightsail as cl


class CompatibilidadeSandboxTest(unittest.TestCase):
    def test_classificacao_atual_agrega_causas_distintas(self):
        mensagens = (
            b"sandbox-exec: sandbox_init: Operation not permitted FICTICIO",
            b"sandbox-exec: error reading profile FICTICIO",
            b"sandbox-exec: failed to execute FICTICIO",
        )
        # Evidência da limitação, não prova da causa da execução real anterior.
        self.assertEqual([cl._classificar_recusa(m) for m in mensagens], ["E05_INICIALIZACAO", "E05_PERFIL", "E06_FILHO"])

    def test_palavra_error_em_outra_linha_pode_produzir_falso_positivo(self):
        mensagem = b"sandbox-exec: informacao neutra\noutro componente: error FICTICIO"
        self.assertEqual(cl._classificar_recusa(mensagem), "E06_INDETERMINADO")

    def test_permissao_sem_identificacao_do_componente_permanece_indeterminada(self):
        self.assertEqual(cl._classificar_recusa(b"Operation not permitted FICTICIO"), "E06_INDETERMINADO")

    def test_relatorio_nunca_repete_texto_ficticio(self):
        for mensagem in (b"sandbox-exec: sandbox_init: Operation not permitted FICTICIO-PRIVADO",
                         b"sandbox-exec: error reading profile /FICTICIO-PRIVADO",
                         b"erro de origem desconhecida FICTICIO-PRIVADO"):
            erro = cl.ValidacaoBloqueada(cl._classificar_recusa(mensagem))
            self.assertNotIn("FICTICIO-PRIVADO", json.dumps(erro.relatorio()))
            self.assertEqual(erro.relatorio()["status"], "bloqueado")

    def test_perfil_simulado_mantem_restricoes(self):
        perfil = cl._perfil(Path("/private/tmp/fixture-somente-simulada"), Path("/usr/bin/false"))
        self.assertIn("(deny default)", perfil)
        self.assertIn("(deny network*)", perfil)
        self.assertNotIn("(allow network", perfil)
        self.assertNotIn(".ssh", perfil)
        self.assertNotIn("/var/run/docker.sock", perfil)
        self.assertNotIn("(allow default)", perfil)

    def test_ambiente_simulado_nao_herda_contextos(self):
        with patch.dict(os.environ, {"SSH_AUTH_SOCK": "FICTICIO-PRIVADO", "DOCKER_CONTEXT": "FICTICIO-PRIVADO",
                                     "AWS_ACCESS_KEY_ID": "FICTICIO-PRIVADO"}):
            env = cl._ambiente(Path("/private/tmp/fixture-somente-simulada"), Path("/private/tmp/passfile-ficticio"))
        self.assertNotIn("FICTICIO-PRIVADO", json.dumps(env))
        self.assertEqual(env["COMPOSE_DISABLE_ENV_FILE"], "1")
        self.assertTrue(env["DOCKER_HOST"].endswith("daemon-inexistente.sock"))
