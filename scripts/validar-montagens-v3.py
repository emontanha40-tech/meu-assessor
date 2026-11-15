#!/usr/bin/env python3
"""Valida as montagens da unidade v3 e do rollback v3 (MA-UNIFICADO-11) em um projeto Compose ISOLADO e descartável.

Reproduz o erro de 13/11 (pacote sem as pastas de montagem em /app somente leitura) e prova a correção usando os arquivos
REAIS docker-compose.unificado-v3.yml e docker-compose.rollback-v3.yml. Nada de produção é usado: o projeto Compose tem nome
exclusivo, pasta de projeto sintética (sem .env), dados e credenciais sintéticos, rede --internal, nenhuma porta publicada,
PostgreSQL descartável em tmpfs, sem Evolution e sem chaves. Não toca nos containers existentes (Id, StartedAt e RestartCount
são comparados antes e depois) e só derruba o próprio projeto de teste. Não imprime conteúdo de dados nem segredos.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
HOME = Path.home()
DOCKER = "/Users/Windows/.docker/bin/docker"
SOCKET = "unix:///Users/Windows/.docker/run/docker.sock"
PLUGIN = "/Applications/Docker.app/Contents/Resources/cli-plugins/docker-compose"
IMAGEM = "meu-assessor-app:rollback-20261105"
ID_IMAGEM = "sha256:338ff90dd13ba67f47fd8a8fe686b0b01ef2b00818539215f75a88aed538b35f"
ROTULO = "assessor.validacao"
PACOTES = {
    "v3": ("meu-assessor-implantacao/unificado-v3", "MANIFESTO.v3.json", "docker-compose.unificado-v3.yml"),
    "rollback_v3": ("meu-assessor-rollback/rollback-v3", "MANIFESTO.rollback-v3.json", "docker-compose.rollback-v3.yml"),
}
BASE = """services:
  pg-teste:
    image: postgres:16-alpine
    pull_policy: never
    labels: {{{rotulo}: "{id}"}}
    environment: {{POSTGRES_USER: assessor_testes, POSTGRES_DB: assessor_testes, POSTGRES_HOST_AUTH_METHOD: trust}}
    tmpfs: [/var/lib/postgresql/data]
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U assessor_testes -d assessor_testes"]
      interval: 2s
      timeout: 3s
      retries: 30
  app:
    image: {imagem}
    build: ./app
    labels: {{{rotulo}: "{id}"}}
    depends_on: {{pg-teste: {{condition: service_healthy}}}}
    environment:
      DATABASE_URL: postgresql+psycopg://assessor_testes@pg-teste:5432/assessor_testes
      SECRET_KEY: sintetico-sem-valor-real
      TZ: America/Sao_Paulo
    volumes:
      - ./app:/app
networks:
  default:
    internal: true
    labels: {{{rotulo}: "{id}"}}
"""
PROGRAMA_HTTP = (
    "import sys,json,urllib.request,urllib.error\n"
    "m,u=sys.argv[1],sys.argv[2]\n"
    "d=b'{\"pergunta\":\"ajuda\"}' if m=='POST' else None\n"
    "r=urllib.request.Request('http://127.0.0.1:8000'+u,data=d,method=m,headers={'Content-Type':'application/json'})\n"
    "try:\n"
    "    print(urllib.request.urlopen(r,timeout=5).status)\n"
    "except urllib.error.HTTPError as e:\n"
    "    print(e.code)\n"
    "except Exception:\n"
    "    print(0)\n"
)


class Falha(RuntimeError):
    pass


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def pacote_estatico(chave):
    pasta, manifesto, _ = PACOTES[chave]
    raiz = HOME / pasta
    esperado = json.loads((RAIZ / "implantacao/unificado-min" / manifesto).read_text())
    r = {"arquivos": len(esperado), "divergentes": 0, "extras": 0, "pontos_ok": True}
    for n, h in esperado.items():
        p = raiz / n
        if p.is_symlink() or not p.is_file() or sha(p) != h:
            r["divergentes"] += 1
    for d, _, fs in os.walk(raiz / "app"):
        for f in fs:
            if (Path(d) / f).relative_to(raiz).as_posix() not in esperado:
                r["extras"] += 1
    for n in ("dados", "credenciais"):
        p = raiz / "app" / n
        if p.is_symlink() or not p.is_dir() or any(p.iterdir()):
            r["pontos_ok"] = False
    r["aprovado"] = r["divergentes"] == 0 and r["extras"] == 0 and r["pontos_ok"]
    return r


class Docker:
    def __init__(self, tmp, config):
        self.tmp, self.config = tmp, config

    def env(self, home):
        return {"PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "HOME": str(home), "LANG": "C", "DOCKER_HOST": SOCKET,
                "DOCKER_CONFIG": str(self.config), "COMPOSE_DISABLE_ENV_FILE": "1"}

    def run(self, args, home=None, timeout=180):
        p = subprocess.run([DOCKER, *args], env=self.env(home or HOME), capture_output=True, text=True, timeout=timeout)
        return p.returncode, p.stdout, p.stderr

    def containers(self):
        rc, ids, _ = self.run(["ps", "-a", "-q", "--no-trunc"])
        linhas = []
        for i in ids.split():
            _, o, _ = self.run(["inspect", "--format", "{{.Id}} {{.Name}} {{.State.Status}} {{.State.StartedAt}} {{.RestartCount}}", i])
            linhas.append(o.strip())
        _, redes, _ = self.run(["network", "ls", "--format", "{{.Name}}"])
        _, vols, _ = self.run(["volume", "ls", "-q"])
        return sorted(linhas), sorted(redes.split()), sorted(vols.split())


def copiar_pacote(origem, destino, pontos):
    shutil.copytree(origem, destino, symlinks=False)
    if not pontos:
        for n in ("dados", "credenciais"):
            shutil.rmtree(destino / "app" / n)


def caso(d, tmp, identidade, nome, chave, pontos, override, esperado_ok, remover_origem=None):
    pasta, _, arquivo = PACOTES[chave]
    home = tmp / f"home-{nome}"
    copiar_pacote(HOME / pasta, home / pasta, pontos)
    proj = tmp / f"proj-{nome}"
    (proj / "app" / "dados").mkdir(parents=True)
    (proj / "app" / "credenciais").mkdir()
    (proj / "app" / "dados" / "marcador-sintetico.txt").write_text("sintetico")
    (proj / "app" / "credenciais" / "marcador-sintetico.txt").write_text("sintetico")
    if remover_origem:
        shutil.rmtree(proj / "app" / remover_origem)
    base = tmp / f"base-{nome}.yml"
    base.write_text(BASE.format(rotulo=ROTULO, id=identidade, imagem=IMAGEM))
    projeto = f"ma-mont-{identidade[:8]}-{nome}"
    comp = ["compose", "-p", projeto, "--project-directory", str(proj), "-f", str(base), "-f", str(RAIZ / arquivo)]
    r = {"caso": nome, "esperado": "sobe" if esperado_ok else "falha"}
    try:
        rc, _, err = d.run([*comp, "up", "-d", "pg-teste"], home=home, timeout=240)
        if rc != 0:
            raise Falha("pg-teste não subiu")
        rc, out, err = d.run([*comp, "up", "-d", "--no-deps", "app"], home=home, timeout=240)
        r["up_codigo"] = rc
        if not esperado_ok:
            r["erro_somente_leitura"] = "read-only file system" in err
            r["erro_origem_ausente"] = "bind source path does not exist" in err or "no such file or directory" in err.lower()
            r["origem_criada_no_host"] = bool(remover_origem) and (proj / "app" / remover_origem).exists()
            r["aprovado"] = rc != 0 and (r["erro_somente_leitura"] if not remover_origem else
                                          r["erro_origem_ausente"] and not r["origem_criada_no_host"])
            return r
        if rc != 0:
            raise Falha("app não subiu")
        _, cid, _ = d.run([*comp, "ps", "-q", "app"], home=home)
        cid = cid.strip()
        saude = "0"
        for _ in range(45):
            _, saude, _ = d.run(["exec", cid, "python", "-c", PROGRAMA_HTTP, "GET", "/health"])
            if saude.strip() == "200":
                break
            time.sleep(2)
        r["health"] = int(saude.strip() or 0)
        _, a, _ = d.run(["exec", cid, "python", "-c", PROGRAMA_HTTP, "POST", "/api/v1/assistente"])
        r["assistente"] = int(a.strip() or 0)
        _, m, _ = d.run(["inspect", "--format",
                         '{{range .Mounts}}{{.Destination}}|{{.RW}}|{{.Source}}{{"\\n"}}{{end}}', cid])
        montagens = {l.split("|")[0]: (l.split("|")[1], l.split("|", 2)[2]) for l in m.strip().splitlines()}
        r["montagens"] = {k: ("rw" if v[0] == "true" else "ro") for k, v in sorted(montagens.items())}
        r["origens_corretas"] = (
            montagens["/app"][1].endswith(pasta + "/app")
            and montagens["/app/dados"][1].endswith("proj-" + nome + "/app/dados")
            and montagens["/app/credenciais"][1].endswith("proj-" + nome + "/app/credenciais"))
        rc1, _, _ = d.run(["exec", cid, "sh", "-c", "touch /app/escrita-teste"])
        rc2, _, _ = d.run(["exec", cid, "sh", "-c", "touch /app/dados/escrita-teste && touch /app/credenciais/escrita-teste"])
        r["app_somente_leitura"] = rc1 != 0
        r["dados_gravaveis"] = rc2 == 0 and (proj / "app/dados/escrita-teste").exists() and (proj / "app/credenciais/escrita-teste").exists()
        _, ls, _ = d.run(["exec", cid, "sh", "-c", "ls /app/dados /app/credenciais | grep -c marcador-sintetico"])
        r["origem_visivel_no_container"] = ls.strip() == "2"
        _, img, _ = d.run(["inspect", "--format", "{{.Image}} {{.RestartCount}} {{.State.Status}}", cid])
        imagem, reinicios, estado = img.split()
        r.update(imagem_ok=imagem == ID_IMAGEM, reinicios=int(reinicios), estado=estado)
        _, logs, lerr = d.run(["logs", cid])
        texto = logs + lerr
        r["erros_no_log"] = sum(texto.lower().count(x) for x in ("traceback", "error"))
        esperado_assistente = 401 if chave == "v3" else 404
        r["aprovado"] = (r["health"] == 200 and r["assistente"] == esperado_assistente and r["origens_corretas"]
                         and r["app_somente_leitura"] and r["dados_gravaveis"] and r["origem_visivel_no_container"]
                         and r["imagem_ok"] and r["reinicios"] == 0 and estado == "running" and r["erros_no_log"] == 0)
        return r
    except Falha as e:
        r.update(aprovado=False, erro=str(e))
        return r
    finally:
        if projeto.startswith("ma-mont-"):
            d.run([*comp, "down", "-v", "--remove-orphans", "-t", "5"], home=home, timeout=120)


def main():
    identidade = uuid.uuid4().hex
    rel = {"pacotes": {c: pacote_estatico(c) for c in PACOTES}}
    for c in PACOTES:
        t = (RAIZ / PACOTES[c][2]).read_text()
        ok = t.count("bind: {create_host_path: false}") == 3
        rel["pacotes"][c]["compose_create_host_path_false"] = ok
        rel["pacotes"][c]["aprovado"] = rel["pacotes"][c]["aprovado"] and ok
    with tempfile.TemporaryDirectory(prefix="ma-montagens-", dir="/private/tmp") as t:
        tmp = Path(t).resolve()
        os.chmod(tmp, 0o700)
        config = tmp / "docker-config"
        (config / "cli-plugins").mkdir(parents=True)
        (config / "cli-plugins" / "docker-compose").symlink_to(PLUGIN)
        d = Docker(tmp, config)
        rc, imagem, _ = d.run(["image", "inspect", IMAGEM, "--format", "{{.Id}}"])
        if imagem.strip() != ID_IMAGEM:
            raise Falha("imagem de produção diferente do esperado")
        antes = d.containers()
        casos = [
            caso(d, tmp, identidade, "a-sem-pontos", "v3", False, None, False),
            caso(d, tmp, identidade, "b-v3-corrigido", "v3", True, None, True),
            caso(d, tmp, identidade, "c-rollback-corrigido", "rollback_v3", True, None, True),
            caso(d, tmp, identidade, "d-origem-ausente", "v3", True, None, False, remover_origem="credenciais"),
        ]
        rel["casos"] = casos
        depois = d.containers()
        rel["producao_inalterada"] = antes == depois
        rel["containers_antes"] = len(antes[0])
        _, restos, _ = d.run(["ps", "-a", "-q", "--filter", f"label={ROTULO}={identidade}"])
        _, redes, _ = d.run(["network", "ls", "-q", "--filter", f"label={ROTULO}={identidade}"])
        rel["restos_do_teste"] = len(restos.split()) + len(redes.split())
    rel["aprovado"] = (all(v["aprovado"] for v in rel["pacotes"].values()) and all(c["aprovado"] for c in casos)
                       and rel["producao_inalterada"] and rel["restos_do_teste"] == 0)
    print(json.dumps(rel, indent=1, sort_keys=True))
    return 0 if rel["aprovado"] else 2


if __name__ == "__main__":
    sys.exit(main())
