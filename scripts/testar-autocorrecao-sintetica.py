"""Roteiro fixo, chamado somente pela suíte protegida; nunca recebe paths ou comandos."""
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
    def sem_rede(*_args, **_kwargs):raise AssertionError("rede proibida na validação sintética")
    socket.socket.connect = sem_rede
    socket.socket.connect_ex = sem_rede
    socket.create_connection = sem_rede
    suite = unittest.defaultTestLoader.discover(str(RAIZ / "tests/autocorrecao"), pattern="test_*.py")
    resultado = unittest.TextTestRunner(verbosity=2).run(suite)
    return 0 if resultado.wasSuccessful() else 1


if __name__ == "__main__":raise SystemExit(main())
