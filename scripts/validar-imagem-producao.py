#!/usr/bin/env python3
"""Valida a unidade v3 e o rollback v3 na imagem de produção JÁ EXISTENTE, com PostgreSQL sintético.

Sem argumentos. Não faz build, pull, Compose, prune, parada ou recriação de containers existentes; não publica
portas, não monta o socket Docker nem volumes reais e não usa credenciais. Cria somente uma rede --internal, um
PostgreSQL descartável (tmpfs, usuário sintético) e containers de teste --rm, todos com nome e rótulo exclusivos,
e os remove após confirmar a identidade. Compara os containers existentes (Id, estado, StartedAt) antes e depois.
Cada comando Docker passa por uma guarda que recusa tudo o que não está enumerado aqui.
"""
import hashlib
import json
import os
import pwd
import re
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
IMAGEM_APP = "meu-assessor-app:rollback-20261105"
ID_APP = "sha256:338ff90dd13ba67f47fd8a8fe686b0b01ef2b00818539215f75a88aed538b35f"
IMAGEM_PG = "postgres:16-alpine"
URL_PG = "postgresql+psycopg://assessor_testes@postgres-testes:5432/assessor_testes"
PYTHON_ESPERADO = "Python 3.12.16"
ROTULO = "assessor.validacao"
PACOTES = (("v3", "meu-assessor-implantacao/unificado-v3", "MANIFESTO.v3.json", 177),
           ("rollback_v3", "meu-assessor-rollback/rollback-v3", "MANIFESTO.rollback-v3.json", 175))
SUBCOMANDOS = {"ps", "inspect", "image", "network", "volume", "run", "rm", "exec"}
SUBACOES = {"image": {"inspect"}, "network": {"create", "rm", "ls", "inspect"}, "volume": {"ls"}}
PROIBIDOS = {"--privileged", "-p", "--publish", "-P", "--publish-all", "--pid", "--ipc", "--userns", "--uts",
             "--device", "--volumes-from", "--add-host", "--env-file", "--cap-add", "-v", "--volume",
             "--security-opt=seccomp=unconfined", "--net", "--link"}
TEXTOS_PROIBIDOS = ("docker.sock", "/var/run", "prune", "compose", "--pull=always", "--pull=missing")


class Bloqueio(RuntimeError):
    pass


class Docker:
    """Único ponto de acesso ao Docker; valida cada chamada e só remove o que foi confirmado como do ensaio."""

    def __init__(self, executavel, ambiente, fontes_permitidas, run=subprocess.run):
        self.executavel, self.ambiente, self.run = executavel, ambiente, run
        self.fontes = set(fontes_permitidas)
        self.redes_permitidas = set()
        self.confirmados = set()   # IDs cuja identidade (rótulo) foi conferida
        self.container_pg = None

    def _guarda(self, args):
        if not args or args[0] not in SUBCOMANDOS:
            raise Bloqueio("subcomando Docker não autorizado")
        if args[0] in SUBACOES and (len(args) < 2 or args[1] not in SUBACOES[args[0]]):
            raise Bloqueio("ação Docker não autorizada")
        # Em `run`, as opções do Docker terminam na imagem; depois dela vão os argumentos do Python/pytest
        # (que usam -p e -v legitimamente) e só os textos proibidos continuam valendo.
        fim = next((i for i, a in enumerate(args) if args[0] == "run" and a in (IMAGEM_APP, IMAGEM_PG)), len(args))
        for i, a in enumerate(args):
            if (a in PROIBIDOS and i < fim) or any(t in a for t in TEXTOS_PROIBIDOS):
                raise Bloqueio("opção Docker proibida")
        if args[0] == "rm":
            if len(args) != 3 or args[1] != "-f" or args[2] not in self.confirmados:
                raise Bloqueio("remoção só de recurso com identidade confirmada")
        if args[:2] == ("network", "rm") and (len(args) != 3 or args[2] not in self.confirmados):
            raise Bloqueio("remoção de rede sem identidade confirmada")
        if args[0] == "exec" and (len(args) < 3 or args[1] != self.container_pg or args[2] != "pg_isready"):
            raise Bloqueio("exec somente pg_isready no PostgreSQL do ensaio")
        if args[0] == "run":
            self._guarda_run(args)

    def _guarda_run(self, args):
        for i, a in enumerate(args):
            valor = args[i + 1] if i + 1 < len(args) else ""
            if a == "--network" and valor != "none" and valor not in self.redes_permitidas:
                raise Bloqueio("rede não autorizada")
            if a == "--mount":
                m = re.fullmatch(r"type=bind,source=(.+),target=/app,readonly", valor)
                if not m or m[1] not in self.fontes:
                    raise Bloqueio("montagem não autorizada")
            if a == "--entrypoint" and valor != "python":
                raise Bloqueio("entrypoint não autorizado")
            if a == "--tmpfs" and valor.split(":")[0] not in ("/tmp", "/var/lib/postgresql/data"):
                raise Bloqueio("tmpfs não autorizado")
        if "--network" not in args or "--label" not in args:
            raise Bloqueio("rede e rótulo são obrigatórios")
        i = args.index("--pull") if "--pull" in args else -1
        if i < 0 or args[i + 1] != "never":
            raise Bloqueio("pull never é obrigatório")

    def __call__(self, *args, conferir=True, timeout=120):
        self._guarda(args)
        r = self.run([self.executavel, *args], env=self.ambiente, capture_output=True, text=True,
                     errors="replace", stdin=subprocess.DEVNULL, timeout=timeout)
        if conferir and r.returncode:
            raise Bloqueio("falha em docker " + args[0])
        return r


def hash_arquivos(base):
    arquivos = {}
    for p in sorted(base.rglob("*")):
        if p.is_symlink():
            raise Bloqueio("link simbólico no pacote")
        if p.is_file() and p.name not in ("MANIFESTO.json", "ORIGEM.json"):
            arquivos[p.relative_to(base).as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
    return arquivos


def verificar_pacote(base, manifesto, quantidade):
    if base.is_symlink() or not (base / "app").is_dir() or (base / "app").is_symlink():
        raise Bloqueio("pacote ausente ou inválido")
    esperado = json.loads(manifesto.read_text())
    reais = hash_arquivos(base)  # estrito: qualquer arquivo extra na raiz também reprova
    if reais != esperado or len(reais) != quantidade:
        raise Bloqueio("pacote diverge do manifesto")
    return len(reais)


def foto(dk):
    estado = {}
    for cid in dk("ps", "-a", "-q", "--no-trunc").stdout.split():
        r = dk("inspect", "--format", "{{.Id}}|{{.Name}}|{{.State.Status}}|{{.State.StartedAt}}|{{.RestartCount}}",
               cid, conferir=False)
        if r.returncode == 0 and r.stdout.strip():
            i, nome, st, ini, rc = r.stdout.strip().split("|")
            estado[i] = (nome, st, ini, rc)
    return estado


def resumir(texto):
    ultima = [l for l in texto.splitlines() if re.search(r"\b(passed|failed|skipped|error|errors|no tests ran)\b", l)
              and re.search(r"\bin \d", l)]
    final = ultima[-1] if ultima else ""
    contagens = {k: int(m[1]) if (m := re.search(r"(\d+) " + k, final)) else 0
                 for k in ("passed", "failed", "skipped", "error")}
    falhas = sorted(set(re.findall(r"^(?:FAILED|ERROR) (tests/[A-Za-z0-9_/.]+(?:::[A-Za-z0-9_\[\]-]+)?)", texto, re.M)))[:30]
    skips = {}
    for m in re.finditer(r"^SKIPPED \[(\d+)\] (tests/[A-Za-z0-9_/.]+):\d+: (.{0,90})", texto, re.M):
        chave = m[2] + ": " + m[3].strip()
        skips[chave] = skips.get(chave, 0) + int(m[1])
    return {**contagens, "falhas": falhas, "skips": skips}


def argumentos_teste(identidade, nome, rede, fonte, comando, extras=()):
    env = ["DATABASE_URL=sqlite://", "DADOS_DIR=/tmp/assessor-dados-teste", "PYTEST_DISABLE_PLUGIN_AUTOLOAD=1",
           "TZ=America/Sao_Paulo", "TETO_IA_USD_MES=0", "ANTHROPIC_API_KEY=", "OPENAI_API_KEY=", *extras]
    args = ["run", "--rm", "--pull", "never", "--name", nome, "--label", f"{ROTULO}={identidade}",
            "--network", rede, "--read-only", "--tmpfs", "/tmp:rw,nosuid,nodev", "--cap-drop", "ALL",
            "--security-opt", "no-new-privileges", "--user", "65534:65534", "--entrypoint", "python",
            "--cpus", "2", "--memory", "2g", "--pids-limit", "512", "--workdir", "/app"]
    if fonte:
        args += ["--mount", f"type=bind,source={fonte},target=/app,readonly"]
    for e in env:
        args += ["-e", e]
    return [*args, IMAGEM_APP, *comando]


def pg_argumentos(identidade, nome, rede):
    # Espelha validar-python314.py: tmpfs, usuário sintético, sem portas; limites de recurso adicionais.
    return ["run", "--detach", "--rm", "--pull", "never", "--name", nome, "--label", f"{ROTULO}={identidade}",
            "--network", rede, "--network-alias", "postgres-testes", "--tmpfs", "/var/lib/postgresql/data",
            "--cpus", "1", "--memory", "512m", "--pids-limit", "256",
            "-e", "POSTGRES_USER=assessor_testes", "-e", "POSTGRES_DB=assessor_testes",
            "-e", "POSTGRES_HOST_AUTH_METHOD=trust", IMAGEM_PG]


def remover_se_identico(dk, tipo, nome, identidade):
    """Remove somente se o recurso existe e carrega o rótulo desta execução."""
    if tipo == "container":
        r = dk("inspect", "--format", '{{.Id}}|{{index .Config.Labels "' + ROTULO + '"}}', nome, conferir=False)
    else:
        r = dk("network", "inspect", "--format", '{{.Id}}|{{index .Labels "' + ROTULO + '"}}', nome, conferir=False)
    if r.returncode != 0:
        return "ausente"
    rid, _, rotulo = r.stdout.strip().partition("|")
    if rotulo != identidade or not rid:
        return "identidade-divergente-nao-removido"
    dk.confirmados.add(rid)
    if tipo == "container":
        dk("rm", "-f", rid, conferir=False)
    else:
        dk("network", "rm", rid, conferir=False)
    return "removido"


def executar(dk, pacotes, identidade, logdir):
    rel = {"identidade": identidade, "etapas": {}}
    rede, pg = identidade + "-rede", identidade + "-pg"
    dk.redes_permitidas.add(rede)
    dk.container_pg = pg
    criou_rede = criou_pg = False
    antes = foto(dk)
    redes0 = set(dk("network", "ls", "--format", "{{.Name}}").stdout.split())
    volumes0 = set(dk("volume", "ls", "-q").stdout.split())
    rel["containers_existentes"] = len(antes)
    try:
        r = dk("image", "inspect", "--format", "{{.Id}}", IMAGEM_APP)
        rel["imagem"] = {"nome": IMAGEM_APP, "id": r.stdout.strip(), "confere": r.stdout.strip() == ID_APP}
        if not rel["imagem"]["confere"]:
            raise Bloqueio("ID da imagem diverge do esperado")
        dk("image", "inspect", "--format", "{{.Id}}", IMAGEM_PG)
        dk("network", "create", "--internal", "--label", f"{ROTULO}={identidade}", rede)
        criou_rede = True
        r = dk(*pg_argumentos(identidade, pg, rede))
        criou_pg = True
        limite = time.monotonic() + 60
        while dk("exec", pg, "pg_isready", "-h", "127.0.0.1", "-U", "assessor_testes", "-d", "assessor_testes",
                 conferir=False).returncode:
            if time.monotonic() > limite:
                raise Bloqueio("PostgreSQL descartável não ficou pronto")
            time.sleep(0.5)
        rel["etapas"]["postgres_pronto"] = True

        def rodar(rotulo_etapa, rede_uso, fonte, comando, extras=(), timeout=900):
            nome = f"{identidade}-{rotulo_etapa}"
            r = dk(*argumentos_teste(identidade, nome, rede_uso, fonte, comando, extras), conferir=False, timeout=timeout)
            (logdir / f"{rotulo_etapa}.log").write_text((r.stdout or "") + "\n--- stderr ---\n" + (r.stderr or ""))
            return r

        r = rodar("python", "none", None, ["-V"])
        rel["python"] = {"versao": (r.stdout or r.stderr).strip(), "codigo": r.returncode}
        if r.returncode or rel["python"]["versao"] != PYTHON_ESPERADO:
            raise Bloqueio("Python da imagem diferente do esperado")
        r = rodar("pipcheck", "none", None, ["-m", "pip", "check"])
        rel["pip_check"] = {"codigo": r.returncode, "saida": (r.stdout or "").strip()[:300]}
        if r.returncode:
            raise Bloqueio("pip check reprovou")
        pytest = ["-B", "-m", "pytest", "-q", "-p", "no:cacheprovider", "--basetemp", "/tmp/pytest", "-rs"]
        url = ("ASSESSOR_TESTES_POSTGRES_URL=" + URL_PG,)
        for nome, base, _, qtd in pacotes:
            fonte = str(base / "app")
            r = rodar(nome, rede, fonte, [*pytest, "tests"], url)
            resumo = {**resumir(r.stdout or ""), "codigo": r.returncode, "arquivos": qtd}
            rel["etapas"][nome] = resumo
            if r.returncode or resumo["failed"] or resumo["error"]:
                raise Bloqueio("testes de " + nome + " reprovaram")
            if nome == "v3":
                # Sem -q: -q e -v se anulam e os IDs dos testes não seriam listados.
                r = rodar("integracao", rede, fonte, ["-B", "-m", "pytest", "-v", "-p", "no:cacheprovider",
                                                      "--basetemp", "/tmp/pytest-integracao", "-rs", "tests/integracao"],
                          url, timeout=300)
                saida = r.stdout or ""
                passou = sorted(set(re.findall(r"^(tests/integracao/\S+::\S+) PASSED", saida, re.M)))
                rel["etapas"]["integracao_postgres"] = {"codigo": r.returncode, "aprovados": passou,
                                                        **{k: v for k, v in resumir(saida).items() if k in ("passed", "failed", "skipped", "skips")}}
                if r.returncode or len(passou) != 6:
                    raise Bloqueio("os seis testes PostgreSQL não foram todos aprovados")
        rel["status"] = "aprovado"
    except Bloqueio as erro:
        rel["status"] = "bloqueado"
        rel["causa"] = str(erro)
    except subprocess.TimeoutExpired:
        rel["status"] = "bloqueado"
        rel["causa"] = "tempo limite excedido"
    finally:
        rel["limpeza"] = {}
        # Executa-se a limpeza mesmo em falha; só recursos com o rótulo desta execução são removidos.
        for etapa in ("python", "pipcheck", "v3", "rollback_v3", "integracao"):
            rel["limpeza"][etapa] = remover_se_identico(dk, "container", f"{identidade}-{etapa}", identidade)
        if criou_pg:
            rel["limpeza"]["postgres"] = remover_se_identico(dk, "container", pg, identidade)
        if criou_rede:
            rel["limpeza"]["rede"] = remover_se_identico(dk, "rede", rede, identidade)
    depois = foto(dk)
    rel["isolamento"] = {
        "containers_existentes_inalterados": depois == antes,
        "containers_antes": len(antes), "containers_depois": len(depois),
        "redes_inalteradas": set(dk("network", "ls", "--format", "{{.Name}}").stdout.split()) == redes0,
        "volumes_inalterados": set(dk("volume", "ls", "-q").stdout.split()) == volumes0,
        "restos_do_ensaio": {
            "containers": len(dk("ps", "-a", "-q", "--filter", f"label={ROTULO}={identidade}").stdout.split()),
            "redes": len(dk("network", "ls", "-q", "--filter", f"label={ROTULO}={identidade}").stdout.split())}}
    if not (rel["isolamento"]["containers_existentes_inalterados"] and rel["isolamento"]["redes_inalteradas"]
            and rel["isolamento"]["volumes_inalterados"] and not any(rel["isolamento"]["restos_do_ensaio"].values())):
        rel["status"] = "bloqueado"
        rel.setdefault("causa", "isolamento não comprovado")
    return rel


def main():
    cfg = json.loads((RAIZ / ".ma/contexto.local.json").read_text())
    docker_cfg = RAIZ / ".ma/docker"
    if docker_cfg.is_symlink() or not docker_cfg.is_dir():
        raise Bloqueio("configuração Docker isolada ausente")
    home = Path(pwd.getpwuid(os.getuid()).pw_dir)
    pacotes = []
    for nome, relativo, manifesto, qtd in PACOTES:
        base = home / relativo
        verificar_pacote(base, RAIZ / "implantacao/unificado-min" / manifesto, qtd)
        pacotes.append((nome, base, manifesto, qtd))
    ambiente = {"PATH": "/usr/bin:/bin", "LANG": "C", "DOCKER_HOST": cfg["docker_socket"], "DOCKER_CONFIG": str(docker_cfg)}
    dk = Docker(cfg["docker"], ambiente, [str(b / "app") for _, b, _, _ in pacotes])
    identidade = "ma-v3-val-" + uuid.uuid4().hex[:10]
    logdir = Path(tempfile.mkdtemp(prefix=identidade + "-", dir="/private/tmp"))
    print("Recursos exclusivos desta validação:", identidade, "| logs:", logdir, file=sys.stderr, flush=True)
    for existente in (dk("ps", "-a", "-q", "--filter", f"label={ROTULO}={identidade}").stdout.split(),
                      dk("network", "ls", "-q", "--filter", f"name={identidade}").stdout.split()):
        if existente:
            raise Bloqueio("colisão de nome")
    rel = executar(dk, pacotes, identidade, logdir)
    rel["logs"] = str(logdir)
    # Pacotes não podem ter mudado durante o ensaio (montagem somente leitura).
    for nome, base, manifesto, qtd in pacotes:
        verificar_pacote(base, RAIZ / "implantacao/unificado-min" / manifesto, qtd)
    print(json.dumps(rel, ensure_ascii=False, sort_keys=True, indent=1))
    return 0 if rel["status"] == "aprovado" else 2


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Bloqueio as erro:
        print(json.dumps({"status": "bloqueado", "causa": str(erro)}, ensure_ascii=False))
        raise SystemExit(2)
