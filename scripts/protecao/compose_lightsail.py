"""Consulta fechada de Compose Lightsail. Nenhum comando de implantação.

A execução real exige autorização do proprietário. Testes substituem subprocess.run.
O sandbox macOS é obrigatório: não há fallback sem isolamento.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

SANDBOX = "/usr/bin/sandbox-exec"
ARQUIVOS = ("compose.production.yml", "compose.production.override.yml")
HASHES_APROVADOS = (
    "2fdc1a8b5c4520987f257542ae76e1b6fd7f9d882b7f746c1d55de5b827ce31c",
    "9c44b9a8293bf8c6532f55268253647473c20c22c081ec4562320bd6f13dc72d",
)
SERVICOS = frozenset(("postgres", "redis", "evolution", "n8n", "app", "app_demo", "backup", "postgres_demo"))
PERFIS = {"redis": ["whatsapp"], "evolution": ["whatsapp"], "n8n": ["automacoes"],
          "backup": ["backup"], "app_demo": ["demonstracao"], "postgres_demo": ["demonstracao"]}
REDES = {"postgres": {"dados"}, "redis": {"cache"}, "evolution": {"dados", "cache"},
         "n8n": {"dados"}, "app": {"dados", "entrada"}, "app_demo": {"dados_demo", "entrada_demo"},
         "backup": {"dados"}, "postgres_demo": {"dados_demo"}}
VOLUMES = frozenset(("postgres_data", "redis_data", "evolution_instances", "n8n_data",
                    "assessor_dados", "assessor_backups", "assessor_credenciais",
                    "postgres_demo_data", "assessor_demo_dados"))
MONTAGENS = {
    "postgres": {"/var/lib/postgresql/data": "postgres_data", "/docker-entrypoint-initdb.d": "init"},
    "redis": {"/data": "redis_data"}, "evolution": {"/evolution/instances": "evolution_instances"},
    "n8n": {"/home/node/.n8n": "n8n_data"},
    "app": {"/app/dados": "assessor_dados", "/app/dados/backups": "assessor_backups",
            "/app/credenciais": "assessor_credenciais"},
    "app_demo": {"/app/dados": "assessor_demo_dados"},
    "backup": {"/backups": "assessor_backups", "/scripts/backup-postgres.sh": "script"},
    "postgres_demo": {"/var/lib/postgresql/data": "postgres_demo_data"},
}
FLAGS = ("AGENDADOR_HABILITADO", "WHATSAPP_HABILITADO", "OAUTH_HABILITADO", "IA_HABILITADA",
         "INTEGRACOES_EXTERNAS_HABILITADAS", "ROTINAS_AUTOMATICAS_HABILITADAS")


ETAPAS = ("contexto_integridade", "executavel_docker", "plugin_compose", "ambiente_sintetico",
          "sandbox", "execucao_validacao", "analise_configuracao", "limpeza")
ERROS = {
    "E01_CONTEXTO": (1, "contexto ou integridade recusados"),
    "E01_HOOK": (1, "integridade do hook recusada"),
    "E01_ARGUMENTOS": (1, "argumentos não autorizados"),
    "E01_FONTES": (1, "fontes fixas inválidas ou divergentes"),
    "E02_EXECUTAVEL": (2, "executável cadastrado indisponível"),
    "E03_PLUGIN": (3, "plugin Compose indisponível segundo resposta do cliente"),
    "E04_AMBIENTE": (4, "preparação sintética não concluída"),
    "E05_INDISPONIVEL": (5, "sandbox obrigatório indisponível"),
    "E05_PREPARACAO": (5, "perfil de sandbox não preparado"),
    "E05_APLICACAO": (5, "resposta indica recusa na aplicação do sandbox"),
    "E05_INICIALIZACAO": (5, "resposta indica recusa na inicialização; causa específica não comprovada"),
    "E05_PERFIL": (5, "resposta indica falha de leitura ou compilação do perfil"),
    "E05_INDETERMINADO": (5, "resposta do mecanismo de sandbox sem causa determinada"),
    "E06_FILHO": (6, "resposta indica falha ao iniciar o executável filho"),
    "E05_INICIO": (5, "não foi possível iniciar a execução protegida"),
    "E06_COMPOSE": (6, "resposta indica rejeição da configuração pelo Compose"),
    "E06_TIMEOUT": (6, "execução protegida excedeu o tempo permitido"),
    "E06_INDETERMINADO": (6, "processo recusado; origem não determinada com segurança"),
    "E06_INESPERADO": (6, "erro inesperado na execução protegida"),
    "E07_PROTOCOLO": (7, "resposta de configuração inválida"),
    "E07_LIMITE": (7, "resposta excedeu o limite permitido"),
    "E07_CONFIGURACAO": (7, "configuração reprovada nas verificações locais"),
    "E08_LIMPEZA": (8, "limpeza dos temporários não confirmada"),
}


class ValidacaoBloqueada(RuntimeError):
    def __init__(self, codigo):
        # Nunca usar texto arbitrário como mensagem pública.
        self.codigo = codigo if codigo in ERROS else "E06_INESPERADO"
        self.etapa, self.mensagem = ERROS[self.codigo]
        self.estados = {n: "nao_executado" for n in ETAPAS}
        self.estados[ETAPAS[self.etapa - 1]] = "reprovado"
        self.anterior = None
        super().__init__(self.codigo + ": " + self.mensagem)

    def relatorio(self):
        erro = {"codigo": self.codigo, "etapa": self.etapa, "mensagem": self.mensagem}
        if self.anterior in ERROS:
            erro["codigo_anterior"] = self.anterior
        permitidos = {"nao_executado", "nao_verificado", "preparado", "aprovado", "reprovado"}
        estados = {n: self.estados[n] if self.estados.get(n) in permitidos else "nao_verificado" for n in ETAPAS}
        # Camada consultiva: nunca muda código, status, isolamento ou autorização.
        try:
            from protecao.inteligencia import interpretar_codigo
            analise = interpretar_codigo(self.codigo)
        except Exception:
            analise = {"tipo": "analise_indisponivel", "autoriza_execucao": False}
        return {"acao": "validar-lightsail", "status": "bloqueado", "erro": erro,
                "etapas": estados, "analise_contextual": analise}


def _classificar_recusa(stderr):
    # Somente indícios fixos por linha; não expor erro nem inferir sandbox aninhado.
    texto = stderr[:65536].lower() if isinstance(stderr, bytes) else b""
    for linha in texto.splitlines():
        linha = linha.strip()
        if not linha.startswith(b"sandbox-exec:"):
            continue
        if linha.startswith(b"sandbox-exec: sandbox_init:"):
            return "E05_INICIALIZACAO"
        if any(p in linha for p in (b"error reading profile", b"error loading profile",
                                    b"error compiling profile", b"syntax error")):
            return "E05_PERFIL"
        if b"execvp" in linha or b"failed to execute" in linha:
            return "E06_FILHO"
        if b"error" in linha or b"failed" in linha:
            return "E05_INDETERMINADO"
    if any(x in texto for x in (b"docker: 'compose' is not a docker command", b"docker: unknown command: docker compose",
                               b"compose is not a docker command", b"plugin compose is not valid")):
        return "E03_PLUGIN"
    if any(x in texto for x in (b"invalid compose project", b"yaml: line ", b"validating ")):
        return "E06_COMPOSE"
    return "E06_INDETERMINADO"



def _originais(raiz):
    raiz = Path(raiz).resolve()
    pasta = raiz / "preparation/lightsail-24h"
    # Nenhum caminho vem da linha de comando. Verificar antes de ler os dois YAML.
    for relativo in ("preparation", "preparation/lightsail-24h", "app", "init",
                     "preparation/lightsail-24h/backup-postgres.sh"):
        p = raiz / relativo
        if p.is_symlink() or not p.exists() or not p.resolve().is_relative_to(raiz):
            raise ValidacaoBloqueada("E01_FONTES")
    if not (raiz / "app").is_dir() or not (raiz / "init").is_dir():
        raise ValidacaoBloqueada("E01_FONTES")
    fontes = []
    for nome, esperado in zip(ARQUIVOS, HASHES_APROVADOS):
        p = pasta / nome
        if p.is_symlink() or not p.is_file() or p.stat().st_size > 262144:
            raise ValidacaoBloqueada("E01_FONTES")
        # O_NOFOLLOW evita troca do arquivo final por link entre stat e leitura.
        fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW)
        with os.fdopen(fd, "rb") as arquivo:
            dados = arquivo.read(262145)
        if len(dados) > 262144 or hashlib.sha256(dados).hexdigest() != esperado:
            raise ValidacaoBloqueada("E01_FONTES")
        conteudo = dados.decode("utf-8")
        # Recusa preventiva. A fronteira efetiva para leituras é o sandbox deny-default.
        if re.search(r"[\"']?\b(?:env_file|include|extends|configs|credential_spec|provider)[\"']?\s*:", conteudo):
            raise ValidacaoBloqueada("E01_FONTES")
        fontes.append(conteudo)
    return fontes


def _perfil(workspace, docker):
    # file-read-metadata não dá permissão para ler conteúdo de credenciais.
    leitura = [str(workspace), str(docker), "/usr/lib", "/System/Library", "/usr/share",
               "/Library/Apple/System/Library", "/System/Volumes/Preboot/Cryptexes/OS/usr/lib",
               "/Applications/Docker.app/Contents", "/usr/local/lib/docker/cli-plugins",
               "/usr/local/libexec/docker/cli-plugins", "/opt/homebrew/lib/docker/cli-plugins"]
    termos = " ".join("(subpath " + json.dumps(p) + ")" for p in leitura)
    execucao = " ".join("(subpath " + json.dumps(p) + ")" for p in leitura[6:])
    return "\n".join(("(version 1)", "(deny default)", "(deny network*)",
        "(allow file-read-metadata)", "(allow sysctl-read)", "(allow process-fork)",
        '(allow signal (target self))',
        '(allow file-read-data (literal "/dev/null") (literal "/dev/urandom") (literal "/dev/random"))',
        '(allow file-write-data (literal "/dev/null"))',
        "(allow file-read-data " + termos + ")",
        "(allow file-write* (subpath " + json.dumps(str(workspace)) + "))",
        "(allow process-exec (literal " + json.dumps(str(docker)) + ") " + execucao + ")"))


def _ambiente(workspace, segredo):
    # Todos os nomes/valores abaixo são de teste, nunca derivados do ambiente recebido.
    return {"PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "LANG": "C", "HOME": str(workspace / "home"),
        "TMPDIR": str(workspace / "tmp"), "DOCKER_CONFIG": str(workspace / "docker-config"),
        "DOCKER_HOST": "unix://" + str(workspace / "daemon-inexistente.sock"),
        "DOCKER_CLI_HINTS": "false", "COMPOSE_DISABLE_ENV_FILE": "1", "COMPOSE_ANSI": "never",
        "POSTGRES_PASSWORD": "SENHA-FICTICIA-NAO-OPERACIONAL", "DEMO_POSTGRES_PASSWORD": "DEMO-FICTICIO",
        "DEMO_SECRET_KEY": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
        "SECRET_KEY": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
        "EVOLUTION_API_KEY": "FICTICIO", "WEBHOOK_TOKEN": "FICTICIO", "N8N_ENCRYPTION_KEY": "FICTICIO",
        "GRUPO_ID": "GRUPO-FICTICIO", "OPENAI_API_KEY": "", "ANTHROPIC_API_KEY": "",
        "OPENAI_MODEL": "modelo-ficticio", "CLAUDE_MODELO": "modelo-ficticio",
        "TETO_IA_USD_MES": "0", "DOLAR_BRL": "0", "RESUMO_DIARIO_HORA": "06:30",
        "PASTOR_NOME": "EXEMPLO", "DISTRITO_NOME": "EXEMPLO", "ASSOCIACAO_NOME": "EXEMPLO",
        "ASSOCIACAO_SIGLA": "EX", "CIDADE": "EXEMPLO", "ESTADO": "EXEMPLO", "GOOGLE_PLANILHA_ID": "",
        "BACKUP_PGPASSFILE": str(segredo)}


def _modelo(modelo, projeto, segredo):
    # Nunca retornar strings, nomes livres ou valores recebidos do processo.
    aprovado = {n: True for n in ("servicos", "perfis", "redes", "portas", "montagens",
                                   "caminhos", "dependencias", "ambiente_fechado", "sem_fontes_externas")}
    if not isinstance(modelo, dict):
        raise ValidacaoBloqueada("E07_PROTOCOLO")
    services, networks, volumes = (modelo.get(n) for n in ("services", "networks", "volumes"))
    if not all(isinstance(x, dict) for x in (services, networks, volumes)):
        raise ValidacaoBloqueada("E07_PROTOCOLO")
    aprovado["servicos"] = set(services) == SERVICOS
    aprovado["redes"] = set(networks) == {"dados", "cache", "entrada", "dados_demo", "entrada_demo", "saida"}
    aprovado["montagens"] = set(volumes) == VOLUMES
    for nome, declaracao in volumes.items():
        aprovado["montagens"] &= (isinstance(declaracao, dict)
            and not declaracao.get("external") and not declaracao.get("driver_opts")
            and declaracao.get("driver", "local") == "local"
            and declaracao.get("name", "ma-lightsail-validacao_" + nome) == "ma-lightsail-validacao_" + nome)
    aprovado["sem_fontes_externas"] = not any(k in modelo for k in ("include", "configs", "extends"))
    secrets = modelo.get("secrets", {})
    if not isinstance(secrets, dict) or set(secrets) != {"backup_pgpass"}:
        aprovado["sem_fontes_externas"] = False
    else:
        d = secrets["backup_pgpass"]
        aprovado["sem_fontes_externas"] &= (isinstance(d, dict) and d.get("file") == str(segredo)
            and not any(k in d for k in ("external", "environment")))
    grafo = {}
    for nome, servico in services.items():
        if nome not in SERVICOS or not isinstance(servico, dict):
            raise ValidacaoBloqueada("E07_PROTOCOLO")
        if any(k in servico for k in ("env_file", "extends", "configs", "credential_spec", "provider")):
            aprovado["sem_fontes_externas"] = False
        aprovado["perfis"] &= servico.get("profiles", []) == PERFIS.get(nome, [])
        nets = servico.get("networks", {})
        if not isinstance(nets, dict):
            raise ValidacaoBloqueada("E07_PROTOCOLO")
        aprovado["redes"] &= set(nets) == REDES[nome]
        for rede in nets:
            aprovado["redes"] &= (isinstance(networks.get(rede), dict)
                and networks[rede].get("internal") is True and not networks[rede].get("external")
                and not networks[rede].get("driver_opts"))
        ports = servico.get("ports", [])
        if not isinstance(ports, list):
            raise ValidacaoBloqueada("E07_PROTOCOLO")
        esperado = {"app": 8000, "app_demo": 8001, "evolution": 8080, "n8n": 5678}.get(nome)
        aprovado["portas"] &= len(ports) == (1 if esperado else 0)
        for port in ports:
            if not isinstance(port, dict):
                raise ValidacaoBloqueada("E07_PROTOCOLO")
            aprovado["portas"] &= (port.get("host_ip") == "127.0.0.1"
                and str(port.get("published")) == str(esperado)
                and port.get("target") == (8000 if nome == "app_demo" else esperado)
                and port.get("protocol", "tcp") == "tcp")
        build = servico.get("build")
        if nome in ("app", "app_demo"):
            aprovado["caminhos"] &= isinstance(build, dict) and build.get("context") == str(projeto / "app")
            if isinstance(build, dict):
                aprovado["caminhos"] &= build.get("dockerfile", "Dockerfile") == "Dockerfile"
                aprovado["sem_fontes_externas"] &= not any(k in build for k in ("additional_contexts", "secrets", "ssh"))
        elif build:
            aprovado["caminhos"] = False
        mounts = servico.get("volumes", [])
        if not isinstance(mounts, list):
            raise ValidacaoBloqueada("E07_PROTOCOLO")
        observados = set()
        for mount in mounts:
            if not isinstance(mount, dict):
                raise ValidacaoBloqueada("E07_PROTOCOLO")
            target = mount.get("target")
            if not isinstance(target, str) or target in observados:
                raise ValidacaoBloqueada("E07_PROTOCOLO")
            observados.add(target)
            source = MONTAGENS[nome].get(target)
            if source in ("init", "script"):
                path = projeto / "init" if source == "init" else projeto / "preparation/lightsail-24h/backup-postgres.sh"
                aprovado["montagens"] &= (mount.get("type") == "bind" and mount.get("source") == str(path)
                    and mount.get("read_only") is True)
            else:
                aprovado["montagens"] &= source is not None and mount.get("type") == "volume" and mount.get("source") == source
            if target == "/app/credenciais":
                aprovado["montagens"] &= mount.get("read_only") is True
        aprovado["montagens"] &= observados == set(MONTAGENS[nome])
        deps = servico.get("depends_on", {})
        if not isinstance(deps, dict):
            raise ValidacaoBloqueada("E07_PROTOCOLO")
        esperadas = {"app": {"postgres"}, "evolution": {"postgres", "redis"}, "n8n": {"postgres"},
                     "backup": {"postgres"}, "app_demo": {"postgres_demo"}}.get(nome, set())
        aprovado["dependencias"] &= set(deps) == esperadas
        for dependencia, atributos in deps.items():
            aprovado["dependencias"] &= (isinstance(atributos, dict)
                and atributos.get("condition") == ("service_started" if dependencia == "redis" else "service_healthy")
                and atributos.get("required", True) is True)
        grafo[nome] = set(deps)
        if nome == "app":
            env = servico.get("environment", {})
            aprovado["ambiente_fechado"] &= (isinstance(env, dict) and env.get("MODO_OPERACIONAL") == "homologacao"
                and all(env.get(f) == "false" for f in FLAGS)
                and servico.get("command") == ["uvicorn", "assessor.main:app", "--host", "0.0.0.0", "--port", "8000"])
        if nome == "app_demo":
            env = servico.get("environment", {})
            aprovado["ambiente_fechado"] &= isinstance(env, dict) and env.get("MODO_DEMO") == "true" and "ORIGEM_ACESSO_URL" not in env
        if nome == "backup":
            aprovado["ambiente_fechado"] &= (servico.get("restart", "no") == "no"
                and servico.get("entrypoint") == ["/bin/sh", "/scripts/backup-postgres.sh"])
    # Dependências ausentes/cíclicas são bloqueantes, sem publicar nomes.
    def visitar(n, pilha, vistos):
        if n in pilha or n not in grafo: return False
        if n in vistos: return True
        if not all(visitar(d, pilha | {n}, vistos) for d in grafo[n]): return False
        vistos.add(n); return True
    aprovado["dependencias"] &= all(visitar(n, set(), set()) for n in grafo)
    return aprovado


def validar_lightsail(raiz, docker):
    """Um processo protegido; nenhum probe, retry ou fallback adicional."""
    estados = {n: "nao_executado" for n in ETAPAS}
    temporario = None
    relatorio = None
    falha = None
    etapa = 1
    try:
        fontes = _originais(raiz)
        estados[ETAPAS[0]] = "aprovado"
        etapa = 2
        docker = Path(docker)
        if not docker.is_absolute() or not docker.is_file() or not os.access(docker, os.X_OK):
            raise ValidacaoBloqueada("E02_EXECUTAVEL")
        docker = docker.resolve()
        estados[ETAPAS[1]] = "aprovado"
        # A presença real do plugin só é confirmada pela execução final bem-sucedida.
        # Não sondar fora do sandbox nem introduzir outro comando/version.
        estados[ETAPAS[2]] = "nao_verificado"
        etapa = 5
        if sys.platform != "darwin" or not Path(SANDBOX).is_file():
            raise ValidacaoBloqueada("E05_INDISPONIVEL")
        etapa = 4
        temporario = tempfile.TemporaryDirectory(prefix="ma-compose-validacao-", dir="/private/tmp")
        workspace = Path(temporario.name).resolve()
        if workspace.is_relative_to(Path(raiz).resolve()):
            raise ValidacaoBloqueada("E04_AMBIENTE")
        projeto = workspace / "projeto"
        pasta = projeto / "preparation/lightsail-24h"
        for p in (pasta, projeto / "app", projeto / "init", workspace / "home", workspace / "docker-config", workspace / "tmp"):
            p.mkdir(parents=True, exist_ok=True)
        for nome, conteudo in zip(ARQUIVOS, fontes):
            (pasta / nome).write_text(conteudo)
        (pasta / "backup-postgres.sh").write_text("# fixture; execução proibida\n")
        segredo = workspace / "backup-sintetico.pgpass"
        segredo.write_text("postgres:5432:*:assessor_backup:FICTICIO\n")
        segredo.chmod(0o600)
        env = _ambiente(workspace, segredo)
        estados[ETAPAS[3]] = "aprovado"
        etapa = 5
        profile = workspace / "isolamento.sb"
        profile.write_text(_perfil(workspace, docker))
        estados[ETAPAS[4]] = "preparado"
        comando = [SANDBOX, "-f", str(profile), str(docker), "--config", env["DOCKER_CONFIG"],
            "--host", env["DOCKER_HOST"], "compose", "--project-directory", str(pasta),
            "--project-name", "ma-lightsail-validacao", "--env-file", "/dev/null",
            "-f", str(pasta / ARQUIVOS[0]), "-f", str(pasta / ARQUIVOS[1]),
            "--profile", "*", "config", "--format", "json"]
        etapa = 6
        estados[ETAPAS[5]] = "preparado"
        try:
            resultado = subprocess.run(comando, cwd=workspace, env=env, shell=False,
                stdin=subprocess.DEVNULL, capture_output=True, timeout=30)
        except subprocess.TimeoutExpired:
            raise ValidacaoBloqueada("E06_TIMEOUT") from None
        except OSError:
            raise ValidacaoBloqueada("E05_INICIO") from None
        if resultado.returncode != 0:
            estados[ETAPAS[5]] = "reprovado"
            raise ValidacaoBloqueada(_classificar_recusa(resultado.stderr))
        estados[ETAPAS[2]] = "aprovado"
        estados[ETAPAS[4]] = "aprovado"
        estados[ETAPAS[5]] = "aprovado"
        etapa = 7
        if not isinstance(resultado.stdout, bytes):
            raise ValidacaoBloqueada("E07_PROTOCOLO")
        if len(resultado.stdout) > 2097152:
            raise ValidacaoBloqueada("E07_LIMITE")
        try:
            checks = _modelo(json.loads(resultado.stdout), projeto, segredo)
        except (ValueError, TypeError, KeyError, RecursionError):
            raise ValidacaoBloqueada("E07_PROTOCOLO") from None
        estados[ETAPAS[6]] = "aprovado" if all(checks.values()) else "reprovado"
        relatorio = {"acao": "validar-lightsail", "status": "aprovado" if all(checks.values()) else "reprovado",
                     "verificacoes": checks}
        if not all(checks.values()):
            relatorio["erro"] = ValidacaoBloqueada("E07_CONFIGURACAO").relatorio()["erro"]
    except ValidacaoBloqueada as erro:
        falha = erro
        estados[ETAPAS[erro.etapa - 1]] = "reprovado"
    except Exception:
        # Não deixar exceções inesperadas imprimirem paths, valores ou traceback.
        codigos = {1: "E01_FONTES", 2: "E02_EXECUTAVEL", 4: "E04_AMBIENTE",
                   5: "E05_PREPARACAO", 6: "E06_INESPERADO", 7: "E07_PROTOCOLO"}
        falha = ValidacaoBloqueada(codigos.get(etapa, "E06_INESPERADO"))
        estados[ETAPAS[falha.etapa - 1]] = "reprovado"
    finally:
        # Nunca substituir a tentativa por execução fora do sandbox. Limpeza própria,
        # única, limitada ao TemporaryDirectory que acabamos de criar.
        try:
            if temporario is not None:
                temporario.cleanup()
            estados[ETAPAS[7]] = "aprovado"
        except Exception:
            anterior = falha.codigo if falha else None
            falha = ValidacaoBloqueada("E08_LIMPEZA")
            falha.anterior = anterior
            estados[ETAPAS[7]] = "reprovado"
    if falha is not None:
        estados[ETAPAS[falha.etapa - 1]] = "reprovado"
        falha.estados = estados
        raise falha from None
    relatorio["etapas"] = estados
    return relatorio
