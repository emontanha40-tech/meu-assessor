"""Ponte C.2: apenas laboratório sintético pelo procedimento já autorizado."""
from pathlib import Path
import subprocess
import sys
import unittest


class ContratoC2Protegido(unittest.TestCase):
    def test_journal_e_simulacao_c2(self):
        raiz = Path(__file__).resolve().parents[2]
        r = subprocess.run([sys.executable, "-B", str(raiz / "scripts/testar-c2-isolado.py")],
            cwd=raiz, env={"PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "PYTHONDONTWRITEBYTECODE": "1"},
            capture_output=True, text=True, timeout=120)
        print(r.stdout + r.stderr)
        self.assertEqual(r.returncode, 0, "simulação C.2 não aprovada")
