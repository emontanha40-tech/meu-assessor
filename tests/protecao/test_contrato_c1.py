"""Ponte fixa: todos os casos C.1 usam fontes e contextos fictícios."""
from pathlib import Path
import subprocess
import sys
import unittest


class ContratoC1Protegido(unittest.TestCase):
    def test_contrato_c1_somente_sintetico(self):
        raiz = Path(__file__).resolve().parents[2]
        r = subprocess.run([sys.executable, "-B", str(raiz / "scripts/testar-c1-isolado.py")],
            cwd=raiz, env={"PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "PYTHONDONTWRITEBYTECODE": "1"},
            capture_output=True, text=True, timeout=120)
        print(r.stdout + r.stderr)
        self.assertEqual(r.returncode, 0, "contrato C.1 sintético não aprovado")
