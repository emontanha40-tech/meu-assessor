"""Preparação H/I pelo procedimento de testes já existente, sem ativação real."""
from pathlib import Path
import socket
import sys
import unittest

RAIZ=Path(__file__).resolve().parents[1]


def main():
    if sys.argv[1:] not in ([], ['--guard05']):raise RuntimeError("argumentos recusados")
    sys.path.insert(0,str(RAIZ/"scripts"))
    from ma import verificar,hook_ativo
    cfg,_=verificar(RAIZ,Path.cwd(),"testes")
    if not hook_ativo(cfg):raise RuntimeError("hook obrigatório")
    def recusar(*args,**kwargs):raise AssertionError("rede proibida no laboratório H/I")
    socket.socket.connect=recusar;socket.socket.connect_ex=recusar;socket.create_connection=recusar
    sys.path.insert(0,str(RAIZ/"tests/matrix_dg"))
    def casos(suite):
        for item in suite:
            if isinstance(item,unittest.TestSuite):yield from casos(item)
            else:yield item
    ordens = ('normal', 'reversa', 'intercalada') if sys.argv[1:] else ('normal',)
    for ordem in ordens:
        testes=list(casos(unittest.defaultTestLoader.discover(str(RAIZ/"tests/matrix_hi"),pattern="test_*.py")))
        if ordem=='reversa':testes.reverse()
        if ordem=='intercalada':testes=testes[::2]+testes[1::2]
        print('Ordem H/I: '+ordem,flush=True)
        if not unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite(testes)).wasSuccessful():return 1
    return 0


if __name__=="__main__":raise SystemExit(main())
