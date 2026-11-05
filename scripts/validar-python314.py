"""Valida Python 3.14.10 sem Compose, .env, volumes ou serviços existentes.

Uso na raiz do projeto: python scripts/validar-python314.py
Requer Docker. Cria e remove somente recursos descartáveis com identificador próprio.
"""
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import uuid


RAIZ = Path(__file__).resolve().parents[1]


def executar(*args, conferir=True, capturar=False):
    return subprocess.run(args, check=conferir, capture_output=capturar, text=True)


def preparar_contexto(destino: Path):
    """Copia somente fontes e configuração de build; nunca a pasta de dados ou credenciais."""
    app = RAIZ / "app"
    for nome in ("Dockerfile", ".dockerignore", "requirements.txt", "requirements.lock", "alembic.ini"):
        shutil.copyfile(app / nome, destino / nome)
    nomes = executar("git", "-C", str(RAIZ), "ls-files", "--cached", "--others", "--exclude-standard", "--",
                     "app/assessor", "app/tests", "app/alembic", capturar=True).stdout.splitlines()
    extensoes = {".py", ".mako", ".html", ".css", ".js", ".svg", ".webmanifest"}
    for nome in nomes:
        origem = RAIZ / nome
        if origem.suffix not in extensoes or origem.is_symlink() or not origem.is_file():
            continue
        arquivo = destino / origem.relative_to(app)
        arquivo.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(origem, arquivo)


def main():
    identidade = "assessor-validacao-" + uuid.uuid4().hex[:12]
    rede, postgres, imagem = identidade + "-rede", identidade + "-pg", identidade + ":py314"
    recursos = {"rede": False, "postgres": False, "imagem": False}
    print("Recursos exclusivos desta validação:", identidade, flush=True)
    try:
        # O contexto original app/ não é enviado ao Docker: importações e credenciais ficam no PC.
        with tempfile.TemporaryDirectory(prefix="assessor-python314-") as pasta:
            preparar_contexto(Path(pasta))
            executar("docker", "build", "-t", imagem, pasta)
            recursos["imagem"] = True
        isolamento = ["--rm", "--read-only", "--tmpfs", "/tmp:rw,nosuid,nodev", "--cap-drop", "ALL",
                      "--security-opt", "no-new-privileges", "--user", "65534:65534", "--entrypoint", "python"]
        executar("docker", "run", "--network", "none", *isolamento, imagem, "-m", "pip", "check")
        executar("docker", "run", "--network", "none", *isolamento, imagem, "-B", "tests/executar_isolado.py", "tests")
        executar("docker", "network", "create", "--internal", "--label", "assessor.validacao=" + identidade, rede)
        recursos["rede"] = True
        executar("docker", "run", "--detach", "--rm", "--name", postgres, "--label", "assessor.validacao=" + identidade,
                 "--network", rede, "--network-alias", "postgres-testes", "--tmpfs", "/var/lib/postgresql/data",
                 "-e", "POSTGRES_USER=assessor_testes", "-e", "POSTGRES_DB=assessor_testes",
                 "-e", "POSTGRES_HOST_AUTH_METHOD=trust", "postgres:16-alpine")
        recursos["postgres"] = True
        limite = time.monotonic() + 60
        while True:
            pronto = executar("docker", "exec", postgres, "pg_isready", "-h", "127.0.0.1",
                              "-U", "assessor_testes", "-d", "assessor_testes",
                              conferir=False, capturar=True)
            if pronto.returncode == 0:
                break
            if time.monotonic() > limite:
                raise RuntimeError("PostgreSQL descartável não ficou pronto")
            time.sleep(0.5)
        executar("docker", "run", "--network", rede, *isolamento,
                 "-e", "ASSESSOR_TESTES_POSTGRES_URL=postgresql+psycopg://assessor_testes@postgres-testes:5432/assessor_testes",
                 imagem, "-B", "tests/executar_isolado.py", "tests/integracao")
        print("Validação concluída; sem migrações, dados reais ou serviços de produção.", flush=True)
    finally:
        # Apenas nomes únicos criados por esta execução. Não usa prune nem comandos do Compose.
        if recursos["postgres"]:
            executar("docker", "rm", "-f", postgres, conferir=False)
        if recursos["rede"]:
            executar("docker", "network", "rm", rede, conferir=False)
        if recursos["imagem"]:
            executar("docker", "image", "rm", imagem, conferir=False)


if __name__ == "__main__":
    main()
