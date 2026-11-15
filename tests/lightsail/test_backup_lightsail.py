"""Executa cópia do shell apenas em temp, com pg_dump/pg_restore FALSOS.

Nenhum banco, Docker, rede ou conteúdo real é acessado. Não executado na implementação.
"""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "preparation/lightsail-24h/backup-postgres.sh"


class BackupTest(unittest.TestCase):
    def executar(self, falha="", argumentos=()):
        with tempfile.TemporaryDirectory(prefix="ma-backup-ficticio-") as tmp:
            base = Path(tmp).resolve()
            self.assertFalse(base.is_relative_to(ROOT.resolve()))
            destino = base / "backups"
            destino.mkdir()
            anterior = destino / "preexistente.sql"
            anterior.write_bytes(b"BACKUP-FICTICIO-PRESERVADO")
            senha = base / "passfile-falso"
            senha.write_text("FICTICIO-SEM-CREDENCIAIS")
            binario = base / "bin"
            binario.mkdir()
            dump = binario / "pg_dump"
            dump.write_text("#!" + sys.executable + "\n" +
                "import os,sys,pathlib\n" +
                "if os.environ.get('FALHA') == 'dump': print('DADO-PRIVADO-FICTICIO',file=sys.stderr);sys.exit(7)\n" +
                "p=next(a.split('=',1)[1] for a in sys.argv if a.startswith('--file='))\n" +
                "pathlib.Path(p).write_bytes(b'' if os.environ.get('FALHA') == 'vazio' else b'DUMP-FICTICIO')\n")
            restore = binario / "pg_restore"
            restore.write_text("#!" + sys.executable + "\nimport os,sys\nsys.exit(9 if os.environ.get('FALHA') == 'restore' else 0)\n")
            dump.chmod(0o700)
            restore.chmod(0o700)
            if falha == "publicacao":
                link = binario / "ln"
                link.write_text("#!/bin/sh\nexit 1\n")
                link.chmod(0o700)
            # Só a cópia de teste recebe destino temporário; produção mantém /backups fixo.
            copia = base / "backup.sh"
            copia.write_text(SCRIPT.read_text().replace("/backups", str(destino)))
            env = {"PATH": str(binario) + ":/usr/bin:/bin", "PGPASSFILE": str(senha),
                   "FALHA": falha, "PYTHONDONTWRITEBYTECODE": "1"}
            r = subprocess.run(["/bin/sh", str(copia), *argumentos], cwd=base,
                               env=env, capture_output=True, text=True, timeout=10)
            marcadores = list(destino.glob("conjunto.*/CONCLUIDO"))
            dumps = list(destino.glob("conjunto.*/*.dump"))
            self.assertEqual(anterior.read_bytes(), b"BACKUP-FICTICIO-PRESERVADO")
            for arquivo in dumps:
                self.assertEqual(arquivo.stat().st_mode & 0o777, 0o600)
            self.assertNotIn("DADO-PRIVADO-FICTICIO", r.stdout + r.stderr)
            return r.returncode, len(marcadores), len(dumps)

    def test_conjunto_completo_publicado(self):
        self.assertEqual(self.executar(), (0, 1, 3))

    def test_dump_falho_nao_publica(self):
        codigo, marcadores, dumps = self.executar("dump")
        self.assertNotEqual(codigo, 0)
        self.assertEqual((marcadores, dumps), (0, 0))

    def test_vazio_nao_publica(self):
        codigo, marcadores, _ = self.executar("vazio")
        self.assertNotEqual(codigo, 0)
        self.assertEqual(marcadores, 0)

    def test_arquivo_invalido_nao_publica(self):
        codigo, marcadores, _ = self.executar("restore")
        self.assertNotEqual(codigo, 0)
        self.assertEqual(marcadores, 0)

    def test_argumentos_arbitrarios_recusados(self):
        self.assertEqual(self.executar(argumentos=("--host=real",)), (2, 0, 0))

    def test_publicacao_falha_nao_marca_conjunto_completo(self):
        codigo, marcadores, _ = self.executar("publicacao")
        self.assertNotEqual(codigo, 0)
        self.assertEqual(marcadores, 0)
