"""Roteiro da suíte Lightsail, chamado somente pela descoberta protegida."""
from pathlib import Path
import os
import socket
import sys
import tempfile
import unittest

RAIZ = Path(__file__).resolve().parents[1]


def main():
    sys.path.insert(0, str(RAIZ / "scripts"))
    from ma import verificar
    verificar(RAIZ, Path.cwd(), "testes")
    with tempfile.TemporaryDirectory(prefix="ma-lightsail-") as tmp:
        if Path(tmp).resolve().is_relative_to(RAIZ):
            raise RuntimeError("temporário dentro do projeto recusado")
        # Entrada já veio mínima do teste protegido; só acrescenta valores fictícios.
        os.environ.update({"DATABASE_URL": "sqlite://", "DADOS_DIR": tmp,
            "MODO_OPERACIONAL": "homologacao", "PYTHONDONTWRITEBYTECODE": "1"})
        def rede_recusada(*_args, **_kwargs):
            raise AssertionError("rede indisponível no teste sintético")
        socket.socket.connect = rede_recusada
        socket.socket.connect_ex = rede_recusada
        socket.create_connection = rede_recusada
        sys.path.insert(0, str(RAIZ / "app"))
        suite = unittest.defaultTestLoader.discover(str(RAIZ / "tests/lightsail"), pattern="test_*.py")
        resultado = unittest.TextTestRunner(verbosity=2).run(suite)
        return 0 if resultado.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
