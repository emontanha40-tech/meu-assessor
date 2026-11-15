"""Modelo normalizado SINTÉTICO. Não executa Compose nem certifica o YAML real."""
import copy
import importlib.util
from pathlib import Path
import unittest

PATH = Path(__file__).resolve().parents[2] / "preparation/lightsail-24h/validar-modelo-compose.py"
SPEC = importlib.util.spec_from_file_location("modelo_lightsail_test", PATH)
MOD = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MOD)


def modelo():
    return {"networks": {n: {"internal": True} for n in ("dados", "cache", "entrada")},
            "services": {"postgres": {}, "redis": {},
                "evolution": {"profiles": ["whatsapp"]}, "n8n": {"profiles": ["automacoes"]},
                "backup": {"profiles": ["backup"]}, "app": {
                    "environment": {"MODO_OPERACIONAL": "homologacao", **{n: "false" for n in (
                        "AGENDADOR_HABILITADO", "WHATSAPP_HABILITADO", "OAUTH_HABILITADO", "IA_HABILITADA", "INTEGRACOES_EXTERNAS_HABILITADAS",
                        "ROTINAS_AUTOMATICAS_HABILITADAS")}}, "networks": {"dados": {}, "entrada": {}},
                    "command": ["uvicorn", "assessor.main:app", "--host", "0.0.0.0", "--port", "8000"],
                    "ports": [{"host_ip": "127.0.0.1", "target": 8000, "published": "8000"}]}}}


class ModeloTest(unittest.TestCase):
    def test_modelo_sintetico_fechado(self):
        self.assertEqual(MOD.validar(modelo()), ())

    def test_portas_de_dados_recusadas(self):
        for nome in ("postgres", "redis"):
            m = modelo(); m["services"][nome]["ports"] = [{"published": "5432"}]
            self.assertIn("porta de dados publicada", MOD.validar(m))

    def test_redes_perfis_e_automacoes_recusados(self):
        m = modelo(); m["networks"]["dados"]["internal"] = False
        m["services"]["backup"]["profiles"] = []
        m["services"]["app"]["environment"]["AGENDADOR_HABILITADO"] = "true"
        self.assertEqual(set(MOD.validar(m)), {
            "rede interna obrigatória", "perfil operacional inválido",
            "efeito operacional não fechado", "homologação com rede de saída",
        })

    def test_saida_e_migracao_recusadas(self):
        m = modelo(); m["services"]["app"]["networks"]["saida"] = {}
        m["services"]["app"]["command"] = ["alembic", "upgrade", "head"]
        self.assertEqual(len(MOD.validar(m)), 2)

    def test_ingresso_publico_recusado(self):
        m = modelo(); m["services"]["app"]["ports"][0]["host_ip"] = "0.0.0.0"
        self.assertIn("ingresso não restrito", MOD.validar(m))

    def test_saida_nao_copia_segredos(self):
        m = modelo(); m["services"]["app"]["environment"]["MODO_OPERACIONAL"] = "DADO-FICTICIO"
        self.assertNotIn("DADO-FICTICIO", repr(MOD.validar(m)))

    def test_estruturas_malformadas_recusadas_sem_excecao_bruta(self):
        for m in (None, [], {"services": []}, {"services": {"app": None}, "networks": {}},
                  {"services": {"app": {"ports": "FICTICIO"}}, "networks": {}}):
            self.assertTrue(MOD.validar(m))

    def test_rede_externa_com_nome_alternativo_recusada(self):
        m = modelo(); m["networks"]["outra"] = {}
        m["services"]["app"]["networks"]["outra"] = {}
        self.assertIn("homologação com rede de saída", MOD.validar(m))

    def test_configuracao_fonte_preserva_contextos_e_backup(self):
        raiz = PATH.parents[2]
        base = PATH.parent / "compose.production.yml"
        texto = base.read_text()
        self.assertNotIn("build: ./app", texto)
        self.assertEqual(texto.count("build: ../../app"), 2)
        self.assertIn("../../init:/docker-entrypoint-initdb.d:ro", texto)
        self.assertIn('entrypoint: ["/bin/sh", "/scripts/backup-postgres.sh"]', texto)
        self.assertIn("assessor_backups:/app/dados/backups", texto)
        self.assertNotIn("ORIGEM_ACESSO_URL", texto)
        self.assertNotIn("./app:/app", texto)
        self.assertTrue((raiz / "app/Dockerfile").is_file())
