"""Novos roteiros são fechados; controles de entrada continuam obrigatórios."""
import io
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
import ma


class RoteirosGuard05(unittest.TestCase):
    def test_roteiros_fixos_sem_parametros_livres(self):
        for acao, roteiro in (('guard05-autenticacao', 'testar-fundacao-autorizacao.py'),
                              ('guard05-hi', 'testar-matrix-hi.py')):
            with patch.object(ma, 'verificar', return_value=({'python':'/python-ficticio'}, 'dev/python-3.14.10')), \
                    patch.object(ma, 'hook_ativo', return_value=True), \
                    patch.object(ma.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0)) as run:
                self.assertEqual(ma.main(['--ambiente', 'testes', 'testes', acao]), 0)
                comando = run.call_args.args[0]
                self.assertEqual(comando, ['/python-ficticio', '-B', str(ma.RAIZ / 'scripts' / roteiro), '--guard05'])
                self.assertFalse(run.call_args.kwargs.get('shell', False))
                self.assertEqual(run.call_args.kwargs['env'], {'PATH':'/usr/bin:/bin:/usr/sbin:/sbin', 'PYTHONDONTWRITEBYTECODE':'1'})
            with patch.object(ma, 'verificar', return_value=({}, 'dev/python-3.14.10')), \
                    patch.object(ma, 'hook_ativo', return_value=False), patch.object(ma, 'git', return_value='dev/python-3.14.10'), \
                    patch.object(ma.subprocess, 'run') as run, patch('sys.stderr', io.StringIO()):
                self.assertEqual(ma.main(['--ambiente','testes','testes',acao]),2)
                run.assert_not_called()

    def test_argumento_extra_nao_e_transmitido(self):
        for acao in ('guard05-autenticacao','guard05-hi'):
            with patch.object(ma.subprocess, 'run') as run, patch('sys.stderr', io.StringIO()):
                with self.assertRaises(SystemExit) as erro:
                    ma.main(['--ambiente','testes','testes',acao,'--livre'])
                self.assertEqual(erro.exception.code,2)
                run.assert_not_called()
