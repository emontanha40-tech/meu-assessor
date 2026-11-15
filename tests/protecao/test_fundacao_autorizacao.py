"""Ponte para regressão da aplicação pelo comando protegido já existente."""
from pathlib import Path
import subprocess
import sys
import unittest


class FundacaoAutorizacao(unittest.TestCase):
    def test_regressao_da_aplicacao_em_ambiente_local_isolado(self):
        raiz = Path(__file__).resolve().parents[2]
        resultado = subprocess.run([sys.executable, "-B", str(raiz / "scripts/testar-fundacao-autorizacao.py")],
                                   cwd=raiz, env={"PATH": "/usr/bin:/bin", "PYTHONDONTWRITEBYTECODE": "1"},
                                   text=True, capture_output=True, timeout=120)
        self.assertEqual(resultado.returncode, 0, resultado.stdout + resultado.stderr)
        print(resultado.stdout)
