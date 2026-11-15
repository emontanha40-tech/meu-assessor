"""Testes positivos e negativos em repositórios fictícios, sem rede ou dados pastorais."""
import io
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / 'scripts'))
import ma

spec = importlib.util.spec_from_file_location('instalar_ma', RAIZ / 'scripts/protecao/instalar.py')
instalar = importlib.util.module_from_spec(spec)
spec.loader.exec_module(instalar)


class Protecoes(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='ma-protecao-')
        self.addCleanup(self.temp.cleanup)
        self.raiz = Path(self.temp.name).resolve() / 'repositorio'
        self.raiz.mkdir()
        self.env = patch.dict(os.environ, {}, clear=True)
        self.env.start()
        self.addCleanup(self.env.stop)
        self.executar_git('init', '-b', 'dev/python-3.14.10')
        (self.raiz / '.ma').mkdir()
        (self.raiz / 'scripts/protecao').mkdir(parents=True)
        (self.raiz / 'scripts/protecao/politica.json').write_text(json.dumps({
            'ambientes_operacionais': ['desenvolvimento', 'testes']}))
        self.cfg = {'raiz': str(self.raiz), 'git_dir': str(self.raiz / '.git'),
                    'branch': 'dev/python-3.14.10'}
        self.gravar_cfg()

    def executar_git(self, *args):
        return subprocess.run(['/usr/bin/git', '-C', str(self.raiz), *args],
                              env=ma.ambiente_limpo(), capture_output=True, check=True)

    def gravar_cfg(self):
        (self.raiz / '.ma/contexto.local.json').write_text(json.dumps(self.cfg))

    def verificar(self, ambiente='testes', cwd=None):
        return ma.verificar(self.raiz, cwd or self.raiz, ambiente)

    def preparar_inventario(self):
        (self.raiz / '.gitignore').write_text('.env\ncredenciais/\n/.ma/\n*.log\n!publico.log\n')
        (self.raiz / '.env').write_text('SEGREDO_FICTICIO_NUNCA_PUBLICAR')
        (self.raiz / 'app/credenciais').mkdir(parents=True)
        (self.raiz / 'app/credenciais/google_oauth_client.json').write_text('SEGREDO_FICTICIO_NUNCA_PUBLICAR')
        (self.raiz / 'rastreado.py').write_text('pass')
        for nome in ('Pessoa Confidencial\n--output=destino.txt', 'publico.log', 'privado.log',
                     'config.backup', '-opcao', 'nome-acentuado-ç.txt'):
            (self.raiz / nome).write_text('CONTEUDO_FICTICIO_NUNCA_PUBLICAR')
        self.executar_git('add', '--', '.gitignore', 'rastreado.py')
        self.executar_git('add', '-f', '--', '.env')
        hook = self.raiz / '.git/hooks/pre-push'
        instalar.criar_exclusivo(hook, instalar.HOOK, 0o700)
        return dict(self.cfg, hook=str(hook), hook_conteudo=instalar.HOOK)

    def snapshot_ficticio(self):
        return {str(p.relative_to(self.raiz)): (p.read_bytes(), p.stat().st_mode)
                for p in self.raiz.rglob('*') if p.is_file() and not p.is_symlink()}

    def test_inventario_e_exclusoes_privados_sem_modificacao(self):
        cfg = self.preparar_inventario()
        antes = self.snapshot_ficticio()
        for acao in ('inventario', 'exclusoes'):
            saida = io.StringIO()
            with patch.object(ma, 'RAIZ', self.raiz), patch.object(Path, 'cwd', return_value=self.raiz), \
                    patch.object(ma, 'verificar', return_value=(cfg, self.cfg['branch'])), \
                    patch('sys.stdout', saida):
                self.assertEqual(ma.main(['--ambiente', 'testes', 'git', acao]), 0)
            texto = saida.getvalue()
            for proibido in ('Pessoa', 'Confidencial', 'CONTEUDO_FICTICIO', 'SEGREDO_FICTICIO',
                             'google_oauth_client.json:', 'nome-acentuado', '--output', 'privado.log'):
                self.assertNotIn(proibido, texto)
            relatorio = json.loads(texto)
            self.assertTrue(relatorio['alvos_tecnicos']['.env']['rastreado'])
            self.assertTrue(relatorio['alvos_tecnicos']['.env']['regra_de_exclusao'])
            self.assertFalse(relatorio['alvos_tecnicos']['app/credenciais/google_oauth_client.json']['rastreado'])
            self.assertTrue(relatorio['alvos_tecnicos']['app/credenciais/google_oauth_client.json']['regra_de_exclusao'])
            self.assertEqual(relatorio['contagens']['rastreados_com_regra_de_exclusao'], 1)
            self.assertGreaterEqual(relatorio['contagens']['temporarios_nao_rastreados_nao_ignorados'], 2)
            self.assertEqual(antes, self.snapshot_ficticio())

    def preparar_backup_tecnico(self):
        backup = self.raiz / ma.BACKUP_TECNICO.decode('ascii')
        backup.parent.mkdir(exist_ok=True)
        backup.write_text('CONTEUDO_BACKUP_FICTICIO_NAO_PUBLICAR')
        return backup

    def test_backup_tecnico_presente_desprotegido(self):
        self.preparar_backup_tecnico()
        antes = self.snapshot_ficticio()
        resultado = json.loads(ma.relatorio_git_privado(self.raiz, 'exclusoes'))
        alvo = resultado['backup_tecnico']
        self.assertTrue(alvo['inventariado'])
        self.assertFalse(alvo['rastreado'])
        self.assertFalse(alvo['regra_de_exclusao'])
        self.assertTrue(alvo['nao_rastreado_nao_ignorado'])
        self.assertEqual(alvo['temporarios_desprotegidos_fora_do_alvo'], 0)
        self.assertEqual(antes, self.snapshot_ficticio())

    def test_backup_tecnico_ignorado(self):
        self.preparar_backup_tecnico()
        (self.raiz / '.gitignore').write_text('/' + ma.BACKUP_TECNICO.decode('ascii') + '\n')
        alvo = json.loads(ma.relatorio_git_privado(self.raiz, 'exclusoes'))['backup_tecnico']
        self.assertTrue(alvo['inventariado'])
        self.assertFalse(alvo['rastreado'])
        self.assertTrue(alvo['regra_de_exclusao'])
        self.assertFalse(alvo['nao_rastreado_nao_ignorado'])

    def test_backup_tecnico_rastreado_com_e_sem_regra(self):
        self.preparar_backup_tecnico()
        self.executar_git('add', '--', ma.BACKUP_TECNICO.decode('ascii'))
        for ignorado in (False, True):
            if ignorado:
                (self.raiz / '.gitignore').write_text('*.backup-*\n')
            alvo = json.loads(ma.relatorio_git_privado(self.raiz, 'exclusoes'))['backup_tecnico']
            self.assertTrue(alvo['inventariado'])
            self.assertTrue(alvo['rastreado'])
            self.assertEqual(alvo['regra_de_exclusao'], ignorado)
            self.assertFalse(alvo['nao_rastreado_nao_ignorado'])

    def test_backup_tecnico_ausente_com_e_sem_regra(self):
        for ignorado in (False, True):
            if ignorado:
                (self.raiz / '.gitignore').write_text('*.backup-*\n')
            alvo = json.loads(ma.relatorio_git_privado(self.raiz, 'exclusoes'))['backup_tecnico']
            self.assertFalse(alvo['inventariado'])
            self.assertFalse(alvo['rastreado'])
            self.assertEqual(alvo['regra_de_exclusao'], ignorado)
            self.assertFalse(alvo['nao_rastreado_nao_ignorado'])

    def test_backup_tecnico_residual_e_privacidade(self):
        self.preparar_backup_tecnico()
        (self.raiz / 'Pessoa Privada\narquivo.bak').write_text('DADO_PRIVADO_FICTICIO')
        (self.raiz / 'outro.log').write_text('DADO_PRIVADO_FICTICIO')
        (self.raiz / '.gitignore').write_text('*.log\n')
        antes = self.snapshot_ficticio()
        with patch.object(Path, 'open', side_effect=AssertionError('conteúdo não pode ser aberto')):
            texto = ma.relatorio_git_privado(self.raiz, 'exclusoes')
        self.assertEqual(json.loads(texto)['backup_tecnico']['temporarios_desprotegidos_fora_do_alvo'], 1)
        for privado in ('Pessoa', 'arquivo.bak', 'outro.log', 'DADO_PRIVADO', 'CONTEUDO_BACKUP'):
            self.assertNotIn(privado, texto)
        self.assertEqual(antes, self.snapshot_ficticio())
        inventario = json.loads(ma.relatorio_git_privado(self.raiz, 'inventario'))
        self.assertNotIn('backup_tecnico', inventario)
        self.assertNotIn(ma.BACKUP_TECNICO.decode('ascii'), json.dumps(inventario))

    def test_backup_tecnico_nao_aceita_caminho_adicional(self):
        for caminho in (ma.BACKUP_TECNICO.decode('ascii'), 'outro.backup', '--output=arquivo'):
            with patch('sys.stderr', io.StringIO()), patch.object(ma, 'verificar') as verificar:
                with self.assertRaises(SystemExit):
                    ma.main(['--ambiente', 'testes', 'git', 'exclusoes', caminho])
                verificar.assert_not_called()

    def test_metadados_sem_ignorados_retorno_um(self):
        resultado = json.loads(ma.relatorio_git_privado(self.raiz, 'exclusoes'))
        self.assertEqual(resultado['contagens']['nao_rastreados_ignorados'], 0)

    def test_metadados_negacao_nao_classifica_como_ignorado(self):
        (self.raiz / '.gitignore').write_text('*.log\n!publico.log\n')
        (self.raiz / 'publico.log').write_text('DADO_FICTICIO')
        resultado = json.loads(ma.relatorio_git_privado(self.raiz, 'exclusoes'))
        self.assertEqual(resultado['contagens']['nao_rastreados_ignorados'], 0)

    def test_metadados_regras_positivas_negadas_e_sem_correspondencia(self):
        for padrao, codigo, ignorado in ((b'.env', 0, True), (b'!.env', 0, False),
                                         (b'', 1, False)):
            with self.subTest(padrao=padrao):
                campos = [b'.gitignore' if padrao else b'', b'1' if padrao else b'',
                          padrao, b'.env', b'', b'', b'', ma.BACKUP_TECNICO, b'', b'', b'',
                          b'app/credenciais/google_oauth_client.json']
                resposta = b'\0'.join(campos) + b'\0'
                with patch.object(ma, '_consulta_nomes', side_effect=[
                        (0, b'.env\0'), (0, b''), (codigo, resposta)]):
                    resultado = json.loads(ma.relatorio_git_privado(self.raiz, 'exclusoes'))
                alvo = resultado['alvos_tecnicos']['.env']
                self.assertTrue(alvo['rastreado'])
                self.assertEqual(alvo['regra_de_exclusao'], ignorado)
                self.assertEqual(resultado['contagens']['rastreados_com_regra_de_exclusao'],
                                 int(ignorado))

    def test_metadados_nao_abrem_conteudo_dos_arquivos(self):
        self.preparar_inventario()
        with patch.object(Path, 'open', side_effect=AssertionError('leitura de conteúdo proibida')):
            resultado = json.loads(ma.relatorio_git_privado(self.raiz, 'inventario'))
        self.assertTrue(resultado['alvos_tecnicos']['.env']['rastreado'])

    def test_metadados_argumentos_fixos_e_ambiente_isolado(self):
        with patch.dict(os.environ, {'HOME': '/ficticio', 'OPENAI_API_KEY': 'ficticio'}), \
                patch.object(ma.subprocess, 'run') as executar:
            executar.return_value.returncode = 0
            executar.return_value.stdout = b''
            ma._consulta_nomes(self.raiz, ma.CONSULTAS_NOMES[0])
            self.assertEqual(executar.call_args.args[0],
                             ['/usr/bin/git', '-C', str(self.raiz), 'ls-files', '--cached', '-z'])
            self.assertEqual(executar.call_args.kwargs['env'], ma.ambiente_limpo())
            self.assertNotIn('shell', executar.call_args.kwargs)
            executar.reset_mock()
            for argumentos in (('add', '.'), ('ls-files', '--stage'), ('config', '--local'),
                               ('-c', 'alias.x=!comando', 'x')):
                with self.assertRaises(ma.Bloqueio):
                    ma._consulta_nomes(self.raiz, argumentos)
            executar.assert_not_called()

    def test_metadados_recusam_erro_real_sem_expor_stderr(self):
        with patch.object(ma.subprocess, 'run') as executar:
            executar.return_value.returncode = 128
            executar.return_value.stderr = b'DADO_PRIVADO_FICTICIO'
            with self.assertRaisesRegex(ma.Bloqueio, '^falha na consulta de metadados Git$'):
                ma._consulta_nomes(self.raiz, ma.CONSULTAS_NOMES[2], b'.env\0')

    def test_metadados_protocolo_invalido_e_status_inconsistente(self):
        sem_regra = b'\0'.join([b'', b'', b'', b'.env', b'', b'', b'', ma.BACKUP_TECNICO, b'', b'', b'',
                                  b'app/credenciais/google_oauth_client.json']) + b'\0'
        com_regra = b'\0'.join([b'.gitignore', b'1', b'!.env', b'.env', b'', b'', b'', ma.BACKUP_TECNICO, b'', b'', b'',
                                  b'app/credenciais/google_oauth_client.json']) + b'\0'
        for codigo, dados in ((0, sem_regra), (1, com_regra), (0, b''), (1, b'origem\0' + b'1\0.env\0.env\0'),
                              (0, b'origem\0' + b'1\0.env\0outro\0'), (0, b'sem-nul')):
            with patch.object(ma, '_consulta_nomes', side_effect=[(0, b''), (0, b''), (codigo, dados)]):
                with self.assertRaises(ma.Bloqueio):
                    ma.relatorio_git_privado(self.raiz, 'exclusoes')

    def test_metadados_exigem_contexto_e_hook(self):
        with patch.object(ma, 'RAIZ', self.raiz), patch.object(Path, 'cwd', return_value=self.raiz), \
                patch.object(ma, 'relatorio_git_privado') as consultar:
            for acao in ('inventario', 'exclusoes'):
                with patch.object(ma, 'hook_ativo', return_value=False):
                    self.assertEqual(ma.main(['--ambiente', 'testes', 'git', acao]), 2)
                with patch.dict(os.environ, {'GIT_PAGER': 'cat'}):
                    self.assertEqual(ma.main(['--ambiente', 'testes', 'git', acao]), 2)
            consultar.assert_not_called()

    def test_metadados_recusam_argumentos_extras(self):
        for acao in ('inventario', 'exclusoes'):
            for extra in ('--stage', '--output=arquivo', '../outro', '-c', 'add'):
                with patch('sys.stderr', io.StringIO()), patch.object(ma, 'verificar') as verificar:
                    with self.assertRaises(SystemExit):
                        ma.main(['--ambiente', 'testes', 'git', acao, extra])
                    verificar.assert_not_called()

    def test_contexto_correto_e_subdiretorio(self):
        self.assertEqual(self.verificar()[1], 'dev/python-3.14.10')
        self.assertEqual(self.verificar(cwd=self.raiz / 'scripts')[1], 'dev/python-3.14.10')

    def test_diretorio_externo(self):
        with self.assertRaises(ma.Bloqueio):
            self.verificar(cwd=self.raiz.parent)

    def test_repositorio_aninhado(self):
        pasta = self.raiz / 'outro'
        pasta.mkdir()
        subprocess.run(['/usr/bin/git', '-C', str(pasta), 'init', '-q'], check=True, env=ma.ambiente_limpo())
        with self.assertRaises(ma.Bloqueio):
            self.verificar(cwd=pasta)

    def test_raiz_cadastrada_divergente(self):
        self.cfg['raiz'] = str(self.raiz.parent)
        self.gravar_cfg()
        with self.assertRaises(ma.Bloqueio):
            self.verificar()

    def test_git_dir_divergente(self):
        self.cfg['git_dir'] += '-outro'
        self.gravar_cfg()
        with self.assertRaises(ma.Bloqueio):
            self.verificar()

    def test_main_e_branch_nao_autorizada(self):
        for branch in ('main', 'outra'):
            self.executar_git('symbolic-ref', 'HEAD', 'refs/heads/' + branch)
            with self.assertRaises(ma.Bloqueio):
                self.verificar()

    def test_head_destacado(self):
        self.executar_git('-c', 'user.name=Teste Ficticio', '-c', 'user.email=teste@example.invalid',
                          'commit', '--allow-empty', '-m', 'Base fictícia')
        self.executar_git('checkout', '--detach')
        with self.assertRaises(ma.Bloqueio):
            self.verificar()

    def test_ambiente_ausente_producao_homologacao(self):
        for ambiente in ('', 'producao', 'homologacao', 'qualquer'):
            with self.assertRaises(ma.Bloqueio):
                self.verificar(ambiente)

    def test_ambiente_herdado_contraditorio(self):
        os.environ['MA_AMBIENTE'] = 'producao'
        with self.assertRaises(ma.Bloqueio):
            self.verificar()

    def test_contextos_herdados_recusados(self):
        for chave in ('GIT_DIR', 'GIT_CONFIG_COUNT', 'DOCKER_HOST', 'DOCKER_CONTEXT', 'COMPOSE_PROJECT_NAME', 'COMPOSE_FILE'):
            with patch.dict(os.environ, {chave: 'ficticio'}):
                with self.assertRaises(ma.Bloqueio):
                    self.verificar()

    def test_credenciais_recusadas_na_entrada(self):
        for chave in ( 'SSH_AUTH_SOCK', 'DATABASE_URL', 'OPENAI_API_KEY', 'AWS_ACCESS_KEY_ID', 'GIT_SSH_COMMAND'):
            with patch.dict(os.environ, {chave: 'ficticio'}):
                with self.assertRaises(ma.Bloqueio):
                    self.verificar()
        with patch.dict(os.environ, {'GIT_ASKPASS': '/ficticio'}):
            self.assertEqual(self.verificar()[1], 'dev/python-3.14.10')

    def test_identidade_normal_aceita_sem_propagacao(self):
        with patch.dict(os.environ, {'HOME': '/ficticio', 'USER': 'ficticio',
                                     'LOGNAME': 'ficticio'}):
            self.assertEqual(self.verificar()[1], 'dev/python-3.14.10')
            for chave in ('HOME', 'USER', 'LOGNAME'):
                self.assertNotIn(chave, ma.ambiente_limpo())
            with patch.object(ma.subprocess, 'run') as executar:
                executar.return_value.returncode = 0
                executar.return_value.stdout = 'ficticio'
                ma.git(self.raiz, 'status', '--short')
                self.assertEqual(executar.call_args.kwargs['env'], ma.ambiente_limpo())

    def test_git_pager_continua_recusado(self):
        with patch.dict(os.environ, {'GIT_PAGER': 'cat'}):
            with self.assertRaises(ma.Bloqueio):
                self.verificar()

    def test_hook_consulta_somente_config_local_com_ambiente_minimo(self):
        herdadas = {'HOME': '/ficticio', 'USER': 'ficticio', 'LOGNAME': 'ficticio',
                    'OPENAI_API_KEY': 'ficticio', 'SSH_AUTH_SOCK': '/ficticio',
                    'GIT_CONFIG_GLOBAL': '/ficticio', 'GIT_PAGER': 'cat'}
        with patch.dict(os.environ, herdadas), patch.object(ma.subprocess, 'run') as executar:
            executar.return_value.returncode = 0
            executar.return_value.stdout = '/hook-ficticio'
            self.assertFalse(ma.hook_ativo({}))
            self.assertEqual(executar.call_args.args[0],
                             [str(ma.GIT), '-C', str(ma.RAIZ), 'config',
                              '--local', '--get', 'core.hooksPath'])
            self.assertEqual(executar.call_args.kwargs['env'], ma.ambiente_limpo())
            for chave in herdadas:
                if chave != 'GIT_CONFIG_GLOBAL':
                    self.assertNotIn(chave, executar.call_args.kwargs['env'])
            self.assertEqual(executar.call_args.kwargs['env']['GIT_CONFIG_GLOBAL'], '/dev/null')

    def test_segredos_nao_herdados(self):
        with patch.dict(os.environ, {'DATABASE_URL': 'ficticio', 'OPENAI_API_KEY': 'ficticio', 'HOME': '/nao-usar'}):
            self.assertNotIn('DATABASE_URL', ma.ambiente_limpo())
            self.assertNotIn('OPENAI_API_KEY', ma.ambiente_limpo())
            self.assertNotIn('HOME', ma.ambiente_limpo())

    def test_auxiliar_vscode_nao_bloqueia(self):
        os.environ['GIT_ASKPASS'] = '/ficticio'
        self.assertEqual(self.verificar()[1], 'dev/python-3.14.10')

    def test_hook_ausente_alterado_e_hookspath(self):
        hook = self.raiz / '.git/hooks/pre-push'
        cfg = dict(self.cfg, hook=str(hook), hook_conteudo=instalar.HOOK)
        with patch.object(ma, 'RAIZ', self.raiz):
            self.assertFalse(ma.hook_ativo(cfg))
            instalar.criar_exclusivo(hook, instalar.HOOK, 0o700)
            self.assertTrue(ma.hook_ativo(cfg))
            self.executar_git('config', '--local', 'core.hooksPath', '/outro-ficticio')
            self.assertFalse(ma.hook_ativo(cfg))
            self.executar_git('config', '--local', '--unset', 'core.hooksPath')
            hook.write_text('conteudo divergente')
            self.assertFalse(ma.hook_ativo(cfg))

    def test_contexto_ausente_ou_invalido(self):
        (self.raiz / '.ma/contexto.local.json').write_text('{')
        with self.assertRaises(ma.Bloqueio):
            self.verificar()

    def test_symlink_para_fora(self):
        link = self.raiz / 'link'
        link.symlink_to(self.raiz.parent, target_is_directory=True)
        with self.assertRaises(ma.Bloqueio):
            self.verificar(cwd=link)

    def test_git_somente_leitura_e_operacoes_negadas(self):
        with patch.object(ma, 'RAIZ', self.raiz), patch.object(Path, 'cwd', return_value=self.raiz):
            self.assertEqual(ma.main(['--ambiente', 'testes', 'git', 'status']), 0)
            for acao in ('push', 'reset', 'clean', 'merge', 'checkout'):
                self.assertEqual(ma.main(['--ambiente', 'testes', 'git', acao]), 2)

    def test_docker_e_sensiveis_sem_execucao(self):
        with patch.object(ma, 'RAIZ', self.raiz), patch.object(Path, 'cwd', return_value=self.raiz):
            for acao in ('compose', 'prune', 'rm', 'volume'):
                self.assertEqual(ma.main(['--ambiente', 'testes', 'docker', acao]), 2)
            for acao in ('migrar', 'excluir', 'ssh', 'deploy'):
                self.assertEqual(ma.main(['--ambiente', 'testes', 'sensivel', acao]), 2)

    def test_hook_bloqueia_principais_e_permite_desenvolvimento(self):
        hook = self.raiz / '.git/hooks/pre-push'
        instalar.criar_exclusivo(hook, instalar.HOOK, 0o700)
        for destino in ('main', 'master', 'dev/python-3.14.10', 'feature/teste'):
            r = subprocess.run([str(hook), 'origin', '/destino-ficticio'],
                               input=f'HEAD 000 refs/heads/{destino} 000\n', text=True, capture_output=True)
            self.assertEqual(r.returncode, 2 if destino in ('main', 'master') else 0)
        self.assertEqual(subprocess.run([str(hook)], capture_output=True).returncode, 0)

    def test_hook_refspec_exclusao_lote_e_entrada_invalida(self):
        hook = self.raiz / '.git/hooks/pre-push'
        instalar.criar_exclusivo(hook, instalar.HOOK, 0o700)
        for dados in (
            'refs/heads/dev a refs/heads/main b\n',
            '(delete) 000 refs/heads/main b\n',
            'refs/heads/dev a refs/heads/dev b\nrefs/heads/dev a refs/heads/main b\n',
            'entrada invalida\n',
        ):
            r = subprocess.run([str(hook)], input=dados, text=True, capture_output=True)
            self.assertEqual(r.returncode, 2)

    def test_instalador_preserva_existente_e_idempotencia(self):
        arquivo = self.raiz / 'existente'
        instalar.criar_exclusivo(arquivo, 'original')
        instalar.criar_exclusivo(arquivo, 'original')
        with self.assertRaises(RuntimeError):
            instalar.criar_exclusivo(arquivo, 'substituto')
        self.assertEqual(arquivo.read_text(), 'original')

    def test_tarefas_e_configuracao_validas(self):
        tarefas = json.loads((RAIZ / '.vscode/tasks.json').read_text())['tasks']
        self.assertEqual(len(tarefas), 5)
        for tarefa in tarefas:
            self.assertEqual(tarefa['type'], 'process')
            self.assertTrue(Path(tarefa['command']).is_absolute())
            self.assertIn('--ambiente', tarefa['args'])
        json.loads((RAIZ / '.vscode/settings.json').read_text())

    def test_lancador_nao_cria_conflito_no_proprio_shell(self):
        with patch.object(ma, 'RAIZ', self.raiz), patch.object(Path, 'cwd', return_value=self.raiz):
            with patch.object(ma.subprocess, 'run') as executar:
                with patch.object(ma, 'verificar', return_value=(self.cfg, self.cfg['branch'])):
                    executar.return_value.returncode = 0
                    self.assertEqual(ma.main(['--ambiente', 'desenvolvimento', 'desenvolvimento']), 0)
                    env = executar.call_args.kwargs['env']
                    self.assertFalse(any(k.startswith('GIT_') for k in env))
                    self.assertEqual(env['MA_AMBIENTE'], 'desenvolvimento')


if __name__ == '__main__':
    unittest.main()
