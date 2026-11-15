#!/usr/bin/env python3
"""Instala identificação e hook somente neste repositório, sem substituir arquivos existentes."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / 'scripts'))
from ma import ambiente_limpo, git

HOOK_LEGADO = '#!/bin/sh\n# Meu Assessor: nenhum push autorizado nesta fase.\nprintf "%s\\n" "MA BLOQUEADO: push desabilitado, inclusive para main." >&2\nexit 2\n'
HOOK = (Path(__file__).resolve().parent / 'pre-push').read_text()


def criar_exclusivo(caminho, conteudo, modo=0o600):
    if caminho.exists() or caminho.is_symlink():
        if caminho.is_symlink() or caminho.read_text() != conteudo:
            raise RuntimeError('arquivo existente diferente; preservado: ' + str(caminho))
        return
    fd = os.open(caminho, os.O_WRONLY | os.O_CREAT | os.O_EXCL, modo)
    with os.fdopen(fd, 'w') as f:
        f.write(conteudo)


def main():
    if Path.cwd().resolve() != RAIZ:
        raise RuntimeError('execute na raiz física do projeto')
    if git(RAIZ, 'rev-parse', '--show-toplevel') != str(RAIZ):
        raise RuntimeError('repositório incompatível')
    branch = git(RAIZ, 'symbolic-ref', '--short', 'HEAD')
    if branch != 'dev/python-3.14.10':
        raise RuntimeError('instalação autorizada somente na branch dev/python-3.14.10')
    # Consulta a configuração efetiva, incluindo hooksPath global, sem alterá-la.
    env = dict(os.environ)
    for k in list(env):
        if k.startswith('GIT_'):
            del env[k]
    r = subprocess.run(['/usr/bin/git', '-C', str(RAIZ), 'config', '--get', 'core.hooksPath'],
                       env=env, capture_output=True, text=True)
    if r.returncode not in (0, 1) or r.stdout.strip():
        raise RuntimeError('hooksPath existente: integração exige revisão; nenhuma alteração realizada')
    git_dir = Path(git(RAIZ, 'rev-parse', '--absolute-git-dir'))
    hook = git_dir / 'hooks/pre-push'
    if hook.exists() and (hook.is_symlink() or hook.read_text() != HOOK):
        raise RuntimeError('pre-push existente preservado; composição exige revisão')
    pasta = RAIZ / '.ma'
    if pasta.is_symlink():
        raise RuntimeError('diretório de identificação não pode ser link simbólico')
    pasta.mkdir(exist_ok=True)
    (pasta / 'docker').mkdir(exist_ok=True)
    cfg = {'raiz': str(RAIZ), 'git_dir': str(git_dir), 'branch': branch,
           'python': sys.executable, 'docker': shutil.which('docker'),
           'docker_socket': 'unix:///Users/Windows/.docker/run/docker.sock',
           'hook': str(hook), 'hook_conteudo': HOOK}
    if not cfg['docker']:
        raise RuntimeError('executável Docker não encontrado')
    cadastro = pasta / 'contexto.local.json'
    conteudo = json.dumps(cfg, ensure_ascii=False, indent=2) + '\n'
    anterior = None
    if cadastro.exists():
        if cadastro.is_symlink():
            raise RuntimeError('cadastro não pode ser link simbólico')
        anterior = cadastro.read_text()
        existente = json.loads(anterior)
        esperado = dict(existente, hook_conteudo=HOOK)
        if existente.get('hook_conteudo') not in (HOOK_LEGADO, HOOK) or esperado != cfg:
            raise RuntimeError('cadastro divergente preservado; atualização exige revisão')
        if anterior != conteudo:
            criar_exclusivo(pasta / 'contexto.pre-push-anterior.json', anterior)
    # Última etapa: pode exigir autorização de escrita no diretório Git.
    criar_exclusivo(hook, HOOK, 0o700)
    if not os.access(hook, os.X_OK):
        raise RuntimeError('hook existente sem execução; não foi alterado')
    if anterior is None:
        criar_exclusivo(cadastro, conteudo)
    elif anterior != conteudo:
        temporario = pasta / 'contexto.pre-push-novo.json'
        criar_exclusivo(temporario, conteudo)
        os.replace(temporario, cadastro)
    print('Identificação e pre-push instalados localmente. Nenhuma configuração global alterada.')


if __name__ == '__main__':
    try:
        main()
    except (OSError, RuntimeError) as e:
        print('INSTALAÇÃO PENDENTE: ' + str(e), file=sys.stderr)
        raise SystemExit(2)
