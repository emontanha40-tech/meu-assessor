"""Entrada fixa da validação C.1 sintética, somente pela suíte protegida."""
from pathlib import Path
import socket
import sys
import unittest

RAIZ = Path(__file__).resolve().parents[1]


def main():
    if len(sys.argv) != 1:raise RuntimeError("argumentos não autorizados")
    sys.path.insert(0, str(RAIZ / "scripts"))
    from ma import verificar, hook_ativo
    cfg, _ = verificar(RAIZ, Path.cwd(), "testes")
    if not hook_ativo(cfg):raise RuntimeError("hook obrigatório")
    def sem_rede(*_args, **_kwargs):raise AssertionError("rede proibida no laboratório C.1")
    socket.socket.connect = sem_rede
    socket.socket.connect_ex = sem_rede
    socket.create_connection = sem_rede
    suite = unittest.defaultTestLoader.discover(str(RAIZ / "tests/autocorrecao_c1"), pattern="test_*.py")
    return 0 if unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful() else 1


if __name__ == "__main__":raise SystemExit(main())
