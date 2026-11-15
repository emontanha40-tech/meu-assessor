#!/usr/bin/env python3
"""Entrada local com contexto explícito e operações enumeradas; não aceita comandos arbitrários."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

RAIZ = Path(__file__).resolve().parents[1]
GIT = Path('/usr/bin/git')


class Bloqueio(RuntimeError):
    pass


def ambiente_limpo():
    """Não repassa credenciais, configuração Git/Docker ou endpoints herdados."""
    return {'PATH': '/usr/bin:/bin:/usr/sbin:/sbin', 'LANG': 'pt_BR.UTF-8',
            'PYTHONDONTWRITEBYTECODE': '1', 'GIT_CONFIG_NOSYSTEM': '1',
            'GIT_CONFIG_GLOBAL': '/dev/null', 'GIT_TERMINAL_PROMPT': '0',
            'GIT_OPTIONAL_LOCKS': '0'}


def variavel_herdada_proibida(chave):
    """Recusa contexto/credenciais na entrada; isolamento dos filhos é separado."""
    if chave in {'SSH_AUTH_SOCK', 'SSH_AGENT_PID',
                 'DATABASE_URL', 'OPENAI_API_KEY', 'WEBHOOK_TOKEN',
                 'N8N_ENCRYPTION_KEY', 'GITHUB_TOKEN', 'GITLAB_TOKEN'}:
        return True
    if chave.startswith(('DOCKER_', 'COMPOSE_')):
        return True
    if chave.startswith('GIT_'):
        return chave != 'GIT_ASKPASS'
    if chave.startswith(('AWS_', 'AZURE_', 'GOOGLE_', 'OPENAI_', 'POSTGRES_', 'PG_')):
        return True
    return any(chave.endswith(sufixo) for sufixo in ('_URL', '_URI', '_KEY', '_TOKEN',
                                                     '_SECRET', '_PASSWORD', '_SOCKET'))


def git(raiz, *args):
    r = subprocess.run([str(GIT), '-C', str(raiz), *args], env=ambiente_limpo(),
                       text=True, capture_output=True)
    if r.returncode:
        raise Bloqueio('não foi possível verificar o repositório Git')
    return r.stdout.strip()


def verificar(raiz, cwd, ambiente):
    raiz, cwd = Path(raiz).resolve(), Path(cwd).resolve()
    if (raiz / '.ma').is_symlink() or (raiz / '.ma/contexto.local.json').is_symlink():
        raise Bloqueio('identificação local não pode ser link simbólico')
    try:
        cfg = json.loads((raiz / '.ma/contexto.local.json').read_text())
        politica = json.loads((raiz / 'scripts/protecao/politica.json').read_text())
    except (OSError, ValueError):
        raise Bloqueio('identificação local ausente ou inválida; execute o instalador')
    if str(raiz) != cfg.get('raiz') or not cwd.is_relative_to(raiz):
        raise Bloqueio('diretório físico incompatível com esta instalação')
    if git(cwd, 'rev-parse', '--show-toplevel') != str(raiz):
        raise Bloqueio('outro repositório ou worktree não cadastrado')
    if git(raiz, 'rev-parse', '--absolute-git-dir') != cfg.get('git_dir'):
        raise Bloqueio('diretório Git incompatível')
    branch = git(raiz, 'symbolic-ref', '--quiet', '--short', 'HEAD')
    if branch != cfg.get('branch') or branch in ('main', 'master'):
        raise Bloqueio('branch não autorizada nesta instalação')
    if ambiente not in politica['ambientes_operacionais']:
        raise Bloqueio('ambiente não autorizado para operações locais')
    if os.environ.get('MA_AMBIENTE', ambiente) != ambiente:
        raise Bloqueio('ambiente herdado contradiz o solicitado')
    for variavel in os.environ:
        if variavel_herdada_proibida(variavel):
            raise Bloqueio('variável de contexto e credencial herdada: ' + variavel)
    return cfg, branch


def hook_ativo(cfg):
    """Confere hooksPath local em ambiente mínimo, sem hooks ou acesso remoto."""
    r = subprocess.run([str(GIT), '-C', str(RAIZ), 'config', '--local', '--get', 'core.hooksPath'],
                       env=ambiente_limpo(), text=True, capture_output=True)
    if r.returncode not in (0, 1) or r.stdout.strip():
        return False
    hook = Path(cfg['hook'])
    return (not hook.is_symlink() and hook.is_file() and os.access(hook, os.X_OK)
            and hook.read_text() == cfg['hook_conteudo'])



ALVOS_TECNICOS = (b'.env', b'app/credenciais/google_oauth_client.json')
BACKUP_TECNICO = b'.vscode/settings.json.backup-20261105-134139'
CONSULTAS_NOMES = (
    ('ls-files', '--cached', '-z'),
    ('ls-files', '--others', '-z'),
    ('check-ignore', '--no-index', '--verbose', '--non-matching', '-z', '--stdin'),
)


def _consulta_nomes(raiz, argumentos, entrada=None):
    """Consultas binárias fechadas; stderr e nomes brutos nunca são publicados."""
    if argumentos not in CONSULTAS_NOMES:
        raise Bloqueio('consulta de metadados não autorizada')
    r = subprocess.run([str(GIT), '-C', str(raiz), *argumentos],
                       env=ambiente_limpo(), input=entrada, capture_output=True)
    codigos = (0, 1) if argumentos == CONSULTAS_NOMES[2] else (0,)
    if r.returncode not in codigos:
        raise Bloqueio('falha na consulta de metadados Git')
    return r.returncode, r.stdout


def _registros_nul(dados):
    if dados and not dados.endswith(b'\0'):
        raise Bloqueio('resposta de metadados Git inválida')
    return dados[:-1].split(b'\0') if dados else []


def _caminho_inventariado(caminho):
    if (not caminho or caminho.startswith(b'/') or
            any(p in (b'', b'.', b'..') for p in caminho.split(b'/'))):
        raise Bloqueio('caminho de metadados Git inválido')
    return caminho


def relatorio_git_privado(raiz, acao):
    """Lê somente nomes e regras; retorna contagens e dois alvos técnicos fixos."""
    if acao not in ('inventario', 'exclusoes'):
        raise Bloqueio('ação de metadados não autorizada')
    rastreados = set(map(_caminho_inventariado,
                        _registros_nul(_consulta_nomes(raiz, CONSULTAS_NOMES[0])[1])))
    outros = set(map(_caminho_inventariado,
                    _registros_nul(_consulta_nomes(raiz, CONSULTAS_NOMES[1])[1])))
    alvos = set(ALVOS_TECNICOS)
    if acao == 'exclusoes':
        alvos.add(BACKUP_TECNICO)
    caminhos = sorted(rastreados | outros | alvos)
    codigo, dados = _consulta_nomes(raiz, CONSULTAS_NOMES[2],
                                    b'\0'.join(caminhos) + b'\0')
    campos = _registros_nul(dados)
    if len(campos) != 4 * len(caminhos):
        raise Bloqueio('resposta de regras Git incompleta')
    ignorados = set()
    houve_correspondencia = False
    for i, caminho in enumerate(caminhos):
        origem, linha, padrao, recebido = campos[4*i:4*i+4]
        if recebido != caminho or bool(origem) != bool(linha) or bool(origem) != bool(padrao):
            raise Bloqueio('resposta de regras Git inconsistente')
        if origem and not linha.isdigit():
            raise Bloqueio('resposta de regras Git inválida')
        houve_correspondencia = houve_correspondencia or bool(padrao)
        if padrao and not padrao.startswith(b'!'):
            ignorados.add(caminho)
    # Em modo verbose, uma regra negada também é uma correspondência reportada.
    # O padrão decide a exclusão efetiva; o status valida apenas a correspondência.
    if (codigo == 0) != houve_correspondencia:
        raise Bloqueio('código e regras de exclusão Git inconsistentes')
    existentes = rastreados | outros
    temporarios = {c for c in existentes if any(
        termo in c.rsplit(b'/', 1)[-1].lower()
        for termo in (b'.backup', b'.bak', b'.tmp', b'.log', b'~'))}
    resultado = {
        'acao': acao,
        'contagens': {
            'rastreados': len(rastreados),
            'nao_rastreados_ignorados': len(outros & ignorados),
            'nao_rastreados_nao_ignorados': len(outros - ignorados),
            'rastreados_com_regra_de_exclusao': len(rastreados & ignorados),
            'ma_rastreados': sum(c.startswith(b'.ma/') for c in rastreados),
            'ma_nao_rastreados_ignorados': sum(c.startswith(b'.ma/') for c in outros & ignorados),
            'ma_nao_rastreados_nao_ignorados': sum(c.startswith(b'.ma/') for c in outros - ignorados),
            'temporarios_rastreados': len(temporarios & rastreados),
            'temporarios_nao_rastreados_nao_ignorados': len(temporarios & (outros - ignorados)),
        },
        'alvos_tecnicos': {
            c.decode('ascii'): {'rastreado': c in rastreados,
                               'regra_de_exclusao': c in ignorados,
                               'inventariado': c in existentes}
            for c in ALVOS_TECNICOS
        },
    }
    if acao == 'exclusoes':
        resultado['backup_tecnico'] = {
            'caminho': BACKUP_TECNICO.decode('ascii'),
            'inventariado': BACKUP_TECNICO in existentes,
            'rastreado': BACKUP_TECNICO in rastreados,
            'regra_de_exclusao': BACKUP_TECNICO in ignorados,
            'nao_rastreado_nao_ignorado': BACKUP_TECNICO in (outros - ignorados),
            'temporarios_desprotegidos_fora_do_alvo': len(
                (temporarios & (outros - ignorados)) - {BACKUP_TECNICO}),
        }
    return json.dumps(resultado, ensure_ascii=True, sort_keys=True)


def admitir_contrato_sintetico(contrato):
    """Admissão interna para testes da Etapa C; não adiciona ação CLI ou raiz livre."""
    cfg, _ = verificar(RAIZ, Path.cwd(), 'testes')
    if not hook_ativo(cfg):
        raise Bloqueio('hook íntegro obrigatório para o laboratório sintético')
    from protecao.autocorrecao import conferir_contrato, digest_contrato, _emitir_para_executor
    conferir_contrato(contrato)
    if digest_contrato(contrato) != '0772d174977c76231e6d4b26d6e6c1b2b37d0069ee11f837570cac33f524d185':
        raise Bloqueio('contrato sintético divergente da revisão autorizada')
    return _emitir_para_executor()


def fontes_unidade_v3():
    """Leitura Git fechada: somente fontes da árvore fixa, nunca shell ou destino livre."""
    from protecao.unidade_v3 import caminho_codigo, Recusa
    arvore = git(RAIZ, 'ls-tree', '-r', 'cea874f', '--', 'app')
    resultado = {}
    for linha in arvore.splitlines():
        meta, nome = linha.split('\t', 1)
        if not caminho_codigo(nome):
            continue
        if meta.split()[0] != '100644':
            raise Recusa('V3_TIPO_GIT')
        # git() remove espaços; blobs precisam preservar os bytes e a quebra final.
        r = subprocess.run([str(GIT), '-C', str(RAIZ), 'show', 'cea874f:' + nome],
                           env=ambiente_limpo(), capture_output=True, timeout=30)
        if r.returncode or len(r.stdout) > 2 * 1024 * 1024:
            raise Recusa('V3_BLOB')
        resultado[nome] = r.stdout
    if not resultado:
        raise Recusa('V3_ARVORE')
    return resultado


def admitir_contrato_c1(contrato):
    """Admissão exata da cópia documental C.1; não admite fontes ou contratos livres."""
    cfg, _ = verificar(RAIZ, Path.cwd(), 'desenvolvimento')
    if not hook_ativo(cfg):
        raise Bloqueio('hook íntegro obrigatório para C.1')
    from protecao.autocorrecao import conferir_contrato_c1, digest_contrato_c1, _emitir_c1_para_executor
    conferir_contrato_c1(contrato)
    if digest_contrato_c1(contrato) != 'a27f90234bce9f13bfa6e4ddb4b721a273f70663592e91235a22f0e9c7952170':
        raise Bloqueio('contrato C.1 divergente')
    return _emitir_c1_para_executor()


def main(argv=None):
    entrada = sys.argv[1:] if argv is None else list(argv)
    if 'unidade-v3' in entrada:
        from protecao.unidade_v3 import ACOES
        if not (len(entrada) == 4 and entrada[:2] == ['--ambiente', 'testes']
                and entrada[2] == 'unidade-v3' and entrada[3] in ACOES):
            print('MA BLOQUEADO: argumentos unidade-v3 não autorizados', file=sys.stderr)
            return 2
    if 'piloto-c1' in entrada and entrada != ['--ambiente', 'desenvolvimento', 'piloto-c1']:
        print('MA BLOQUEADO: argumentos C.1 não autorizados', file=sys.stderr)
        return 2
    # A ação nova tem gramática fechada e não ecoa argumentos recusados.
    if 'validar-lightsail' in entrada and not (
            len(entrada) == 4 and entrada[0] == '--ambiente'
            and entrada[1] in ('desenvolvimento', 'testes')
            and entrada[2:] == ['docker', 'validar-lightsail']):
        from protecao.compose_lightsail import ValidacaoBloqueada
        print(json.dumps(ValidacaoBloqueada('E01_ARGUMENTOS').relatorio(), ensure_ascii=True), file=sys.stderr)
        return 2
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--ambiente', required=True)
    p.add_argument('operacao', choices=['diagnostico', 'validar', 'git', 'docker', 'testes',
                                      'desenvolvimento', 'sensivel', 'piloto-c1', 'unidade-v3'])
    p.add_argument('acao', nargs='?')
    args = p.parse_args(entrada)
    try:
        cfg, branch = verificar(RAIZ, Path.cwd(), args.ambiente)
        if args.operacao == 'unidade-v3':
            from protecao.unidade_v3 import executar, Recusa, CODIGOS
            if not hook_ativo(cfg):
                raise Bloqueio('hook íntegro obrigatório para unidade-v3')
            try:
                relatorio = executar(args.acao, RAIZ, cfg, fontes_unidade_v3)
            except (Recusa, OSError, ValueError, subprocess.SubprocessError) as erro:
                codigo = str(erro) if isinstance(erro, Recusa) and str(erro) in CODIGOS else 'V3_CONTRATO_OU_EXECUCAO'
                relatorio = {'acao': args.acao, 'status': 'bloqueado', 'codigo': codigo}
                if isinstance(erro, Recusa) and erro.diagnostico is not None:
                    relatorio['diagnostico'] = erro.diagnostico
                print(json.dumps(relatorio))
                return 2
            print(json.dumps(relatorio, sort_keys=True))
            return 0
        if args.operacao == 'piloto-c1':
            from protecao.autocorrecao import CONTRATO_C1, executar_piloto_c1, PilotoC1Recusado
            try:
                relatorio = executar_piloto_c1(admitir_contrato_c1(CONTRATO_C1))
            except PilotoC1Recusado as erro:
                print(json.dumps({'acao': 'piloto-c1', 'status': 'bloqueado', 'codigo': erro.codigo}))
                return 2
            except Exception:
                print(json.dumps({'acao': 'piloto-c1', 'status': 'bloqueado', 'codigo': 'C1_EXECUCAO'}))
                return 2
            print(json.dumps(relatorio, ensure_ascii=True, sort_keys=True))
            return 0
        if args.operacao in ('diagnostico', 'validar'):
            if args.acao:
                raise Bloqueio('argumento não permitido')
            ativo = hook_ativo(cfg)
            print(f'Meu Assessor | {Path.cwd().resolve()} | {branch} | {args.ambiente} | contexto OK')
            print('Serviços e dados reais: acesso não autorizado. Nenhum endpoint foi consultado.')
            print('Hook pre-push: ' + ('instalado' if ativo else 'PENDENTE ou alterado'))
            return 0 if ativo else 3
        if args.operacao == 'git':
            if args.acao in ('inventario', 'exclusoes'):
                if not hook_ativo(cfg):
                    raise Bloqueio('hook pre-push pendente ou alterado; metadados recusados')
                print(relatorio_git_privado(RAIZ, args.acao))
                return 0
            permitidas = {'status': ('status', '--short', '--branch'),
                          'identidade': ('rev-parse', '--show-toplevel', 'HEAD'),
                          'diff': ('diff', '--no-ext-diff', '--no-textconv'),
                          'verificar': ('diff', '--check'), 'log': ('log', '-5', '--oneline')}
            if args.acao not in permitidas:
                raise Bloqueio('Git permite somente status, diff, verificar, log, inventario e exclusoes; sem mutações')
            print(git(RAIZ, *permitidas[args.acao]))
            return 0
        if args.operacao == 'docker':
            if args.acao == 'validar-lightsail':
                from protecao.compose_lightsail import validar_lightsail, ValidacaoBloqueada
                if not hook_ativo(cfg):
                    print(json.dumps(ValidacaoBloqueada('E01_HOOK').relatorio(), ensure_ascii=True))
                    return 2
                try:
                    relatorio = validar_lightsail(RAIZ, cfg['docker'])
                except ValidacaoBloqueada as erro:
                    print(json.dumps(erro.relatorio(), ensure_ascii=True, sort_keys=True))
                    return 2
                except Exception:
                    print(json.dumps(ValidacaoBloqueada('E06_INESPERADO').relatorio(), ensure_ascii=True))
                    return 2
                print(json.dumps(relatorio, ensure_ascii=True, sort_keys=True))
                return 0 if relatorio['status'] == 'aprovado' else 2
            if args.acao != 'versao':
                raise Bloqueio('Docker permite somente versao; Compose, volumes e daemon bloqueados')
            return subprocess.run([cfg['docker'], '--version'], env=ambiente_limpo()).returncode
        if args.operacao == 'testes':
            if args.ambiente != 'testes' or args.acao not in ('protecao', 'python314', 'guard05-autenticacao', 'guard05-hi'):
                raise Bloqueio('testes exigem ambiente testes e suíte explícita')
            env = ambiente_limpo()
            if args.acao == 'protecao':
                comando = [cfg['python'], '-B', '-m', 'unittest', 'discover', '-s', str(RAIZ / 'tests/protecao'), '-v']
            elif args.acao in ('guard05-autenticacao', 'guard05-hi'):
                if not hook_ativo(cfg):
                    raise Bloqueio('hook íntegro obrigatório para regressões GUARD-05')
                roteiro = 'testar-fundacao-autorizacao.py' if args.acao == 'guard05-autenticacao' else 'testar-matrix-hi.py'
                # Roteiros revalidam o contexto: ambiente de entrada explícito,
                # sem as opções GIT_* reservadas aos subprocessos Git internos.
                env = {'PATH': '/usr/bin:/bin:/usr/sbin:/sbin', 'PYTHONDONTWRITEBYTECODE': '1'}
                comando = [cfg['python'], '-B', str(RAIZ / 'scripts' / roteiro), '--guard05']
            else:
                # O roteiro existente cria seus próprios containers; não usa Compose nem .env.
                # Docker local fixo, sem contexto remoto ou credenciais herdadas.
                if (RAIZ / '.ma/docker').is_symlink():
                    raise Bloqueio('configuração Docker isolada não pode ser link simbólico')
                env['PATH'] = str(Path(cfg['docker']).parent) + ':' + env['PATH']
                env['DOCKER_HOST'] = cfg['docker_socket']
                env['DOCKER_CONFIG'] = str(RAIZ / '.ma/docker')
                comando = [cfg['python'], '-B', str(RAIZ / 'scripts/validar-python314.py')]
            return subprocess.run(comando, cwd=RAIZ, env=env).returncode
        if args.operacao == 'desenvolvimento':
            if args.ambiente != 'desenvolvimento' or args.acao:
                raise Bloqueio('desenvolvimento exige ambiente explícito e nenhum comando adicional')
            print('Sessão de desenvolvimento sem credenciais; nenhum serviço será iniciado.', flush=True)
            # A configuração Git defensiva é aplicada nos subprocessos Git, não herdada
            # pelo shell, onde pareceria uma tentativa externa de trocar o contexto.
            env = {k: v for k, v in ambiente_limpo().items() if not k.startswith('GIT_')}
            env.update(MA_AMBIENTE='desenvolvimento', MA_RAIZ=str(RAIZ), ZDOTDIR=str(RAIZ / 'scripts/protecao/zsh'))
            return subprocess.run(['/bin/zsh', '-d', '-i'], cwd=RAIZ, env=env).returncode
        raise Bloqueio('operação sensível desabilitada: requer autorização específica fora das rotinas')
    except (Bloqueio, OSError, KeyError) as e:
        if args.operacao == 'docker' and args.acao == 'validar-lightsail':
            from protecao.compose_lightsail import ValidacaoBloqueada
            print(json.dumps(ValidacaoBloqueada('E01_CONTEXTO').relatorio(), ensure_ascii=True))
            return 2
        try:
            branch_atual = git(Path.cwd(), 'symbolic-ref', '--quiet', '--short', 'HEAD')
        except (Bloqueio, OSError):
            branch_atual = 'indefinida'
        print(f'Meu Assessor | {Path.cwd().resolve()} | branch: {branch_atual} | ambiente: {args.ambiente} | ALERTA', file=sys.stderr)
        print('MA BLOQUEADO: ' + str(e), file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
