"""Executor para containers descartáveis: sem credenciais herdadas e sem rede externa.

Uso: python -B tests/executar_isolado.py tests
O PostgreSQL opcional só pode ser o serviço postgres-testes da rede interna de validação.
"""
import os
from pathlib import Path
import socket
import sys


URL_POSTGRES_TESTE = "postgresql+psycopg://assessor_testes@postgres-testes:5432/assessor_testes"


def main() -> int:
    if sys.version_info[:3] != (3, 14, 10):
        raise RuntimeError("a validação exige Python 3.14.10")
    if not Path("/.dockerenv").is_file():
        raise RuntimeError("execute somente no container descartável de testes")
    url = os.environ.get("ASSESSOR_TESTES_POSTGRES_URL", "")
    if url and url != URL_POSTGRES_TESTE:
        raise RuntimeError("endereço de PostgreSQL não autorizado para testes")
    os.environ.clear()
    os.environ.update({"DATABASE_URL": "sqlite://", "DADOS_DIR": "/tmp/assessor-dados-teste",
                       "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1", "PYTHONDONTWRITEBYTECODE": "1",
                       "TZ": "America/Sao_Paulo"})
    if url:
        os.environ["ASSESSOR_TESTES_POSTGRES_URL"] = url
    permitidos = {r[4][0] for r in socket.getaddrinfo("postgres-testes", 5432, type=socket.SOCK_STREAM)} if url else set()
    conectar = socket.socket.connect

    def conectar_so_ao_teste(self, endereco):
        if self.family == socket.AF_UNIX or (isinstance(endereco, tuple)
                                            and endereco[0] in permitidos and endereco[1] == 5432):
            return conectar(self, endereco)
        raise AssertionError("acesso de rede proibido nos testes isolados")

    socket.socket.connect = conectar_so_ao_teste
    socket.socket.connect_ex = conectar_so_ao_teste
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import pytest
    print(f"Python {sys.version.split()[0]}; sem credenciais reais; PostgreSQL descartável: {bool(url)}")
    return pytest.main(["-q", "-p", "no:cacheprovider", *sys.argv[1:]])


if __name__ == "__main__":
    raise SystemExit(main())
