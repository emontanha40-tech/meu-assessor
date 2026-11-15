"""Descoberta fixa D–G; somente fixtures, sem nova ação do Guardião."""
from pathlib import Path
import socket
import sys
import unittest

RAIZ=Path(__file__).resolve().parents[1]


def main():
    if len(sys.argv)!=1:raise RuntimeError("argumentos recusados")
    sys.path.insert(0,str(RAIZ/"scripts"))
    from ma import verificar,hook_ativo
    cfg,_=verificar(RAIZ,Path.cwd(),"testes")
    if not hook_ativo(cfg):raise RuntimeError("hook obrigatório")
    def recusar(*args,**kwargs):raise AssertionError("rede proibida no laboratório D–G")
    socket.socket.connect=recusar;socket.socket.connect_ex=recusar;socket.create_connection=recusar
    suite=unittest.defaultTestLoader.discover(str(RAIZ/"tests/matrix_dg"),pattern="test_*.py")
    return 0 if unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful() else 1


if __name__=="__main__":raise SystemExit(main())
