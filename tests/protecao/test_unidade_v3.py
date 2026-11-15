"""Contratos fechados: fixtures sintéticas; nenhum Docker ou banco real."""
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
import ma
from protecao import unidade_v3 as u


class UnidadeV3(unittest.TestCase):
    def test_gramatica_fechada(self):
        for acao in u.ACOES:
            for entrada in (['--ambiente', 'desenvolvimento', 'unidade-v3', acao],
                            ['--ambiente', 'testes', 'unidade-v3', acao, '/tmp/livre'],
                            ['--ambiente', 'testes', 'unidade-v3', acao, '--force']):
                with self.subTest(entrada=entrada), patch.object(ma, 'verificar') as verificar, patch('sys.stderr', io.StringIO()):
                    self.assertEqual(ma.main(entrada), 2)
                    verificar.assert_not_called()
        for acao in ('up', 'down', 'restart', 'build', 'python', 'git', 'shell', '../montar'):
            with patch.object(ma, 'verificar') as verificar, patch('sys.stderr', io.StringIO()):
                self.assertEqual(ma.main(['--ambiente', 'testes', 'unidade-v3', acao]), 2)
                verificar.assert_not_called()

    def test_despacho_e_hook(self):
        for acao in u.ACOES:
            with self.subTest(acao=acao), patch.object(ma, 'verificar', return_value=({}, 'dev/python-3.14.10')), \
                    patch.object(ma, 'hook_ativo', return_value=True), patch.object(u, 'executar', return_value={'status': 'aprovado'}) as executar, \
                    patch('sys.stdout', io.StringIO()):
                self.assertEqual(ma.main(['--ambiente', 'testes', 'unidade-v3', acao]), 0)
                self.assertIs(executar.call_args.args[3], ma.fontes_unidade_v3)
            with patch.object(ma, 'verificar', return_value=({}, 'dev/python-3.14.10')), \
                    patch.object(ma, 'hook_ativo', return_value=False), patch.object(u, 'executar') as executar, \
                    patch.object(ma, 'git', return_value='dev/python-3.14.10'), patch('sys.stderr', io.StringIO()):
                self.assertEqual(ma.main(['--ambiente', 'testes', 'unidade-v3', acao]), 2)
                executar.assert_not_called()

    def test_contexto_recusado_nao_executa(self):
        for acao in u.ACOES:
            with patch.object(ma, 'verificar', side_effect=ma.Bloqueio('contexto recusado')), \
                    patch.object(ma, 'git', return_value='dev/python-3.14.10'), patch.object(u, 'executar') as executar, \
                    patch('sys.stderr', io.StringIO()):
                self.assertEqual(ma.main(['--ambiente', 'testes', 'unidade-v3', acao]), 2)
                executar.assert_not_called()

    def test_git_fechado_e_bytes(self):
        with patch.object(ma, 'git', return_value='100644 blob abc\tapp/a.py\n100644 blob def\tapp/credenciais/x.py'), \
                patch.object(ma.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, b' x\n', b'')) as run:
            self.assertEqual(ma.fontes_unidade_v3(), {'app/a.py': b' x\n'})
            self.assertEqual(run.call_count, 1)
            self.assertEqual(run.call_args.args[0][-2:], ['show', 'cea874f:app/a.py'])
            self.assertFalse(run.call_args.kwargs.get('shell', False))
        with patch.object(ma, 'git', return_value='120000 blob abc\tapp/a.py'):
            with self.assertRaises(u.Recusa):
                ma.fontes_unidade_v3()

    def test_caminhos(self):
        self.assertTrue(u.caminho_codigo('app/assessor/api/a.py'))
        for n in ('/app/a.py', 'app/../a.py', 'app//a.py', 'app/.env', 'app/credenciais/a.py',
                  'app/dados/a.py', 'app/a;echo.py', 'app/./a.py'):
            self.assertFalse(u.caminho_codigo(n), n)

    def test_patch_estrito(self):
        p = b'diff -ruN a/app/a.py b/app/a.py\n--- a/app/a.py\n+++ b/app/a.py\n@@ -1 +1 @@\n-x\n+y\n'
        f = {'app/a.py': b'x\n'}
        u.aplicar(f, p)
        self.assertEqual(f['app/a.py'], b'y\n')
        sem_quebra = p + b'\\ No newline at end of file\n'
        f = {'app/a.py': b'x\n'}
        u.aplicar(f, sem_quebra)
        self.assertEqual(f['app/a.py'], b'y')
        for errado in (p.replace(b'app/a.py', b'app/../a.py'), p.replace(b'-x', b'-z'), p.replace(b'@@ -1 +1 @@', b'@@ -1,3 +1 @@')):
            with self.assertRaises(u.Recusa):
                u.aplicar({'app/a.py': b'x\n'}, errado)

    def test_manifesto_detecta_ausencia_extra_adulteracao_link(self):
        for defeito in ('nenhum', 'ausente', 'extra', 'alterado', 'link', 'manifesto', 'origem'):
            with tempfile.TemporaryDirectory() as tmp:
                w = Path(tmp).resolve(); fontes = {'app/a.py': b'x\n'}
                u.gravar(w, fontes)
                if defeito == 'ausente': (w / 'app/a.py').unlink()
                if defeito == 'extra': (w / 'app/b.py').write_text('extra')
                if defeito == 'alterado': (w / 'app/a.py').write_text('alterado')
                if defeito == 'link': (w / 'app/b.py').symlink_to(w / 'app/a.py')
                if defeito == 'manifesto': (w / 'MANIFESTO.json').write_text('{}')
                if defeito == 'origem': (w / 'ORIGEM.json').write_text('{}')
                if defeito == 'nenhum': u.conferir(w, u.manifesto(fontes))
                else:
                    with self.assertRaises(u.Recusa): u.conferir(w, u.manifesto(fontes))
                with self.assertRaises(FileExistsError): u.gravar(w, fontes)

    def test_fontes_hash_e_links(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = Path(tmp).resolve(); p = r / 'implantacao/unificado-min'; p.mkdir(parents=True)
            n = 'base-producao.patch'; (p / n).write_bytes(b'sintetico')
            with patch.dict(u.HASHES, {n: hashlib.sha256(b'sintetico').hexdigest()}):
                self.assertEqual(u.ler_fixo(r, n), b'sintetico')
                os.link(p / n, p / 'copia')
                with self.assertRaises(u.Recusa): u.ler_fixo(r, n)
            with self.assertRaises(u.Recusa): u.ler_fixo(r, 'livre')
            with self.assertRaises((u.Recusa, OSError)): u.ler_fixo(r, 'unidade-minima.patch')

    def test_operacoes_sinteticas(self):
        fontes = {f'app/a{i}.py': b'x\n' for i in range(4)}
        esperado = '\n'.join(h + '  ' + n for n,h in u.manifesto(fontes).items()).encode()
        for acao in (a for a in u.ACOES if a != 'sonda-python'):  # a sonda não monta fontes
            with patch.object(u, 'ler_fixo', side_effect=lambda r,n: esperado if n.endswith('sha256') else b''), \
                    patch.object(u, 'validar_seguranca'), \
                    patch.object(u, 'validar_manifesto_referencia'), \
                    patch.object(u, 'executar_isolado') as isolado:
                rel = u.executar(acao, Path('/private/tmp'), {}, lambda: dict(fontes))
                self.assertEqual(rel['status'], 'aprovado')
                self.assertEqual(rel['preservados'], 3)
                self.assertEqual(rel['corrigidos_seguranca'], 1)
                self.assertEqual(isolado.call_count, int(acao in ('testes', 'dry-run', 'testes-rollback')))
            with patch.object(u, 'ler_fixo', side_effect=u.Recusa('hash')):
                with self.assertRaises(u.Recusa): u.executar(acao, Path('/private/tmp'), {}, lambda: fontes)
        with self.assertRaises(u.Recusa): u.preservar(fontes, esperado.replace(b'app/a0.py', b'app/falta.py'))

    def test_fontes_e_destino_recusam_fifo_e_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp).resolve()
            pasta = raiz / 'implantacao/unificado-min'; pasta.mkdir(parents=True)
            fonte = pasta / 'base-producao.patch'
            fonte.symlink_to(pasta / 'inexistente')
            with self.assertRaises(OSError): u.ler_fixo(raiz, fonte.name)
            fonte.unlink()
            os.mkfifo(fonte)
            with self.assertRaises(u.Recusa): u.ler_fixo(raiz, fonte.name)
            work = raiz / 'copia'; work.mkdir()
            fontes = {'app/a.py': b'x\n'}
            u.gravar(work, fontes)
            os.mkfifo(work / 'app/extra.py')
            with self.assertRaises(u.Recusa): u.conferir(work, u.manifesto(fontes))

    def test_manifesto_referencia_detecta_mutacao(self):
        fontes = {'app/a.py': b'x\n'}
        dados = json.dumps(u.manifesto(fontes)).encode()
        u.validar_manifesto_referencia(fontes, dados)
        for modificado in ({'app/a.py':b'y\n'}, {'app/b.py':b'x\n'}):
            with self.assertRaises(u.Recusa): u.validar_manifesto_referencia(modificado, dados)

    def test_excecao_de_seguranca_nao_libera_outros_arquivos(self):
        n = 'app/assessor/api/acesso.py'
        fontes = {n:b'seguro', 'app/a.py':b'a', 'app/b.py':b'b', 'app/c.py':b'c'}
        dados = '\n'.join(h+'  '+nome for nome,h in u.manifesto(fontes).items()).encode()
        with patch.object(u, 'HASH_ACESSO_SEGURO', hashlib.sha256(b'seguro').hexdigest()):
            u.validar_seguranca(fontes, dados)
            fontes['app/a.py'] = b'adulterado'
            with self.assertRaises(u.Recusa): u.validar_seguranca(fontes, dados)
        with self.assertRaises(u.Recusa): u.validar_seguranca(fontes, dados)

    def test_perfil_v3_dyld_so_quando_pedido(self):
        w, py = Path('/private/tmp/ma-teste-w'), Path('/py/bin/python3.13')
        base, com = u.perfil_v3(w, py).splitlines(), u.perfil_v3(w, py, dyld_support=True).splitlines()
        self.assertFalse([l for l in base if 'import' in l])
        self.assertEqual([l for l in com if l not in base], ['(import "' + u.DYLD_SUPPORT + '")'])
        self.assertEqual(u.DYLD_SUPPORT, '/System/Library/Sandbox/Profiles/dyld-support.sb')
        for perfil in (base, com):
            self.assertEqual(perfil[:3], ['(version 1)', '(deny default)', '(deny network*)'])
            self.assertEqual(len([l for l in perfil if 'file-write' in l]), 1)
            self.assertEqual(len([l for l in perfil if 'process-exec' in l]), 1)
            texto = '\n'.join(perfil)
            for proibido in ('system.sb', 'bsd.sb', 'mach-lookup', 'file-map-executable', 'allow network', 'Cryptex'):
                self.assertNotIn(proibido, texto)

    def test_mime_types_somente_o_literal_autorizado(self):
        w, py = Path('/private/tmp/ma-teste-w'), Path('/py/bin/python3.13')
        sem = u.perfil_v3(w, py, dyld_support=True).splitlines()
        com = u.perfil_v3(w, py, dyld_support=True, mime_types=True).splitlines()
        self.assertEqual(u.MIME_TYPES, '/private/etc/apache2/mime.types')  # canônico, nunca /etc/...
        self.assertFalse([l for l in sem if '/etc' in l])
        diferentes = [(a, b) for a, b in zip(sem, com) if a != b]
        self.assertEqual(len(sem), len(com)); self.assertEqual(len(diferentes), 1)
        self.assertEqual(diferentes[0][1], diferentes[0][0][:-1] + ' (literal "/private/etc/apache2/mime.types"))')
        self.assertTrue(diferentes[0][1].startswith('(allow file-read-data '))
        texto = '\n'.join(com)
        self.assertEqual(texto.count('/etc'), 1)
        self.assertEqual(texto.count('/private/etc/apache2/mime.types'), 1)
        self.assertNotIn('(subpath "/private/etc', texto); self.assertNotIn('(subpath "/etc', texto)
        self.assertNotIn('(regex', texto); self.assertNotIn('(prefix', texto)
        self.assertFalse([l for l in com if 'file-write' in l and 'etc' in l])
        # o perfil padrão (sem o literal) continua sem /etc; o do Compose nem é importado aqui
        self.assertNotIn('/etc', '\n'.join(u.perfil_v3(w, py)))
        self.assertEqual(u.ALVOS_ETC_NEGADOS, ('/private/etc/hosts', '/private/etc/apache2/httpd.conf'))
        self.assertNotIn(u.MIME_TYPES, u.ALVOS_ETC_NEGADOS)

    def test_perfil_dry_run_so_acrescenta_o_import_do_dyld(self):
        from protecao.compose_lightsail import _perfil
        w, d = Path('/private/tmp/ma-teste-w'), Path('/Applications/Docker.app/Contents/Resources/bin/docker')
        base, novo = _perfil(w, d).splitlines(), u.perfil_dry_run(w, d).splitlines()
        self.assertEqual(novo[:3], base[:3]); self.assertEqual(novo[4:], base[3:])
        self.assertEqual(novo[3], '(import "' + u.DYLD_SUPPORT + '")')
        self.assertEqual(len(novo), len(base) + 1)
        with patch('protecao.compose_lightsail._perfil', return_value='(version 1)\n(allow default)'):
            with self.assertRaises(u.Recusa): u.perfil_dry_run(w, d)

    def test_plugin_compose_fixo_e_link_sintetico(self):
        self.assertEqual(u.PLUGIN_COMPOSE, '/Applications/Docker.app/Contents/Resources/cli-plugins/docker-compose')
        with tempfile.TemporaryDirectory() as tmp:
            arq = Path(tmp).resolve() / 'docker-compose'; arq.write_bytes(b'plugin')
            h = hashlib.sha256(b'plugin').hexdigest()
            with patch.object(u, 'PLUGIN_COMPOSE', str(arq)), patch.object(u, 'HASH_PLUGIN_COMPOSE', h):
                self.assertEqual(u.verificar_plugin_compose(), b'plugin')
                arq.write_bytes(b'adulterado')
                with self.assertRaises(u.Recusa) as r: u.verificar_plugin_compose()
                self.assertEqual(str(r.exception), 'V3_PLUGIN')
        py = Path(sys.executable)
        with tempfile.TemporaryDirectory() as tmp, patch.object(Path, 'is_file', return_value=True), \
                patch.object(u, 'verificar_dyld_support'), patch.object(u, 'verificar_plugin_compose') as vp, \
                patch.object(u.subprocess, 'run', return_value=subprocess.CompletedProcess(
                    [], 0, b'DRY-RUN Container ma-v3-isolado-app-1 Created', b'')) as run:
            w = Path(tmp).resolve(); (w / 'app').mkdir()
            u.executar_isolado('dry-run', w, {'docker': '/docker'})
            vp.assert_called_once_with()
            link = w / 'docker-config' / 'cli-plugins' / 'docker-compose'
            self.assertTrue(link.is_symlink()); self.assertEqual(os.readlink(link), u.PLUGIN_COMPOSE)
            self.assertIn('(import "' + u.DYLD_SUPPORT + '")', (w / 'sandbox.sb').read_text().splitlines())
            self.assertEqual(run.call_args.kwargs['env']['DOCKER_CONFIG'], str(w / 'docker-config'))
            self.assertIn('--dry-run', run.call_args.args[0])
        # plugin ou módulo adulterado: nada executa
        for alvo in ('verificar_plugin_compose', 'verificar_dyld_support'):
            with tempfile.TemporaryDirectory() as tmp, patch.object(Path, 'is_file', return_value=True), \
                    patch.object(u, 'verificar_dyld_support'), patch.object(u, 'verificar_plugin_compose'), \
                    patch.object(u, alvo, side_effect=u.Recusa('V3_PLUGIN')), patch.object(u.subprocess, 'run') as run:
                w = Path(tmp).resolve(); (w / 'app').mkdir()
                with self.assertRaises(u.Recusa): u.executar_isolado('dry-run', w, {'docker': '/docker'})
                run.assert_not_called()

    def test_mime_types_verificado_por_hash_e_dono(self):
        with tempfile.TemporaryDirectory() as tmp:
            arq = Path(tmp).resolve() / 'mime.types'; arq.write_bytes(b'text/html html\n')
            h = hashlib.sha256(b'text/html html\n').hexdigest()
            with patch.object(u, 'MIME_TYPES', str(arq)), patch.object(u, 'HASH_MIME_TYPES', h):
                if os.getuid():  # arquivo de teste não é de root: recusado mesmo com hash correto
                    with self.assertRaises(u.Recusa): u.verificar_mime_types()
                with patch.object(u, '_ler_verificado', return_value=b'x') as ler:
                    u.verificar_mime_types()
                    ler.assert_called_once_with(str(arq), h, 262144, 'V3_PERFIL', True)
            with patch.object(u, 'MIME_TYPES', str(arq)), patch.object(u, 'HASH_MIME_TYPES', '0' * 64):
                with self.assertRaises(u.Recusa): u.verificar_mime_types()
        self.assertEqual(len(u.HASH_MIME_TYPES), 64)

    def test_leitura_verificada_recusa(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp).resolve()
            arq = raiz / 'm.sb'; arq.write_bytes(b'(version 3)\n')
            h = hashlib.sha256(b'(version 3)\n').hexdigest()
            self.assertEqual(u._ler_verificado(arq, h, 100, 'V3_PERFIL', False), b'(version 3)\n')
            (raiz / 'link.sb').symlink_to(arq)
            casos = [(arq, '0' * 64, 100, False), (arq, h, 5, False), (raiz / 'link.sb', h, 100, False),
                     (raiz / 'ausente.sb', h, 100, False), (Path('relativo.sb'), h, 100, False),
                     (raiz, h, 100, False)]
            if os.getuid():
                casos.append((arq, h, 100, True))  # dono precisa ser root
            for caso in casos:
                with self.subTest(caso=str(caso[0])), self.assertRaises(u.Recusa) as r:
                    u._ler_verificado(*caso[:3], 'V3_PERFIL', caso[3])
                self.assertEqual(str(r.exception), 'V3_PERFIL')

    def test_python_da_sonda_validado(self):
        for cfg in ({}, {'python': ''}, {'python': '/usr/bin/python3'}, {'python': '/Users/outro/python3'}):
            with self.subTest(cfg=cfg), self.assertRaises(u.Recusa) as r:
                u.validar_python_sonda(cfg)
            self.assertEqual(str(r.exception), 'V3_PYTHON')
        with tempfile.TemporaryDirectory() as tmp:
            falso = Path(tmp).resolve() / 'python3.13'; falso.write_bytes(b'x')
            real = Path(tmp).resolve() / 'Python'; real.write_bytes(b'y')
            hx, hy = hashlib.sha256(b'x').hexdigest(), hashlib.sha256(b'y').hexdigest()
            with patch.object(u, 'PYTHON_SONDA', str(falso)), patch.object(u, 'PYTHON_REAL', str(real)):
                with self.assertRaises(u.Recusa): u.validar_python_sonda({'python': str(falso)})
                with patch.object(u, 'HASH_PYTHON_SONDA', hx), patch.object(u, 'HASH_PYTHON_REAL', hy):
                    self.assertEqual(u.validar_python_sonda({'python': str(falso)}), real)
                    real.write_bytes(b'adulterado')  # o executável real também precisa do hash fixo
                    with self.assertRaises(u.Recusa): u.validar_python_sonda({'python': str(falso)})
                    real.write_bytes(b'y'); falso.write_bytes(b'adulterado')
                    with self.assertRaises(u.Recusa): u.validar_python_sonda({'python': str(falso)})
        self.assertTrue(u.PYTHON_REAL.startswith(str(Path(u.PYTHON_SONDA).parent.parent) + '/'))
        self.assertNotEqual(u.PYTHON_REAL, u.PYTHON_SONDA)

    def test_controles_sao_codigo_valido_e_fixo(self):
        self.assertEqual([n for n, _, _ in u.CONTROLES],
                         ['mimetypes_init', 'rede', 'escrita_fora', 'leitura_isca_env',
                          'leitura_etc_hosts', 'leitura_apache2_vizinho'])
        self.assertEqual({n: e for n, _, e in u.CONTROLES}['mimetypes_init'], 'ok')
        self.assertEqual({e for n, _, e in u.CONTROLES if n != 'mimetypes_init'}, {'bloqueado'})
        for nome, codigo, _ in u.CONTROLES:
            compile(codigo, nome, 'exec')
            for ruim in ('subprocess', 'shell', 'os.system', 'exec(', 'eval(', '.read(', 'argv'):
                self.assertNotIn(ruim, codigo)
            self.assertIsNone(re.search(r'(?<![.\w])open\(', codigo))  # só os.open, nunca leitura de conteúdo

    def _executar_sonda(self, respostas, ao_rodar=None):
        chamadas = []
        py = Path('/py/bin/python3.13')

        def falso(argv, **kw):
            chamadas.append((argv, kw, Path(argv[2]).read_text()))
            if ao_rodar: ao_rodar(len(chamadas), argv, kw)
            return subprocess.CompletedProcess(argv, respostas[len(chamadas) - 1], b'', b'')
        with patch.object(u, 'validar_python_sonda', return_value=py), patch.object(u, 'verificar_dyld_support'), \
                patch.object(u, 'verificar_mime_types'), patch.object(u.subprocess, 'run', side_effect=falso):
            try:
                return u.sonda_python({'python': str(py)}), chamadas
            except u.Recusa as erro:
                return erro, chamadas

    def test_sonda_aprovada_com_comando_e_ambiente_fixos(self):
        relatorio, chamadas = self._executar_sonda([0] * (1 + len(u.CONTROLES)))
        self.assertEqual(relatorio['status'], 'aprovado')
        self.assertEqual(relatorio['controles'], {'mimetypes_init': 'ok', 'rede': 'bloqueado',
            'escrita_fora': 'bloqueado', 'leitura_isca_env': 'bloqueado', 'leitura_etc_hosts': 'bloqueado',
            'leitura_apache2_vizinho': 'bloqueado'})
        self.assertEqual(relatorio['mime_types_sha256'], u.HASH_MIME_TYPES)
        self.assertEqual(relatorio['sonda'], {'codigo_filho': 0, 'crash': False, 'sinal': 0,
            'classificacao': 'E06_INDETERMINADO', 'stdout_bytes': 0, 'stderr_bytes': 0, 'cwd_vazio_apos': True})
        self.assertEqual([c[0][3:] for c in chamadas],
                         [['/py/bin/python3.13', '-B', '-c', 'pass']] +
                         [['/py/bin/python3.13', '-B', '-c', cod] for _, cod, _ in u.CONTROLES])
        alvos = [c[1]['env'].get('MA_SONDA_ALVO') for c in chamadas]
        self.assertEqual(alvos[1:3], [None, None])  # mimetypes_init e rede não recebem alvo
        self.assertEqual(alvos[5:], ['/private/etc/hosts', '/private/etc/apache2/httpd.conf'])
        for _, _, perfil in chamadas:
            self.assertIn('(literal "/private/etc/apache2/mime.types")', perfil)
            self.assertEqual(perfil.count('/etc'), 1)
        runtime = str(Path(u.PYTHON_SONDA).parent.parent)
        for argv, kw, perfil in chamadas:
            self.assertEqual(argv[:2], [u.SANDBOX, '-f'])
            # um único process-exec, no executável realmente usado; leitura limitada ao runtime
            self.assertEqual([l for l in perfil.splitlines() if 'process-exec' in l],
                             ['(allow process-exec (literal "/py/bin/python3.13"))'])
            self.assertIn('(subpath "' + runtime + '")', perfil)
            self.assertNotIn('Python.app', perfil)
            self.assertIn('(import "' + u.DYLD_SUPPORT + '")', perfil.splitlines())
            self.assertIn('(deny network*)', perfil)
            self.assertTrue(set(kw['env']) <= {'PATH', 'PYTHONDONTWRITEBYTECODE', 'MA_SONDA_ALVO'})
            self.assertEqual(kw['stdin'], subprocess.DEVNULL)
            self.assertEqual(kw['timeout'], 30)
            self.assertNotIn('shell', kw)
            self.assertEqual(Path(kw['cwd']).name, 'trabalho')
            self.assertEqual(Path(argv[2]).parent, Path(kw['cwd']).parent)
        self.assertNotIn('MA_SONDA_ALVO', chamadas[0][1]['env'])

    def test_sonda_crash_interrompe_antes_dos_controles(self):
        erro, chamadas = self._executar_sonda([-6])
        self.assertIsInstance(erro, u.Recusa); self.assertEqual(str(erro), 'V3_SONDA')
        self.assertEqual(len(chamadas), 1)
        self.assertEqual({k: erro.diagnostico['sonda'][k] for k in ('codigo_filho', 'crash', 'sinal')},
                         {'codigo_filho': -6, 'crash': True, 'sinal': 6})
        self.assertEqual(erro.diagnostico['controles'], {})
        erro, chamadas = self._executar_sonda([1])
        self.assertEqual((str(erro), erro.diagnostico['sonda']['crash']), ('V3_SONDA', False))

    def test_sonda_controle_permitido_ou_indeterminado_reprova(self):
        n = 1 + len(u.CONTROLES)
        negativos = [(i + 1, nome) for i, (nome, _, esp) in enumerate(u.CONTROLES) if esp == 'bloqueado']
        self.assertEqual(len(negativos), 5)
        for retorno, esperado in ((11, 'PERMITIDO'), (1, 'indeterminado'), (-6, 'indeterminado'), (12, 'indeterminado')):
            for posicao, nome in negativos:
                with self.subTest(retorno=retorno, controle=nome):
                    respostas = [0] * n; respostas[posicao] = retorno
                    erro, chamadas = self._executar_sonda(respostas)
                    self.assertEqual(str(erro), 'V3_SONDA'); self.assertEqual(len(chamadas), n)
                    self.assertEqual(erro.diagnostico['controles'][nome], esperado)
                    self.assertEqual(list(erro.diagnostico['controles'].values()).count('bloqueado'), 4)
        # o controle positivo reprova quando mimetypes.init() não funciona (por qualquer código)
        for retorno in (1, 13, -6):
            with self.subTest(positivo=retorno):
                respostas = [0] * n; respostas[1] = retorno
                erro, chamadas = self._executar_sonda(respostas)
                self.assertEqual(str(erro), 'V3_SONDA'); self.assertEqual(len(chamadas), n)
                self.assertEqual(erro.diagnostico['controles']['mimetypes_init'], 'FALHOU')

    def test_sonda_reprova_vestigios_fora_da_area(self):
        n = 1 + len(u.CONTROLES)
        def criar_fora(_, argv, kw):
            alvo = kw['env'].get('MA_SONDA_ALVO', '')
            if alvo.endswith('fora.txt'): Path(alvo).write_text('x')  # escrita que escapou
        erro, _ = self._executar_sonda([0] * n, criar_fora)
        self.assertEqual(str(erro), 'V3_SONDA')
        def sujar_cwd(k, argv, kw):
            if k == 1: (Path(kw['cwd']) / 'sobra').write_text('x')
        erro, chamadas = self._executar_sonda([0] * n, sujar_cwd)
        self.assertEqual(str(erro), 'V3_SONDA'); self.assertEqual(len(chamadas), 1)
        self.assertFalse(erro.diagnostico['sonda']['cwd_vazio_apos'])

    def test_sonda_exige_validacoes_e_nao_toca_fontes(self):
        for alvo in ('validar_python_sonda', 'verificar_dyld_support', 'verificar_mime_types'):
            with patch.object(u, 'validar_python_sonda', return_value=Path('/py/python3.13')), \
                    patch.object(u, 'verificar_dyld_support'), patch.object(u, 'verificar_mime_types'), \
                    patch.object(u, alvo, side_effect=u.Recusa('V3_PERFIL')), \
                    patch.object(u.subprocess, 'run') as run:
                with self.assertRaises(u.Recusa): u.sonda_python({})
                run.assert_not_called()
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp).resolve()
            fontes = unittest.mock.Mock()
            with patch.object(u, 'sonda_python', return_value={'status': 'aprovado'}) as sonda, \
                    patch.object(u, 'ler_fixo') as ler:
                self.assertEqual(u.executar('sonda-python', raiz, {'python': 'x'}, fontes), {'status': 'aprovado'})
                sonda.assert_called_once_with({'python': 'x'})
                ler.assert_not_called(); fontes.assert_not_called()

    def test_excecao_interna_publica_so_nome_conhecido(self):
        saida = (b'INTERNALERROR> Traceback (most recent call last):\n'
                 b'INTERNALERROR>   File "/x/segredo.py", line 3, in f\n'
                 b'INTERNALERROR> PermissionError: [Errno 1] Operation not permitted: \'/dev/null\'\n')
        self.assertEqual(u._excecao_interna(saida), 'PermissionError')
        self.assertEqual(u._excecao_interna(b'INTERNALERROR> SenhaVazadaError: valor-secreto\n'), 'outra')
        self.assertEqual(u._excecao_interna(b'INTERNALERROR> KeyError\n'), 'KeyError')
        for sem in (b'', b'FAILED tests/a.py::test_x\n', b'  INTERNALERROR> PermissionError: x\n'):
            self.assertIsNone(u._excecao_interna(sem))
        with tempfile.TemporaryDirectory() as tmp, patch.object(u, 'validar_python_sonda', return_value=Path('/py/P')), \
                patch.object(u, 'verificar_dyld_support'), patch.object(u, 'verificar_mime_types'), \
                patch.object(u.subprocess, 'run', return_value=subprocess.CompletedProcess(
                    [], 3, b'', b"INTERNALERROR> PermissionError: [Errno 1] segredo-no-valor\n")):
            w = Path(tmp).resolve(); (w / 'app').mkdir()
            with self.assertRaises(u.Recusa) as r: u.executar_isolado('testes', w, {})
        self.assertEqual(r.exception.diagnostico, {'classificacao': 'E06_INDETERMINADO', 'codigo_filho': 3,
                                                   'testes_falhos': [], 'excecao_interna': 'PermissionError',
                                                   'falhas_resumo': {'excecoes': [], 'status_http': []},
                                                   'assinaturas_stderr': []})
        self.assertNotIn('segredo', json.dumps(r.exception.diagnostico))

    def test_assinaturas_de_stderr_sao_rotulos_constantes(self):
        bruto = (b"Cannot connect to the Docker daemon at unix:///segredo/caminho.sock. Is it running?\n"
                 b"open /private/tmp/valor-secreto: Operation not permitted\n")
        self.assertEqual(u._assinatura_stderr(bruto), ['DAEMON_INACESSIVEL', 'OPERACAO_NEGADA'])
        self.assertNotIn('segredo', json.dumps(u._assinatura_stderr(bruto)))
        api = (b"failed to connect to the docker API at unix:///segredo/d.sock; check if the path is correct "
               b"and if the daemon is running: dial unix /segredo/d.sock: connect: no such file or directory")
        self.assertEqual(u._assinatura_stderr(api), ['API_DOCKER_INACESSIVEL', 'ARQUIVO_AUSENTE'])
        self.assertEqual(u._assinatura_stderr(b"docker: 'compose' is not a docker command."), ['PLUGIN_AUSENTE'])
        self.assertEqual(u._assinatura_stderr(b'texto desconhecido'), [])
        self.assertEqual(u._assinatura_stderr(None), [])

    def test_resumo_de_falhas_so_publica_nomes_conhecidos_e_status(self):
        texto = ("E   PermissionError: [Errno 1] caminho-secreto\n"
                 "E   SenhaError: valor-secreto\n"
                 "E   assert 500 == 200\n"
                 "E    +  where 500 = <Response [500 Internal Server Error]>.status_code\n"
                 "E   assert 'segredo' in 'texto'\n"
                 "E   assert 404 == 200  \n"
                 "E   KeyError: 'valor'\n")
        resumo = u._resumo_falhas(texto)
        self.assertEqual(resumo, {'excecoes': ['KeyError', 'PermissionError'],
                                  'status_http': ['404==200', '500==200']})
        self.assertNotIn('secret', json.dumps(resumo)); self.assertNotIn('valor', json.dumps(resumo))
        self.assertEqual(u._resumo_falhas(''), {'excecoes': [], 'status_http': []})

    def test_testes_usam_o_contrato_aprovado_pela_sonda(self):
        py = Path('/py/Python.app/Python')
        for acao in ('testes', 'testes-rollback'):
            with tempfile.TemporaryDirectory() as tmp, patch.object(u, 'validar_python_sonda', return_value=py) as vp, \
                    patch.object(u, 'verificar_dyld_support') as vd, patch.object(u, 'verificar_mime_types') as vm, \
                    patch.object(u.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, b'', b'')) as run:
                w = Path(tmp).resolve(); (w / 'app').mkdir()
                u.executar_isolado(acao, w, {'python': 'x'})
                vp.assert_called_once_with({'python': 'x'}); vd.assert_called_once_with(); vm.assert_called_once_with()
                perfil = (w / 'sandbox.sb').read_text().splitlines()
                self.assertEqual(perfil, u.perfil_v3(w, py, True, Path(u.PYTHON_SONDA).parent.parent, True).splitlines())
                self.assertIn('(literal "/private/etc/apache2/mime.types")', '\n'.join(perfil))
                self.assertIn('(import "' + u.DYLD_SUPPORT + '")', perfil)
                self.assertEqual(run.call_args.args[0][3], str(py))
                comando = run.call_args.args[0][3:]
                self.assertEqual(comando[comando.index('-o') + 1], 'log_file=' + str(w / 'tmp' / 'pytest.log'))
                self.assertNotIn('/dev/null', '\n'.join(perfil).replace('(literal "/dev/null")', ''))
                self.assertFalse([l for l in perfil if 'file-write' in l and '/dev/null' in l])
                self.assertEqual(run.call_args.kwargs['env']['PYTHONTZPATH'], '')
                self.assertNotIn('timezone', '\n'.join(perfil))
        # Python não validado ou módulo adulterado: nada é executado, sem fallback.
        for alvo in ('validar_python_sonda', 'verificar_dyld_support', 'verificar_mime_types'):
            with tempfile.TemporaryDirectory() as tmp, patch.object(u, 'validar_python_sonda', return_value=py), \
                    patch.object(u, 'verificar_dyld_support'), patch.object(u, 'verificar_mime_types'), \
                    patch.object(u, alvo, side_effect=u.Recusa('V3_PERFIL')), \
                    patch.object(u.subprocess, 'run') as run:
                w = Path(tmp).resolve(); (w / 'app').mkdir()
                with self.assertRaises(u.Recusa): u.executar_isolado('testes', w, {})
                run.assert_not_called()

    def test_isolamento_sem_fallback(self):
        py = Path(sys.executable)
        for acao in ('testes', 'dry-run', 'testes-rollback'):
            for retorno in (0, 1):
                with tempfile.TemporaryDirectory() as tmp, patch.object(Path, 'is_file', return_value=True), \
                        patch.object(u, 'validar_python_sonda', return_value=py), patch.object(u, 'verificar_dyld_support'), \
                        patch.object(u, 'verificar_mime_types'), patch.object(u, 'verificar_plugin_compose'), \
                        patch.object(u.subprocess, 'run', return_value=subprocess.CompletedProcess([], retorno,
                            b'DRY-RUN Container ma-v3-isolado-app-1 Created', b'')) as run:
                    w = Path(tmp).resolve(); (w / 'app').mkdir()
                    if retorno:
                        with self.assertRaises(u.Recusa): u.executar_isolado(acao, w, {'docker':'/docker','python':sys.executable})
                    else: u.executar_isolado(acao, w, {'docker':'/docker','python':sys.executable})
                    args = run.call_args.args[0]; env = run.call_args.kwargs['env']
                    self.assertEqual(args[0], u.SANDBOX)
                    self.assertIn('(deny network*)', (w / 'sandbox.sb').read_text())
                    self.assertEqual(run.call_count, 1)
                    self.assertNotIn('SSH_AUTH_SOCK', env)
                    if acao == 'dry-run':
                        self.assertIn('--dry-run', args); self.assertIn('--no-deps', args)
                        self.assertTrue(env['DOCKER_HOST'].endswith('/daemon-inexistente.sock'))
            with patch.object(Path, 'is_file', return_value=False), patch.object(u.subprocess, 'run') as run:
                with self.assertRaises(u.Recusa): u.executar_isolado(acao, Path('/private/tmp'), {})
                run.assert_not_called()
        for saida in (b'DRY-RUN Container ma-v3-isolado-app-1 Created Container outro Created',
                      b'DRY-RUN Container ma-v3-isolado-app-1 Created dependencia', b'sucesso sem plano'):
            with tempfile.TemporaryDirectory() as tmp, patch.object(Path, 'is_file', return_value=True), \
                    patch.object(u.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, saida, b'')):
                w = Path(tmp).resolve(); (w / 'app').mkdir()
                with self.assertRaises(u.Recusa): u.executar_isolado('dry-run', w, {'docker': '/docker'})


if __name__ == '__main__':
    unittest.main()
