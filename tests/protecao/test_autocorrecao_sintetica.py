"""Ponte da Etapa C para a única descoberta já autorizada do Guardião."""
from pathlib import Path
import subprocess
import sys
import unittest


class AutocorrecaoProtegida(unittest.TestCase):
    def test_laboratorio_sintetico_pelo_executor(self):
        raiz = Path(__file__).resolve().parents[2]
        r = subprocess.run([sys.executable, "-B", str(raiz / "scripts/testar-autocorrecao-sintetica.py")],
            cwd=raiz, env={"PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "PYTHONDONTWRITEBYTECODE": "1"},
            capture_output=True, text=True, timeout=120)
        print(r.stdout + r.stderr)
        self.assertEqual(r.returncode, 0, "laboratório sintético não aprovado")
