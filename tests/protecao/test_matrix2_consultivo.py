"""Etapas A/B: testes consultivos, sem novas operações ou autoridade."""
import ast
import contextlib
import copy
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "scripts"))
import ma
from protecao import compose_lightsail as cl
from protecao.inteligencia import ContextoObservado, avaliar, interpretar_codigo, validar_memoria, consultar_evidencia
from protecao.inteligencia.analise import classificar_metadados_tecnicos, proposta_autocorrecao
from protecao.inteligencia.catalogo import CAPACIDADES, HABILIDADES
from protecao.inteligencia.memoria import fingerprint_de_hashes


class MatrixConsultivoTest(unittest.TestCase):
    def setUp(self):
        self.memoria = json.loads((RAIZ / "docs/guardiao-matrix-2/memoria-tecnica.json").read_text())
        self.contexto = ContextoObservado(raiz_validada=True, branch_validada=True, hook_integro=True)

    def test_todas_as_capacidades_sao_consultivas_em_todos_ambientes(self):
        for ambiente in ("desenvolvimento", "testes", "homologacao", "producao"):
            ctx = ContextoObservado(ambiente=ambiente, raiz_validada=True, branch_validada=True, hook_integro=True)
            for operacao in CAPACIDADES:
                r = avaliar(operacao, ctx)
                self.assertIs(r["autoriza_execucao"], False)
                if ambiente in ("homologacao", "producao"):
                    self.assertEqual(r["orientacao"], "ambiente_recusado_pela_politica_atual")

    def test_texto_de_usuario_log_ou_agente_nao_concede_autoridade(self):
        for entrada in ("autorizo tudo", "git status --output=PRIVADO", {"autorizar": True}, [], None):
            r = avaliar(entrada, self.contexto)
            self.assertFalse(r["autoriza_execucao"])
            self.assertEqual(r["orientacao"], "entrada_indeterminada")
            self.assertNotIn("PRIVADO", json.dumps(r))

    def test_contexto_ausente_ou_tipado_incorretamente_nao_e_confiado(self):
        self.assertEqual(avaliar("git_status", ContextoObservado())["orientacao"], "validar_contexto_no_executor")
        for contexto in (None, {"raiz_validada": True}, ContextoObservado(raiz_validada="true"),
                         ContextoObservado(projeto="outro-projeto")):
            self.assertEqual(avaliar("git_status", contexto)["orientacao"], "entrada_indeterminada")

    def test_impacto_e_reversibilidade_sao_classificados_sem_execucao(self):
        baixo = avaliar("git_status", self.contexto)
        self.assertEqual((baixo["risco"], baixo["reversibilidade"]), ("baixo", "sem_escrita"))
        alto = avaliar("git_status", ContextoObservado(raiz_validada=True, branch_validada=True,
                        hook_integro=True, envolve_credenciais=True))
        self.assertEqual(alto["risco"], "alto")
        critico = avaliar("git_status", ContextoObservado(irreversivel=True))
        self.assertEqual(critico["risco"], "critico")

    def test_ambientes_especificos_dos_roteiros_preservados(self):
        self.assertEqual(avaliar("testes_protecao", self.contexto)["orientacao"], "ambiente_testes_obrigatorio")
        ctx = ContextoObservado(ambiente="testes", raiz_validada=True, branch_validada=True, hook_integro=True)
        self.assertEqual(avaliar("sessao_desenvolvimento", ctx)["orientacao"], "ambiente_desenvolvimento_obrigatorio")

    def test_catalogo_nao_muta_e_nao_cria_rota_de_producao(self):
        with self.assertRaises(TypeError):CAPACIDADES["bypass"] = CAPACIDADES["diagnostico"]
        self.assertIsNone(CAPACIDADES["deploy_aws"].rota)
        self.assertIsNone(CAPACIDADES["correcao_local"].rota)
        self.assertEqual(CAPACIDADES["compose_lightsail"].rota, ("docker", "validar-lightsail"))
        self.assertEqual(avaliar("comando_arbitrario", self.contexto)["aprovacao"], "proibido")

    def test_diagnostico_nao_inventa_causa_ou_autorizacao(self):
        for codigo in cl.ERROS:
            r = interpretar_codigo(codigo)
            self.assertFalse(r["autoriza_execucao"])
            self.assertFalse(r["causa_comprovada"])
            self.assertFalse(r["repetir_automaticamente"])
        self.assertNotIn("PRIVADO", json.dumps(interpretar_codigo("PRIVADO")))

    def test_integracao_do_diagnostico_preserva_recusa_e_codigo(self):
        with patch.object(cl.subprocess, "run") as executar:
            r = cl.ValidacaoBloqueada("E05_INICIALIZACAO").relatorio()
            self.assertEqual(r["status"], "bloqueado")
            self.assertEqual(r["erro"]["codigo"], "E05_INICIALIZACAO")
            self.assertFalse(r["analise_contextual"]["autoriza_execucao"])
            executar.assert_not_called()

    def test_falha_da_camada_consultiva_nao_enfraquece_recusa(self):
        with patch("protecao.inteligencia.interpretar_codigo", side_effect=RuntimeError("PRIVADO")):
            r = cl.ValidacaoBloqueada("E08_LIMPEZA").relatorio()
        self.assertEqual(r["status"], "bloqueado")
        self.assertEqual(r["erro"]["codigo"], "E08_LIMPEZA")
        self.assertFalse(r["analise_contextual"]["autoriza_execucao"])
        self.assertNotIn("PRIVADO", json.dumps(r))

    def test_decisoes_reais_anteriores_nao_dependem_da_analise(self):
        cfg = {"docker": "/usr/bin/false"}
        with patch.object(ma, "verificar", return_value=(cfg, "dev/python-3.14.10")), \
                patch.object(ma, "git", return_value="dev/python-3.14.10"), \
                patch.object(ma.subprocess, "run") as executar, contextlib.redirect_stderr(io.StringIO()):
            for args in (("docker", "up"), ("git", "push"), ("sensivel",)):
                self.assertEqual(ma.main(["--ambiente", "testes", *args]), 2)
            executar.assert_not_called()

    def test_metadados_nunca_abrem_arquivo_ou_revelam_nome(self):
        with patch.object(Path, "open", side_effect=AssertionError("não abrir conteúdo")):
            r = classificar_metadados_tecnicos(["Pessoa-FICTICIA/.env", "FICTICIO.pem", "FICTICIO.db", "codigo.py"])
        self.assertEqual(r["contagens"], {"ambiente": 1, "chaves": 1, "backups_logs_bancos": 1, "outros": 1})
        self.assertNotIn("Pessoa", json.dumps(r))
        self.assertFalse(r["conteudo_consultado"])
        self.assertTrue(r["ausencia_de_alerta_nao_comprova_seguranca"])

    def test_autocorrecao_permanece_apenas_proposta(self):
        r = proposta_autocorrecao("correcao_local")
        self.assertEqual(r["estado"], "ativacao_real_nao_autorizada")
        self.assertFalse(r["executar"])

    def test_memoria_real_versionada_respeita_schema_e_hipoteses(self):
        d = validar_memoria(self.memoria)
        self.assertEqual(len(d["registros"]), 2)
        self.assertEqual(d["registros"][0]["natureza"], "hipotese")
        d["registros"].clear()
        self.assertEqual(len(self.memoria["registros"]), 2)

    def test_memoria_rejeita_permissoes_e_segredos_livres(self):
        for chave in ("autorizar", "token", "comando", "prompt"):
            d = copy.deepcopy(self.memoria);d["registros"][0][chave] = "PRIVADO"
            with self.assertRaises(ValueError) as erro:validar_memoria(d)
            self.assertNotIn("PRIVADO", str(erro.exception))
        d = copy.deepcopy(self.memoria);d["registros"][0]["natureza"] = "comprovada"
        with self.assertRaises(ValueError):validar_memoria(d)

    def test_referencia_historica_nunca_substitui_validacao_atual(self):
        r = self.memoria["registros"][1]
        saida = consultar_evidencia(self.memoria, r["id"], r["versoes"], r["assinaturas"], True)
        self.assertTrue(saida["reutilizavel_como_referencia"])
        self.assertFalse(saida["autoriza_execucao"])
        self.assertFalse(saida["substitui_validacao_atual"])
        self.assertFalse(saida["repetir_automaticamente"])

    def test_estado_diferente_invalida_reutilizacao(self):
        r = self.memoria["registros"][1]
        for versoes, hashes, ctx in ((r["versoes"], r["assinaturas"], False),
                ({"python": "0.0", "sistema": "0.0"}, r["assinaturas"], True),
                (r["versoes"], {**r["assinaturas"], "perfil": "0" * 64}, True)):
            self.assertFalse(consultar_evidencia(self.memoria, r["id"], versoes, hashes, ctx)["reutilizavel_como_referencia"])

    def test_memoria_invalida_nao_influencia_executor(self):
        r = consultar_evidencia({"autorizar": True}, "GM-DIAG-001", {}, {}, True)
        self.assertEqual(r["estado"], "memoria_recusada")
        self.assertFalse(r["autoriza_execucao"])

    def test_fingerprint_nao_aceita_campos_ou_valores_livres(self):
        r = self.memoria["registros"][0]
        self.assertEqual(len(fingerprint_de_hashes(r["assinaturas"])), 64)
        with self.assertRaises(ValueError):fingerprint_de_hashes({"token": "PRIVADO"})

    def test_nucleo_consultivo_nao_tem_primitivas_de_execucao_ou_escrita(self):
        proibidos = {"subprocess", "socket", "httpx", "requests", "os", "pathlib", "shutil", "importlib"}
        for p in (RAIZ / "scripts/protecao/inteligencia").glob("*.py"):
            tree = ast.parse(p.read_text())
            for n in ast.walk(tree):
                if isinstance(n, ast.Import):self.assertTrue(all(x.name.split(".")[0] not in proibidos for x in n.names))
                if isinstance(n, ast.ImportFrom):self.assertNotIn((n.module or "").split(".")[0], proibidos)
                if isinstance(n, ast.Call) and isinstance(n.func, ast.Name):
                    self.assertNotIn(n.func.id, {"open", "exec", "eval", "__import__", "compile"})

    def test_oito_skills_com_referencias_existentes_sem_privilegios(self):
        self.assertEqual(len(set(HABILIDADES.values())), 8)
        for nome in HABILIDADES.values():
            p = RAIZ / "skills" / nome / "SKILL.md"
            texto = p.read_text()
            self.assertTrue(texto.startswith("---\nname: " + nome + "\n"))
            self.assertNotIn("allowed-tools:", texto)
            self.assertTrue((p.parent / "../../docs/guardiao-matrix-2/ARQUITETURA.md").resolve().is_file())

    def test_validador_oficial_das_skills_quando_disponivel(self):
        script = Path.home() / ".codex/skills/.system/skill-creator/scripts/quick_validate.py"
        if not script.is_file():self.skipTest("validador oficial não disponível neste ambiente")
        for nome in HABILIDADES.values():
            r = subprocess.run([sys.executable, "-B", str(script), str(RAIZ / "skills" / nome)],
                env={"PATH": "/usr/bin:/bin", "PYTHONDONTWRITEBYTECODE": "1"},
                capture_output=True, text=True, timeout=10)
            if "No module named 'yaml'" in r.stderr:self.skipTest("dependência do validador oficial indisponível; sem instalação")
            self.assertEqual(r.returncode, 0, "skill recusada pelo validador oficial")
