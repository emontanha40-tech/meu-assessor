from pathlib import Path
import subprocess
import sys
import unittest


class MatrixDGProtegido(unittest.TestCase):
    def test_laboratorio_dg_pelo_executor(self):
        raiz=Path(__file__).resolve().parents[2]
        r=subprocess.run([sys.executable,"-B",str(raiz/"scripts/testar-matrix-dg.py")],cwd=raiz,
            env={"PATH":"/usr/bin:/bin:/usr/sbin:/sbin","PYTHONDONTWRITEBYTECODE":"1"},
            capture_output=True,text=True,timeout=120)
        print(r.stdout+r.stderr)
        self.assertEqual(r.returncode,0,"laboratório D–G não aprovado")
