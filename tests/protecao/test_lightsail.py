"""Integra a suíte sintética à descoberta já permitida por ma.py, sem nova ação."""
from pathlib import Path
import subprocess
import sys
import unittest


class LightsailProtegido(unittest.TestCase):
    def test_suite_lightsail_sem_rede_ou_bancos_reais(self):
        raiz = Path(__file__).resolve().parents[2]
        resultado = subprocess.run([sys.executable, "-B", str(raiz / "scripts/testar-lightsail-local.py")],
            cwd=raiz, env={"PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "PYTHONDONTWRITEBYTECODE": "1"},
            text=True, capture_output=True, timeout=120)
        print(resultado.stdout + resultado.stderr)
        self.assertEqual(resultado.returncode, 0, "suíte Lightsail falhou; revisar resultado sintético")
