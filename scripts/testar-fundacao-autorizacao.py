"""Regressão local sem rede, credenciais, Docker ou banco persistente.

Executado pelo teste de integração das proteções via `ma --ambiente testes testes protecao`.
O Python do Mac verifica comportamento; não substitui homologação Python 3.14 no container.
"""
import os
from pathlib import Path
import socket
import sys
import tempfile

RAIZ = Path(__file__).resolve().parents[1]


def main():
    if sys.argv[1:] not in ([], ['--guard05']):
        raise RuntimeError('argumentos recusados')
    # Antes de importar a aplicação: sem herança de endpoints, chaves ou banco do usuário.
    os.environ.clear()
    os.environ.update({"PATH": "/usr/bin:/bin", "PYTHONDONTWRITEBYTECODE": "1"})
    sys.path.insert(0, str(RAIZ / "scripts"))
    from ma import verificar
    verificar(RAIZ, Path.cwd(), "testes")
    with tempfile.TemporaryDirectory(prefix="ma-autorizacao-") as pasta:
        os.environ.update({"DATABASE_URL": "sqlite://", "DADOS_DIR": pasta,
                           "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1", "TZ": "America/Sao_Paulo"})

        def rede_proibida(*args, **kwargs):
            raise AssertionError("acesso à rede proibido na regressão local de autorização")

        socket.socket.connect = rede_proibida
        socket.socket.connect_ex = rede_proibida
        sys.path.insert(0, str(RAIZ / "app"))
        import pytest
        print(f"Python {sys.version.split()[0]}; SQLite em memória; credenciais fictícias; rede bloqueada", flush=True)
        alvos = ([str(RAIZ / 'app/tests/test_api.py'), str(RAIZ / 'app/tests/test_totp_consumo.py')]
                 if sys.argv[1:] else [str(RAIZ / 'app/tests')])
        return pytest.main(["-q", "-p", "no:cacheprovider", "--basetemp", str(Path(pasta) / "pytest"), *alvos])


if __name__ == "__main__":
    raise SystemExit(main())
