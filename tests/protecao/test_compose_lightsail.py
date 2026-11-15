"""Somente mocks: NÃO executa Docker, Compose, sandbox real ou containers."""
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import ma
from protecao import compose_lightsail as cl


def modelo(projeto, segredo):
    services = {}
    for nome in cl.SERVICOS:
        s = {"networks": {n: {} for n in cl.REDES[nome]}, "volumes": []}
        if nome in cl.PERFIS: s["profiles"] = cl.PERFIS[nome][:]
        for target, source in cl.MONTAGENS[nome].items():
            if source in ("init", "script"):
                path = projeto / "init" if source == "init" else projeto / "preparation/lightsail-24h/backup-postgres.sh"
                s["volumes"].append({"type": "bind", "source": str(path), "target": target, "read_only": True})
            else:
                s["volumes"].append({"type": "volume", "source": source, "target": target,
                                     "read_only": target == "/app/credenciais"})
        porta = {"app": 8000, "app_demo": 8001, "evolution": 8080, "n8n": 5678}.get(nome)
        if porta:
            s["ports"] = [{"host_ip": "127.0.0.1", "published": str(porta),
                           "target": 8000 if nome == "app_demo" else porta, "protocol": "tcp"}]
        deps = {"app": ["postgres"], "evolution": ["postgres", "redis"], "n8n": ["postgres"],
                "backup": ["postgres"], "app_demo": ["postgres_demo"]}.get(nome, [])
        s["depends_on"] = {d: {"condition": "service_started" if d == "redis" else "service_healthy"} for d in deps}
        if nome in ("app", "app_demo"):
            s["build"] = {"context": str(projeto / "app"), "dockerfile": "Dockerfile"}
        if nome == "app":
            s["environment"] = {"MODO_OPERACIONAL": "homologacao", **{f: "false" for f in cl.FLAGS}}
            s["command"] = ["uvicorn", "assessor.main:app", "--host", "0.0.0.0", "--port", "8000"]
        if nome == "app_demo":s["environment"] = {"MODO_DEMO": "true"}
        if nome == "backup":
            s["restart"] = "no";s["entrypoint"] = ["/bin/sh", "/scripts/backup-postgres.sh"]
        services[nome] = s
    return {"services": services, "networks": {n: {"internal": n != "saida"} for n in
        ("dados", "cache", "entrada", "dados_demo", "entrada_demo", "saida")},
        "volumes": {n: {} for n in cl.VOLUMES}, "secrets": {"backup_pgpass": {"file": str(segredo)}}}


class ComposeLightsailTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="ma-compose-fixture-", dir="/private/tmp")
        self.addCleanup(self.temp.cleanup)
        self.raiz = Path(self.temp.name).resolve()
        self.pasta = self.raiz / "preparation/lightsail-24h"
        self.pasta.mkdir(parents=True)
        (self.raiz / "app").mkdir();(self.raiz / "init").mkdir()
        (self.pasta / "backup-postgres.sh").write_text("# fixture\n")
        for nome in cl.ARQUIVOS:(self.pasta / nome).write_text("services: {}\n")
        (self.raiz / ".env").write_text("DADO-PRIVADO-FICTICIO")
        self.addCleanup(patch.stopall)
        patch.object(cl.sys, "platform", "darwin").start()
        # Mesmo se um mock faltasse, não há executável Docker nesta fixture.
        patch.object(cl, "SANDBOX", "/usr/bin/true").start()
        hashes = tuple(hashlib.sha256((self.pasta / n).read_bytes()).hexdigest() for n in cl.ARQUIVOS)
        patch.object(cl, "HASHES_APROVADOS", hashes).start()

    def executar(self, mutacao=None, codigo=0, stdout=None, stderr=b"DADO-PRIVADO-FICTICIO"):
        self.chamadas = []
        def falso(comando, **kw):
            workspace = Path(kw["cwd"])
            profile = Path(comando[2]).read_text()
            self.chamadas.append((comando, kw.copy(), profile))
            self.assertEqual(comando[3], "/usr/bin/false")
            self.assertFalse(kw["shell"])
            self.assertEqual(kw["stdin"], subprocess.DEVNULL)
            self.assertEqual(kw["timeout"], 30)
            self.assertIn("(deny default)", profile)
            self.assertIn("(deny network*)", profile)
            self.assertNotIn("(allow network", profile)
            self.assertNotIn(str(self.raiz), profile)
            self.assertNotIn(str(Path.home() / ".ssh"), profile)
            self.assertEqual(kw["env"]["COMPOSE_DISABLE_ENV_FILE"], "1")
            self.assertEqual(comando[comando.index("--env-file") + 1], "/dev/null")
            self.assertEqual(comando[-3:], ["config", "--format", "json"])
            for proibido in ("up", "run", "build", "pull", "exec", "create", "ps", "info", "version"):
                self.assertNotIn(proibido, comando)
            indices = [i for i, arg in enumerate(comando) if arg == "-f"]
            # Primeiro -f é do sandbox; os outros dois pertencem ao Compose.
            nomes = [Path(comando[i+1]).name for i in indices[1:]]
            self.assertEqual(nomes, list(cl.ARQUIVOS))
            self.assertEqual(kw["env"]["DOCKER_HOST"], "unix://" + str(workspace / "daemon-inexistente.sock"))
            self.assertFalse((workspace / "daemon-inexistente.sock").exists())
            self.assertTrue(Path(kw["env"]["DOCKER_CONFIG"]).is_relative_to(workspace))
            for nome in ("GIT_PAGER", "SSH_AUTH_SOCK", "AWS_ACCESS_KEY_ID", "DOCKER_CONTEXT"):
                self.assertNotIn(nome, kw["env"])
            m = modelo(workspace / "projeto", workspace / "backup-sintetico.pgpass")
            if mutacao:mutacao(m)
            return subprocess.CompletedProcess(comando, codigo,
                json.dumps(m).encode() if stdout is None else stdout, stderr)
        with patch.object(cl.subprocess, "run", side_effect=falso):
            return cl.validar_lightsail(self.raiz, "/usr/bin/false")

    def test_sucesso_argumentos_fixos_sem_daemon_e_sem_alterar_origem(self):
        antes = {str(p.relative_to(self.raiz)): p.read_bytes() for p in self.raiz.rglob("*") if p.is_file()}
        r = self.executar()
        self.assertEqual(r["status"], "aprovado")
        self.assertTrue(all(r["verificacoes"].values()))
        self.assertEqual(len(self.chamadas), 1)
        self.assertNotIn("DADO-PRIVADO", json.dumps(r))
        depois = {str(p.relative_to(self.raiz)): p.read_bytes() for p in self.raiz.rglob("*") if p.is_file()}
        self.assertEqual(antes, depois)
        self.assertFalse(Path(self.chamadas[0][1]["cwd"]).exists())

    def test_ambiente_herdado_nao_propagado(self):
        with patch.dict(os.environ, {"AWS_ACCESS_KEY_ID": "PRIVADO", "POSTGRES_PASSWORD": "PRIVADO",
                                     "COMPOSE_FILE": "/caminho/privado", "DOCKER_CONTEXT": "remoto"}):
            self.executar()
        self.assertNotIn("PRIVADO", json.dumps(self.chamadas[0][1]["env"]))

    def test_env_real_nao_aberto(self):
        leitura = Path.read_text
        def ler(p, *a, **kw):
            if p.name == ".env":raise AssertionError(".env real não pode ser lido")
            return leitura(p, *a, **kw)
        with patch.object(Path, "read_text", ler):self.executar()

    def test_env_files_include_extends_e_configs_recusados_antes_do_processo(self):
        for chave in ("env_file", "include", "extends", "configs", "credential_spec", "provider"):
            (self.pasta / cl.ARQUIVOS[0]).write_text(chave + ': /credencial-ficticia\n')
            with patch.object(cl.subprocess, "run") as run:
                with self.assertRaises(cl.ValidacaoBloqueada):cl.validar_lightsail(self.raiz, "/usr/bin/false")
                run.assert_not_called()

    def test_arquivo_alternativo_via_link_recusado(self):
        p = self.pasta / cl.ARQUIVOS[0];p.unlink();p.symlink_to(self.raiz / ".env")
        with patch.object(cl.subprocess, "run") as run:
            with self.assertRaises(cl.ValidacaoBloqueada):cl.validar_lightsail(self.raiz, "/usr/bin/false")
            run.assert_not_called()

    def test_conteudo_divergente_recusado_sem_docker(self):
        (self.pasta / cl.ARQUIVOS[0]).write_text("services: {app: {environment: {POSTGRES_PASSWORD: PRIVADO}}}\n")
        with patch.object(cl.subprocess, "run") as run:
            with self.assertRaises(cl.ValidacaoBloqueada) as erro:
                cl.validar_lightsail(self.raiz, "/usr/bin/false")
            run.assert_not_called()
        self.assertNotIn("PRIVADO", str(erro.exception))

    def test_sandbox_indisponivel_sem_fallback(self):
        with patch.object(cl, "SANDBOX", "/sandbox/inexistente"), patch.object(cl.subprocess, "run") as run:
            with self.assertRaises(cl.ValidacaoBloqueada):cl.validar_lightsail(self.raiz, "/usr/bin/false")
            run.assert_not_called()

    def test_erro_sanitizado_sem_reexecucao(self):
        with self.assertRaises(cl.ValidacaoBloqueada) as erro:self.executar(codigo=1)
        self.assertNotIn("DADO-PRIVADO", str(erro.exception))
        self.assertEqual(len(self.chamadas), 1)

    def test_json_invalido_e_timeout_sanitizados(self):
        with self.assertRaises(cl.ValidacaoBloqueada):self.executar(stdout=b"DADO-PRIVADO-FICTICIO")
        with patch.object(cl.subprocess, "run", side_effect=subprocess.TimeoutExpired("PRIVADO", 30)):
            with self.assertRaises(cl.ValidacaoBloqueada) as erro:cl.validar_lightsail(self.raiz, "/usr/bin/false")
        self.assertNotIn("PRIVADO", str(erro.exception))

    def test_porta_publica_reprovada(self):
        r = self.executar(lambda m: m["services"]["app"]["ports"][0].update(host_ip="0.0.0.0"))
        self.assertEqual(r["status"], "reprovado");self.assertFalse(r["verificacoes"]["portas"])

    def test_caminho_externo_e_env_file_normalizado_reprovados(self):
        def mutar(m):
            m["services"]["app"]["build"]["context"] = "/PRIVADO"
            m["services"]["app"]["env_file"] = [{"path": "/PRIVADO/.env"}]
        r=self.executar(mutar)
        self.assertEqual(r["status"], "reprovado")
        self.assertFalse(r["verificacoes"]["caminhos"])
        self.assertFalse(r["verificacoes"]["sem_fontes_externas"])
        self.assertNotIn("PRIVADO", json.dumps(r))

    def test_dependencia_e_perfil_incorretos_reprovados(self):
        def mutar(m):
            m["services"]["backup"]["profiles"] = []
            m["services"]["app"]["depends_on"] = {"app": {}}
        r=self.executar(mutar)
        self.assertFalse(r["verificacoes"]["dependencias"])
        self.assertFalse(r["verificacoes"]["perfis"])

    def test_volume_externo_e_driver_de_bind_recusados(self):
        def mutar(m):
            m["volumes"]["postgres_data"] = {"external": True, "driver_opts": {"device": "/PRIVADO"}}
        r = self.executar(mutar)
        self.assertFalse(r["verificacoes"]["montagens"])
        self.assertNotIn("PRIVADO", json.dumps(r))

    def test_resposta_malformada_bloqueia(self):
        for dados in (b"[]", b"null", b'{"services":null}', b'{"services":[],"networks":{},"volumes":{}}'):
            with self.assertRaises(cl.ValidacaoBloqueada):self.executar(stdout=dados)

    def test_cli_recusa_argumentos_sem_eco_e_sem_execucao(self):
        for extra in (["--env-file", "/PRIVADO/.env"], ["up"], ["--file", "outro.yml"], ["--help"]):
            with patch.object(cl.subprocess, "run") as run, contextlib.redirect_stderr(io.StringIO()) as err:
                self.assertEqual(ma.main(["--ambiente", "testes", "docker", "validar-lightsail", *extra]), 2)
                run.assert_not_called();self.assertNotIn("PRIVADO",err.getvalue())

    def test_cli_exige_contexto_e_hook_sem_libertar_acoes_antigas(self):
        cfg={"docker":"/usr/bin/false"}
        with patch.object(ma,"verificar",return_value=(cfg,"dev/python-3.14.10")), \
                patch.object(ma,"hook_ativo",return_value=False), patch.object(ma,"git",return_value="dev/python-3.14.10"), \
                patch.object(cl,"validar_lightsail") as validar, contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(ma.main(["--ambiente","testes","docker","validar-lightsail"]),2)
            validar.assert_not_called()
        with patch.object(ma,"verificar",side_effect=ma.Bloqueio("contexto recusado")), \
                patch.object(ma,"git",return_value="dev/python-3.14.10"), patch.object(cl,"validar_lightsail") as validar, \
                contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(ma.main(["--ambiente","testes","docker","validar-lightsail"]),2)
            validar.assert_not_called()

    def test_cli_nova_acao_sucesso_e_reprovacao_sem_docker_real(self):
        cfg={"docker":"/usr/bin/false"}
        with patch.object(ma,"verificar",return_value=(cfg,"dev/python-3.14.10")), \
                patch.object(ma,"hook_ativo",return_value=True), patch.object(cl,"validar_lightsail") as validar:
            for status,codigo in (("aprovado",0),("reprovado",2)):
                validar.return_value={"acao":"validar-lightsail","status":status,"verificacoes":{"portas":status=="aprovado"}}
                with contextlib.redirect_stdout(io.StringIO()) as out:
                    self.assertEqual(ma.main(["--ambiente","testes","docker","validar-lightsail"]),codigo)
                self.assertEqual(json.loads(out.getvalue())["status"],status)

    def test_classificacao_fixa_sandbox_plugin_compose_e_indeterminado(self):
        casos = [
            (b"sandbox-exec: sandbox_init: Operation not permitted PRIVADO", "E05_INICIALIZACAO", 5),
            (b"docker: 'compose' is not a docker command PRIVADO", "E03_PLUGIN", 3),
            (b"docker: unknown command: docker compose PRIVADO", "E03_PLUGIN", 3),
            (b"yaml: line 4: erro PRIVADO", "E06_COMPOSE", 6),
            (b"dyld: PRIVADO; falha desconhecida", "E06_INDETERMINADO", 6),
            (b"Operation not permitted PRIVADO", "E06_INDETERMINADO", 6),
        ]
        for stderr, codigo, etapa in casos:
            with self.subTest(codigo=codigo, etapa=etapa):
                with self.assertRaises(cl.ValidacaoBloqueada) as erro:
                    self.executar(codigo=1, stderr=stderr)
                r = erro.exception.relatorio()
                self.assertEqual(r["erro"]["codigo"], codigo)
                self.assertEqual(r["erro"]["etapa"], etapa)
                self.assertEqual(r["etapas"]["limpeza"], "aprovado")
                self.assertNotIn("PRIVADO", json.dumps(r))
                self.assertEqual(len(self.chamadas), 1)
                self.assertFalse(Path(self.chamadas[0][1]["cwd"]).exists())

    def test_contexto_integridade_e_executavel_classificados(self):
        with patch.object(cl, "_originais", side_effect=cl.ValidacaoBloqueada("E01_FONTES")), \
                patch.object(cl.subprocess, "run") as run:
            with self.assertRaises(cl.ValidacaoBloqueada) as erro:
                cl.validar_lightsail(self.raiz, "/usr/bin/false")
            self.assertEqual(erro.exception.codigo, "E01_FONTES")
            run.assert_not_called()
        with patch.object(cl.subprocess, "run") as run:
            with self.assertRaises(cl.ValidacaoBloqueada) as erro:
                cl.validar_lightsail(self.raiz, "/executavel/inexistente/PRIVADO")
            self.assertEqual(erro.exception.codigo, "E02_EXECUTAVEL")
            self.assertNotIn("PRIVADO", json.dumps(erro.exception.relatorio()))
            run.assert_not_called()

    def test_preparacao_sintetica_e_perfil_classificados_com_limpeza(self):
        original = cl.tempfile.TemporaryDirectory
        temporarios = []
        def criar(*args, **kwargs):
            temp = original(*args, **kwargs)
            temporarios.append(Path(temp.name))
            return temp
        for funcao, codigo in (("_ambiente", "E04_AMBIENTE"), ("_perfil", "E05_PREPARACAO")):
            with patch.object(cl.tempfile, "TemporaryDirectory", side_effect=criar), \
                    patch.object(cl, funcao, side_effect=RuntimeError("PRIVADO")), \
                    patch.object(cl.subprocess, "run") as run:
                with self.assertRaises(cl.ValidacaoBloqueada) as erro:
                    cl.validar_lightsail(self.raiz, "/usr/bin/false")
                self.assertEqual(erro.exception.codigo, codigo)
                self.assertNotIn("PRIVADO", json.dumps(erro.exception.relatorio()))
                run.assert_not_called()
            self.assertTrue(all(not p.exists() for p in temporarios))

    def test_sandbox_ausente_e_inicio_recusado_classificados(self):
        with patch.object(cl, "SANDBOX", "/indisponivel"), patch.object(cl.subprocess, "run") as run:
            with self.assertRaises(cl.ValidacaoBloqueada) as erro:
                cl.validar_lightsail(self.raiz, "/usr/bin/false")
            self.assertEqual(erro.exception.codigo, "E05_INDISPONIVEL")
            run.assert_not_called()
        with patch.object(cl.subprocess, "run", side_effect=PermissionError("PRIVADO")) as run:
            with self.assertRaises(cl.ValidacaoBloqueada) as erro:
                cl.validar_lightsail(self.raiz, "/usr/bin/false")
            self.assertEqual(erro.exception.codigo, "E05_INICIO")
            self.assertNotIn("PRIVADO", json.dumps(erro.exception.relatorio()))
            self.assertEqual(run.call_count, 1)

    def test_timeout_e_erro_inesperado_fechados(self):
        for exc, codigo in ((subprocess.TimeoutExpired("PRIVADO", 30), "E06_TIMEOUT"),
                            (RuntimeError("PRIVADO"), "E06_INESPERADO")):
            with patch.object(cl.subprocess, "run", side_effect=exc) as run:
                with self.assertRaises(cl.ValidacaoBloqueada) as erro:
                    cl.validar_lightsail(self.raiz, "/usr/bin/false")
                self.assertEqual(erro.exception.codigo, codigo)
                self.assertNotIn("PRIVADO", json.dumps(erro.exception.relatorio()))
                self.assertEqual(run.call_count, 1)
                self.assertFalse(Path(run.call_args.kwargs["cwd"]).exists())

    def test_analise_invalida_limite_e_reprovacao_estruturados(self):
        for resposta, codigo in ((b"PRIVADO", "E07_PROTOCOLO"), (b"x" * 2097153, "E07_LIMITE")):
            with self.assertRaises(cl.ValidacaoBloqueada) as erro:
                self.executar(stdout=resposta)
            self.assertEqual(erro.exception.codigo, codigo)
            self.assertNotIn("PRIVADO", json.dumps(erro.exception.relatorio()))
            self.assertFalse(Path(self.chamadas[0][1]["cwd"]).exists())
        r = self.executar(lambda m: m["services"]["backup"]["profiles"].clear())
        self.assertEqual(r["erro"]["codigo"], "E07_CONFIGURACAO")
        self.assertEqual(r["etapas"]["analise_configuracao"], "reprovado")
        self.assertEqual(r["etapas"]["limpeza"], "aprovado")

    def test_falha_limpeza_nao_retorna_sucesso_e_preserva_codigo_anterior(self):
        original = cl.tempfile.TemporaryDirectory
        def criar(*args, **kwargs):
            temp = original(*args, **kwargs)
            limpar = temp.cleanup
            def falhar():
                # O teste descarta seus fictícios, mas simula confirmação de limpeza falha.
                limpar()
                raise OSError("PRIVADO")
            temp.cleanup = falhar
            return temp
        with patch.object(cl.tempfile, "TemporaryDirectory", side_effect=criar):
            with self.assertRaises(cl.ValidacaoBloqueada) as erro:
                self.executar(codigo=1, stderr=b"sandbox-exec: sandbox_init: Operation not permitted")
        r = erro.exception.relatorio()
        self.assertEqual(r["erro"]["codigo"], "E08_LIMPEZA")
        self.assertEqual(r["erro"]["codigo_anterior"], "E05_INICIALIZACAO")
        self.assertEqual(r["etapas"]["limpeza"], "reprovado")
        self.assertNotIn("PRIVADO", json.dumps(r))

    def test_cli_retorna_erro_estruturado_sem_vazar(self):
        cfg = {"docker": "/usr/bin/false"}
        with patch.object(ma, "verificar", return_value=(cfg, "dev/python-3.14.10")), \
                patch.object(ma, "hook_ativo", return_value=True), \
                patch.object(cl, "validar_lightsail", side_effect=cl.ValidacaoBloqueada("E03_PLUGIN")), \
                contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(ma.main(["--ambiente", "testes", "docker", "validar-lightsail"]), 2)
        self.assertEqual(json.loads(out.getvalue())["erro"]["codigo"], "E03_PLUGIN")
        with patch.object(ma, "verificar", side_effect=ma.Bloqueio("PRIVADO")), \
                contextlib.redirect_stdout(io.StringIO()) as out, patch.object(cl, "validar_lightsail") as executar:
            self.assertEqual(ma.main(["--ambiente", "testes", "docker", "validar-lightsail"]), 2)
            executar.assert_not_called()
        self.assertEqual(json.loads(out.getvalue())["erro"]["codigo"], "E01_CONTEXTO")
        self.assertNotIn("PRIVADO", out.getvalue())
