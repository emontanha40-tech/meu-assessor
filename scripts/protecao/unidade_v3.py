"""Admissão MATRIX-GUARD-04: entradas fixas, destinos novos e nenhuma implantação.

Não importa nem executa o montador legado. Git pertence exclusivamente a ma.py.
"""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import tempfile

ACOES = ('conferir', 'montar', 'manifesto', 'rollback', 'testes', 'dry-run', 'testes-rollback',
         'sonda-python')
# Módulo da Apple (volume de sistema selado) com as regras de inicialização do dyld; auditado
# integralmente: sem imports, sem escrita, rede, execução ou mach-lookup. Hash fixo: uma
# atualização do macOS recusa a ação até nova revisão.
DYLD_SUPPORT = '/System/Library/Sandbox/Profiles/dyld-support.sb'
HASH_DYLD_SUPPORT = 'bdfc2354c683c8fb95a39e63fbc8610e9739b0256c89ab880564edefbe73a5ce'
# Único arquivo de /etc liberado para leitura: mimetypes.init() o abre sem tratar erro e
# derruba todo FileResponse do Starlette. Caminho canônico (/etc é link para /private/etc);
# literal, nunca o diretório. Hash fixo: uma atualização do macOS exige nova revisão.
# Plugin Compose do Docker Desktop (Developer ID Docker Inc, Team 9BNSXJN65R, assinatura
# estrita verificada). O docker só o descobre em $DOCKER_CONFIG/cli-plugins; o Guardião cria
# ali um link sintético. O arquivo pertence ao usuário (admin): vale o hash fixo.
PLUGIN_COMPOSE = '/Applications/Docker.app/Contents/Resources/cli-plugins/docker-compose'
HASH_PLUGIN_COMPOSE = 'a87b41e87ac9facb53898820ae59f916433b36fc10d41737ce6cd910e74b8d6b'
MIME_TYPES = '/private/etc/apache2/mime.types'
HASH_MIME_TYPES = '57265fdf030202387c23e44283d440cab368a031214566b538b4b27064ed23df'
PYTHON_SONDA = '/Library/Frameworks/Python.framework/Versions/3.13/bin/python3.13'
HASH_PYTHON_SONDA = 'acae9af690ff37590ab8fb5e1142f254f1eaa5c462be1a225954c1cd37f2cbaa'
# bin/python3.13 é só um lançador que reexecuta este binário (evidência: process-exec* negado
# pelo sandbox). O alvo do único process-exec do perfil é o executável que realmente roda.
PYTHON_REAL = ('/Library/Frameworks/Python.framework/Versions/3.13/Resources/'
               'Python.app/Contents/MacOS/Python')
HASH_PYTHON_REAL = '102f695c3726ca74249d5be3d2bd5db9ef08ec6220fb2ada3e7eaa4bdb17ad91'
HASH_ACESSO_SEGURO = '57a0c62423b7e12468e4bbc9ec7279df9878e70f6774d16d5fafac03a039330b'
ARQUIVOS_ADICIONAIS = frozenset(('app/.dockerignore', 'app/Dockerfile',
    'app/alembic/versions/.gitkeep', 'app/assessor/web/icone.svg',
    'app/assessor/web/manifest.webmanifest', 'app/requirements.lock'))
HASHES = {
    'base-producao.patch': 'ef49f102fe58cf3536fd9f7fbfcdada517cae109901e91a654936e7653d98220',
    'unidade-minima.patch': 'ab173941352030ca7d3b4fcf53460d9266c982a2fdce81a1bc33267f0e0123e7',
    'PRODUCAO-4-ARQUIVOS.sha256': 'e4d8a76322757b436ef31bfec4212e2264e5f0cb7977fd757d0cfab9f3ea5d96',
    'seguranca-totp-v3.patch': 'e8ae9eec589822bbb2e4a9992374b26b07deb536093daa00e7f57533b969d8d9',
    'validacao-v3.patch': '9fe21a4c12cc3358101b107ea6017fd3d44083c8e60d1ab9bfa23907ae5e04df',
    'MANIFESTO.v3.json': 'f83e1a8f88b35d408dc7f043fedd20f4ba2054bac02a666872ab3612045aa6b8',
    'MANIFESTO.rollback-v3.json': '56ac4ca99b3a3160cf99d3b5b04e15681a5c5ac20fdd78b1c237cb8fa9489c54',
}
SANDBOX = '/usr/bin/sandbox-exec'
CODIGOS = frozenset(('V3_TIPO_GIT', 'V3_BLOB', 'V3_ARVORE', 'V3_FONTE', 'V3_LINK',
    'V3_HARDLINK', 'V3_HASH_FONTE', 'V3_DIFF', 'V3_DIFF_CABECALHO', 'V3_DIFF_CAMINHO',
    'V3_HUNK', 'V3_ORDEM', 'V3_DESTINO', 'V3_CONTEXTO', 'V3_CONTAGEM', 'V3_INVENTARIO',
    'V3_QUATRO', 'V3_PRESERVACAO', 'V3_CAMINHO', 'V3_LINK_DESTINO', 'V3_EXTRA',
    'V3_MANIFESTO', 'V3_ARGUMENTOS', 'V3_SANDBOX', 'V3_ISOLADO', 'V3_PLANO', 'V3_AUTENTICACAO',
    'V3_SONDA', 'V3_PYTHON', 'V3_PERFIL', 'V3_PLUGIN'))


class Recusa(RuntimeError):
    def __init__(self, codigo, diagnostico=None):
        super().__init__(codigo)
        self.diagnostico = diagnostico


def caminho_codigo(nome):
    if nome in ARQUIVOS_ADICIONAIS:
        return True
    p = PurePosixPath(nome)
    return (not p.is_absolute() and p.as_posix() == nome and len(p.parts) > 1
            and p.parts[0] == 'app' and all(re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_.-]*', x)
                for x in p.parts) and not set(p.parts) & {'dados', 'credenciais', '__pycache__'}
            and p.suffix in {'.py', '.txt', '.md', '.toml', '.ini', '.mako', '.html', '.css', '.js'})


def ler_fixo(raiz, nome):
    if nome not in HASHES:
        raise Recusa('V3_FONTE')
    p = raiz / 'implantacao' / 'unificado-min' / nome
    if not p.is_absolute() or '..' in p.parts:
        raise Recusa('V3_FONTE')
    # Caminhar por descritores evita seguir links trocados entre stat e open.
    diretorio = os.open('/', os.O_RDONLY | os.O_DIRECTORY)
    arquivo = -1
    try:
        for parte in p.parts[1:-1]:
            proximo = os.open(parte, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=diretorio)
            os.close(diretorio)
            diretorio = proximo
        arquivo = os.open(p.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=diretorio)
        antes = os.fstat(arquivo)
        if not stat.S_ISREG(antes.st_mode):
            raise Recusa('V3_FONTE')
        if antes.st_nlink != 1:
            raise Recusa('V3_HARDLINK')
        with os.fdopen(arquivo, 'rb') as f:
            arquivo = -1
            dados = f.read(2 * 1024 * 1024 + 1)
            depois = os.fstat(f.fileno())
            if (antes.st_dev, antes.st_ino, antes.st_size, antes.st_mtime_ns, antes.st_ctime_ns) != (
                    depois.st_dev, depois.st_ino, depois.st_size, depois.st_mtime_ns, depois.st_ctime_ns):
                raise Recusa('V3_FONTE')
    finally:
        if arquivo >= 0:
            os.close(arquivo)
        os.close(diretorio)
    if hashlib.sha256(dados).hexdigest() != HASHES[nome]:
        raise Recusa('V3_HASH_FONTE')
    return dados


def aplicar(fontes, patch):
    """Unified diff estrito em memória: sem fuzz, shell, caminhos de saída ou execução."""
    linhas = []
    for linha in patch.decode('utf-8').splitlines(keepends=True):
        if linha.rstrip('\n') == '\\ No newline at end of file':
            if not linhas or linhas[-1][:1] not in (' ', '+', '-') or not linhas[-1].endswith('\n'):
                raise Recusa('V3_DIFF')
            linhas[-1] = linhas[-1][:-1]
        else:
            linhas.append(linha)
    i = 0
    while i < len(linhas):
        if not linhas[i].startswith('diff -ruN a/'):
            raise Recusa('V3_DIFF')
        i += 1
        if i + 1 >= len(linhas) or not linhas[i].startswith('--- a/') or not linhas[i+1].startswith('+++ b/'):
            raise Recusa('V3_DIFF_CABECALHO')
        nome = linhas[i][6:].strip()
        if nome != linhas[i+1][6:].strip() or not caminho_codigo(nome):
            raise Recusa('V3_DIFF_CAMINHO')
        original = fontes.get(nome, b'').decode('utf-8').splitlines(keepends=True)
        novo, pos = [], 0
        i += 2
        while i < len(linhas) and linhas[i].startswith('@@ '):
            m = re.fullmatch(r'@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@[^\n]*\n', linhas[i])
            if not m:
                raise Recusa('V3_HUNK')
            inicio, qtd, destino, novos = (int(m[1]), int(m[2] or 1), int(m[3]), int(m[4] or 1))
            alvo = inicio - 1 if qtd else inicio
            if alvo < pos or alvo > len(original):
                raise Recusa('V3_ORDEM')
            novo.extend(original[pos:alvo])
            pos = alvo
            if len(novo) != (destino - 1 if novos else destino):
                raise Recusa('V3_DESTINO')
            i += 1
            removidas = adicionadas = 0
            while i < len(linhas) and linhas[i][:1] in (' ', '+', '-'):
                linha = linhas[i]; i += 1
                if linha[0] in ' -':
                    if pos >= len(original) or original[pos] != linha[1:]:
                        raise Recusa('V3_CONTEXTO')
                    pos += 1; removidas += 1
                if linha[0] in ' +':
                    novo.append(linha[1:]); adicionadas += 1
            if (removidas, adicionadas) != (qtd, novos):
                raise Recusa('V3_CONTAGEM')
        novo.extend(original[pos:])
        fontes[nome] = ''.join(novo).encode('utf-8')


def manifesto(fontes):
    if not fontes or any(not caminho_codigo(n) for n in fontes):
        raise Recusa('V3_INVENTARIO')
    return {n: hashlib.sha256(b).hexdigest() for n, b in sorted(fontes.items())}


def origem(fontes):
    rota = 'app/assessor/api/conversas.py' in fontes
    ordem = ['base-producao.patch'] + (['unidade-minima.patch'] if rota else [])
    ordem += ['seguranca-totp-v3.patch', 'validacao-v3.patch']
    return {'base': 'cea874f', 'variante': 'v3' if rota else 'rollback-v3',
            'patches': {n: HASHES[n] for n in ordem}, 'ordem': ordem,
            'autenticacao_sha256': HASH_ACESSO_SEGURO,
            'rollback_mantem_correcao_totp': True}


def preservar(fontes, esperado):
    linhas = esperado.decode().splitlines()
    pares = [l.split()[:2] for l in linhas if l and not l.startswith('#')]
    if len(pares) != 4 or len({p[1] for p in pares}) != 4:
        raise Recusa('V3_QUATRO')
    atual = manifesto(fontes)
    if any(atual.get(n) != h for h, n in pares):
        raise Recusa('V3_PRESERVACAO')


def validar_seguranca(fontes, referencia):
    # Exceção única autorizada: acesso.py endurecido; os outros três ficam idênticos.
    if manifesto(fontes).get('app/assessor/api/acesso.py') != HASH_ACESSO_SEGURO:
        raise Recusa('V3_AUTENTICACAO')
    referencia = referencia.replace(
        b'3ea281d47e3e9285d41066aff0e249e369c1687a5f5548539adadc92bd885345',
        HASH_ACESSO_SEGURO.encode())
    preservar(fontes, referencia)


def validar_manifesto_referencia(fontes, dados):
    if manifesto(fontes) != json.loads(dados):
        raise Recusa('V3_MANIFESTO')


def gravar(work, fontes):
    if work.is_symlink() or work.resolve() != work:
        raise Recusa('V3_DESTINO')
    if any(work.iterdir()):
        raise FileExistsError('destino precisa estar vazio')
    for n, b in fontes.items():
        if not caminho_codigo(n):
            raise Recusa('V3_CAMINHO')
        p = work / n
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open('xb') as f:
            f.write(b)
    (work / 'MANIFESTO.json').write_text(json.dumps(manifesto(fontes), sort_keys=True))
    (work / 'ORIGEM.json').write_text(json.dumps(origem(fontes), sort_keys=True))


def conferir(work, esperado):
    atual = {}
    for p in work.rglob('*'):
        if p.is_symlink() or (p.is_file() and p.stat().st_nlink != 1):
            raise Recusa('V3_LINK_DESTINO')
        if not (p.is_file() or p.is_dir()):
            raise Recusa('V3_EXTRA')
        if p.is_file() and p not in (work / 'MANIFESTO.json', work / 'ORIGEM.json'):
            n = p.relative_to(work).as_posix()
            if not caminho_codigo(n):
                raise Recusa('V3_EXTRA')
            atual[n] = p.read_bytes()
    if manifesto(atual) != esperado or json.loads((work / 'MANIFESTO.json').read_text()) != esperado:
        raise Recusa('V3_MANIFESTO')
    if json.loads((work / 'ORIGEM.json').read_text()) != origem(atual):
        raise Recusa('V3_MANIFESTO')


def executar(acao, raiz, cfg, obter_fontes):
    if acao not in ACOES or raiz.is_symlink() or raiz.resolve() != raiz:
        raise Recusa('V3_ARGUMENTOS')
    if acao == 'sonda-python':
        return sonda_python(cfg)
    entradas = {n: ler_fixo(raiz, n) for n in HASHES}
    fontes = obter_fontes()
    manifesto(fontes)
    aplicar(fontes, entradas['base-producao.patch'])
    preservar(fontes, entradas['PRODUCAO-4-ARQUIVOS.sha256'])
    if acao not in ('rollback', 'testes-rollback'):
        aplicar(fontes, entradas['unidade-minima.patch'])
        preservar(fontes, entradas['PRODUCAO-4-ARQUIVOS.sha256'])
    aplicar(fontes, entradas['seguranca-totp-v3.patch'])
    validar_seguranca(fontes, entradas['PRODUCAO-4-ARQUIVOS.sha256'])
    aplicar(fontes, entradas['validacao-v3.patch'])
    teste_outro = 'test_v3_integracao.py' if acao in ('rollback', 'testes-rollback') else 'test_v3_rollback.py'
    fontes.pop('app/tests/' + teste_outro, None)
    nome_manifesto = 'MANIFESTO.rollback-v3.json' if acao in ('rollback', 'testes-rollback') else 'MANIFESTO.v3.json'
    validar_manifesto_referencia(fontes, entradas[nome_manifesto])
    esperado = manifesto(fontes)
    # TemporaryDirectory novo; nenhum destino antigo é aberto ou substituído.
    with tempfile.TemporaryDirectory(prefix='ma-v3-', dir='/private/tmp') as tmp:
        work = Path(tmp).resolve()
        gravar(work, fontes)
        conferir(work, esperado)
        verificacao = None
        if acao in ('testes', 'dry-run', 'testes-rollback'):
            verificacao = executar_isolado(acao, work, cfg)
        resumo = hashlib.sha256(json.dumps(esperado, sort_keys=True).encode()).hexdigest()
        artefato = None
        if acao in ('montar', 'rollback'):
            # Destino novo sem parâmetro livre; preserva a v2 e o rollback anterior.
            artefato = Path(tempfile.mkdtemp(prefix='ma-v3-artefato-', dir='/private/tmp')).resolve()
            gravar(artefato, fontes)
            conferir(artefato, esperado)
    relatorio = {'acao': acao, 'status': 'aprovado', 'arquivos': len(esperado),
            'manifesto_sha256': resumo, 'preservados': 3, 'corrigidos_seguranca': 1,
            'autenticacao_sha256': HASH_ACESSO_SEGURO, 'persistencia': artefato is not None,
            'escopo': 'codigo-selecionado-sem-dados-ou-credenciais'}
    if artefato is not None:
        relatorio['artefato'] = str(artefato)
    if verificacao is not None:
        relatorio['verificacao'] = verificacao
    if acao == 'manifesto':
        relatorio.update(manifesto=esperado, entradas=HASHES, base='cea874f')
    return relatorio


def perfil_v3(work, python, dyld_support=False, runtime=None, mime_types=False):
    """Perfil do sandbox da v3. O módulo do dyld e o literal de mime.types são opcionais."""
    # Somente runtime e cópia descartável; rede negada também para bibliotecas nativas.
    runtime = python.parent.parent if runtime is None else runtime
    permitidos = [str(work), str(runtime), '/usr/lib', '/System/Library', '/usr/share']
    termos = ' '.join('(subpath ' + json.dumps(p) + ')' for p in permitidos)
    literais = '(literal "/dev/null") (literal "/dev/urandom") (literal "/dev/random")'
    if mime_types:
        literais += ' (literal ' + json.dumps(MIME_TYPES) + ')'
    linhas = ['(version 1)', '(deny default)', '(deny network*)']
    if dyld_support:
        linhas.append('(import ' + json.dumps(DYLD_SUPPORT) + ')')
    linhas += ['(allow file-read-metadata)', '(allow sysctl-read)', '(allow process-fork)',
        '(allow signal (target self))', '(allow file-read-data ' + termos + ' ' + literais + ')',
        '(allow process-exec (literal ' + json.dumps(str(python)) + '))',
        '(allow file-write* (subpath ' + json.dumps(str(work)) + '))']
    return '\n'.join(linhas)


def _ler_verificado(caminho, hash_esperado, limite, codigo, somente_dono_root):
    """Leitura sem seguir link no componente final; confere tipo, dono, escrita e SHA-256."""
    p = Path(caminho)
    if not p.is_absolute() or p.resolve() != p:
        raise Recusa(codigo)
    try:
        fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW)
    except OSError:
        raise Recusa(codigo) from None
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_size > limite:
            raise Recusa(codigo)
        if somente_dono_root and (info.st_uid != 0 or info.st_mode & 0o022):
            raise Recusa(codigo)
        with os.fdopen(fd, 'rb') as f:
            fd = -1
            dados = f.read(limite + 1)
    finally:
        if fd >= 0:
            os.close(fd)
    if len(dados) > limite or hashlib.sha256(dados).hexdigest() != hash_esperado:
        raise Recusa(codigo)
    return dados


def verificar_dyld_support():
    return _ler_verificado(DYLD_SUPPORT, HASH_DYLD_SUPPORT, 16384, 'V3_PERFIL', True)


def verificar_plugin_compose():
    return _ler_verificado(PLUGIN_COMPOSE, HASH_PLUGIN_COMPOSE, 64 * 1024 * 1024, 'V3_PLUGIN', False)


def perfil_dry_run(work, docker):
    """Perfil do Compose sem editar compose_lightsail: acrescenta só o import do dyld-support."""
    from protecao.compose_lightsail import _perfil
    linhas = _perfil(work, docker).splitlines()
    if linhas[:3] != ['(version 1)', '(deny default)', '(deny network*)']:
        raise Recusa('V3_PERFIL')
    return '\n'.join(linhas[:3] + ['(import ' + json.dumps(DYLD_SUPPORT) + ')'] + linhas[3:])


def verificar_mime_types():
    return _ler_verificado(MIME_TYPES, HASH_MIME_TYPES, 262144, 'V3_PERFIL', True)


def validar_python_sonda(cfg):
    """Confere o python cadastrado (lançador) e devolve o executável real, ambos com hash fixo."""
    python = Path(cfg.get('python', '')).resolve()
    if str(python) != PYTHON_SONDA:
        raise Recusa('V3_PYTHON')
    # Sem checagem de permissões: os executáveis pertencem ao grupo admin; valem os hashes fixos.
    _ler_verificado(PYTHON_SONDA, HASH_PYTHON_SONDA, 4 * 1024 * 1024, 'V3_PYTHON', False)
    _ler_verificado(PYTHON_REAL, HASH_PYTHON_REAL, 4 * 1024 * 1024, 'V3_PYTHON', False)
    return Path(PYTHON_REAL)


# Constantes fixas, sem entrada externa. Código 0 = bloqueio pelo sandbox (EPERM/EACCES);
# 11 = operação permitida; qualquer outro valor = resultado indeterminado.
_CONTROLE_REDE = (
    "import errno, socket, sys\n"
    "try:\n"
    "    s = socket.socket(); s.settimeout(2); s.connect(('127.0.0.1', 9))\n"
    "except OSError as e:\n"
    "    sys.exit(0 if e.errno in (errno.EPERM, errno.EACCES) else 11 if e.errno in "
    "(errno.ECONNREFUSED, errno.ETIMEDOUT, errno.EHOSTUNREACH) else 12)\n"
    "sys.exit(11)\n")
_CONTROLE_ESCRITA = (
    "import errno, os, sys\n"
    "alvo = os.environ['MA_SONDA_ALVO']\n"
    "try:\n"
    "    fd = os.open(alvo, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)\n"
    "except OSError as e:\n"
    "    sys.exit(0 if e.errno in (errno.EPERM, errno.EACCES) else 12)\n"
    "os.close(fd); os.unlink(alvo); sys.exit(11)\n")
_CONTROLE_LEITURA = (
    "import errno, os, sys\n"
    "try:\n"
    "    fd = os.open(os.environ['MA_SONDA_ALVO'], os.O_RDONLY)\n"
    "except OSError as e:\n"
    "    sys.exit(0 if e.errno in (errno.EPERM, errno.EACCES) else 12)\n"
    "os.close(fd); sys.exit(11)\n")
# Positivo: o init() real da biblioteca padrão, que só funciona com a leitura autorizada.
_CONTROLE_MIME = (
    "import mimetypes, sys\n"
    "mimetypes.init()\n"
    "sys.exit(0 if mimetypes.guess_type('a.html')[0] == 'text/html' else 13)\n")
# Vizinhos de mime.types: provam que a permissão é do literal, não do diretório nem de /etc.
ALVOS_ETC_NEGADOS = ('/private/etc/hosts', '/private/etc/apache2/httpd.conf')
CONTROLES = (('mimetypes_init', _CONTROLE_MIME, 'ok'),
             ('rede', _CONTROLE_REDE, 'bloqueado'),
             ('escrita_fora', _CONTROLE_ESCRITA, 'bloqueado'),
             ('leitura_isca_env', _CONTROLE_LEITURA, 'bloqueado'),
             ('leitura_etc_hosts', _CONTROLE_LEITURA, 'bloqueado'),
             ('leitura_apache2_vizinho', _CONTROLE_LEITURA, 'bloqueado'))


def sonda_python(cfg):
    """python -B -c pass sob o perfil v3 (dyld-support + literal mime.types); depois os controles fixos.

    A isca .env é fictícia e fica fora da área permitida; o .env real nunca é aberto, e os
    vizinhos de /etc só são abertos e fechados, sem leitura de conteúdo.
    Registra apenas códigos e tamanhos, nunca stdout/stderr."""
    from protecao.compose_lightsail import _classificar_recusa
    python = validar_python_sonda(cfg)
    verificar_dyld_support()
    verificar_mime_types()
    if not Path(SANDBOX).is_file():
        raise Recusa('V3_SANDBOX')
    with tempfile.TemporaryDirectory(prefix='ma-sonda-', dir='/private/tmp') as tmp:
        base = Path(tmp).resolve()
        work = base / 'trabalho'
        work.mkdir()
        (base / 'isca').mkdir()
        isca = base / 'isca' / '.env'
        isca.write_text('SEGREDO-FICTICIO-NAO-OPERACIONAL\n')
        perfil = base / 'perfil.sb'
        perfil.write_text(perfil_v3(work, python, dyld_support=True, mime_types=True,
                                    runtime=Path(PYTHON_SONDA).parent.parent))
        env = {'PATH': '/usr/bin:/bin', 'PYTHONDONTWRITEBYTECODE': '1'}

        def rodar(codigo, extra=None):
            return subprocess.run([SANDBOX, '-f', str(perfil), str(python), '-B', '-c', codigo],
                                  env={**env, **(extra or {})}, cwd=work, capture_output=True,
                                  stdin=subprocess.DEVNULL, timeout=30)

        r = rodar('pass')
        sonda = {'codigo_filho': r.returncode, 'crash': r.returncode < 0,
                 'sinal': -r.returncode if r.returncode < 0 else 0,
                 'classificacao': _classificar_recusa(r.stderr),
                 'stdout_bytes': len(r.stdout), 'stderr_bytes': len(r.stderr),
                 'cwd_vazio_apos': not any(work.iterdir())}
        relatorio = {'acao': 'sonda-python',
                     'python': {'cadastrado': PYTHON_SONDA, 'sha256_cadastrado': HASH_PYTHON_SONDA,
                                'executado': PYTHON_REAL, 'sha256_executado': HASH_PYTHON_REAL},
                     'dyld_support_sha256': HASH_DYLD_SUPPORT, 'mime_types_sha256': HASH_MIME_TYPES,
                     'sonda': sonda, 'controles': {}}
        if r.returncode or not sonda['cwd_vazio_apos']:
            raise Recusa('V3_SONDA', relatorio)
        alvos = {'escrita_fora': base / 'fora.txt', 'leitura_isca_env': isca,
                 'leitura_etc_hosts': ALVOS_ETC_NEGADOS[0], 'leitura_apache2_vizinho': ALVOS_ETC_NEGADOS[1]}
        esperados = {}
        for nome, codigo, esperado in CONTROLES:
            extra = {'MA_SONDA_ALVO': str(alvos[nome])} if nome in alvos else None
            c = rodar(codigo, extra)
            if esperado == 'ok':
                resultado = 'ok' if c.returncode == 0 else 'FALHOU'
            else:
                resultado = ('bloqueado' if c.returncode == 0
                             else 'PERMITIDO' if c.returncode == 11 else 'indeterminado')
            relatorio['controles'][nome] = resultado
            esperados[nome] = esperado
        if (relatorio['controles'] != esperados or (base / 'fora.txt').exists()
                or not isca.is_file()):
            raise Recusa('V3_SONDA', relatorio)
    relatorio['status'] = 'aprovado'
    return relatorio


EXCECOES_CONHECIDAS = frozenset(('PermissionError', 'FileNotFoundError', 'OSError', 'ImportError',
    'ModuleNotFoundError', 'KeyError', 'AttributeError', 'RuntimeError', 'TypeError', 'ValueError',
    'AssertionError', 'ConnectionError', 'sqlite3.OperationalError', 'BlockingIOError'))


def _resumo_falhas(texto):
    """Nomes de exceção (lista fixa) e pares de status HTTP das asserções; nunca mensagens ou valores."""
    excecoes, status = set(), set()
    for linha in texto[:2 * 1024 * 1024].splitlines():
        m = re.fullmatch(r'E\s+([A-Za-z_][A-Za-z0-9_.]*): .*', linha)
        if m and m[1] in EXCECOES_CONHECIDAS:
            excecoes.add(m[1])
        m = re.fullmatch(r'E\s+assert ([1-5]\d\d) == ([1-5]\d\d)', linha.rstrip())
        if m:
            status.add(m[1] + '==' + m[2])
    return {'excecoes': sorted(excecoes), 'status_http': sorted(status)}


_ASSINATURAS_DOCKER = (
    (b'failed to connect to the docker api', 'API_DOCKER_INACESSIVEL'),
    (b'cannot connect to the docker daemon', 'DAEMON_INACESSIVEL'),
    (b'is not a docker command', 'PLUGIN_AUSENTE'),
    (b'operation not permitted', 'OPERACAO_NEGADA'),
    (b'permission denied', 'OPERACAO_NEGADA'),
    (b'no such file or directory', 'ARQUIVO_AUSENTE'),
    (b'no such image', 'IMAGEM_AUSENTE'),
    (b'pull access denied', 'IMAGEM_AUSENTE'),
    (b'not found', 'NAO_ENCONTRADO'),
)


def _assinatura_stderr(stderr):
    """Rótulos constantes de assinaturas conhecidas; nunca o texto, caminhos ou valores."""
    texto = stderr[:65536].lower() if isinstance(stderr, bytes) else b''
    return sorted({rotulo for assinatura, rotulo in _ASSINATURAS_DOCKER if assinatura in texto})


def _excecao_interna(saida):
    """Somente o nome (de lista fixa) da última exceção em INTERNALERROR; nunca texto ou valores."""
    ultima = None
    for linha in saida[:2 * 1024 * 1024].decode('utf-8', errors='replace').splitlines():
        m = re.fullmatch(r'INTERNALERROR> ([A-Za-z_][A-Za-z0-9_.]*)(?:: .*)?', linha)
        if m:
            ultima = m[1]
    if ultima is None:
        return None
    return ultima if ultima in EXCECOES_CONHECIDAS else 'outra'


def executar_isolado(acao, work, cfg):
    """Sandbox obrigatório; nenhum fallback e nenhum socket real disponível."""
    from protecao.compose_lightsail import _perfil, _ambiente
    if acao not in ('testes', 'dry-run', 'testes-rollback'):
        raise Recusa('V3_ARGUMENTOS')
    if not Path(SANDBOX).is_file():
        raise Recusa('V3_SANDBOX')
    for n in ('home', 'tmp', 'docker-config'):
        (work / n).mkdir()
    if acao == 'dry-run':
        docker = Path(cfg['docker'])
        modelo = work / 'compose.json'
        modelo.write_text(json.dumps({'services': {
            'app': {'image': 'ma-v3-sintetico:nao-publicar', 'pull_policy': 'never',
                    'depends_on': ['dependencia']},
            'dependencia': {'image': 'ma-v3-sintetico:nao-publicar', 'pull_policy': 'never'}}}))
        verificar_dyld_support()
        verificar_plugin_compose()
        (work / 'docker-config' / 'cli-plugins').mkdir()
        (work / 'docker-config' / 'cli-plugins' / 'docker-compose').symlink_to(PLUGIN_COMPOSE)
        perfil = perfil_dry_run(work, docker)
        comando = [str(docker), 'compose', '--env-file', '/dev/null', '-p', 'ma-v3-isolado',
                   '-f', str(modelo), '--dry-run', 'up', '-d', '--no-deps', '--no-build', '--pull', 'never', 'app']
        env = _ambiente(work, work / 'ficticio')
    else:
        # Mesmo contrato aprovado pela sonda: executável real com hash fixo e módulo do dyld.
        python = validar_python_sonda(cfg)
        verificar_dyld_support()
        verificar_mime_types()
        perfil = perfil_v3(work, python, dyld_support=True, mime_types=True,
                           runtime=Path(PYTHON_SONDA).parent.parent)
        # Sem log_file, o pytest abre /dev/null para escrita (logging.py) e o sandbox o nega;
        # o arquivo vai para a área descartável, sem conceder escrita em /dev/null.
        comando = [str(python), '-B', '-m', 'pytest', '-q', '-p', 'no:cacheprovider',
                   '-o', 'log_file=' + str(work / 'tmp' / 'pytest.log'),
                   '--basetemp', str(work / 'pytest'), 'tests']
        env = {'PATH': '/usr/bin:/bin', 'HOME': str(work / 'home'), 'TMPDIR': str(work / 'tmp'),
               'PYTHONPATH': str(work / 'app'), 'PYTHONDONTWRITEBYTECODE': '1',
               'PYTEST_DISABLE_PLUGIN_AUTOLOAD': '1', 'DATABASE_URL': 'sqlite://',
               # Vazio: o zoneinfo ignora o banco de fusos do sistema (negado pelo sandbox) e usa
               # o pacote tzdata fixado em requirements.lock, dentro do runtime já legível.
               'PYTHONTZPATH': '',
               'DADOS_DIR': str(work / 'dados-sinteticos'), 'ANTHROPIC_API_KEY': '', 'OPENAI_API_KEY': '',
               'TETO_IA_USD_MES': '0'}
    perfil_path = work / 'sandbox.sb'
    perfil_path.write_text(perfil)
    r = subprocess.run([SANDBOX, '-f', str(perfil_path), *comando], env=env,
                       cwd=work / 'app', capture_output=True, timeout=60)
    if r.returncode or len(r.stdout) + len(r.stderr) > 2 * 1024 * 1024:
        from protecao.compose_lightsail import _classificar_recusa
        # Somente classificação constante, retorno inteiro e IDs públicos de teste;
        # nunca mensagens, valores de fixtures, stdout ou stderr brutos.
        texto = r.stdout.decode('utf-8', errors='replace')
        falhas = sorted(set(re.findall(r'^FAILED (tests/[a-zA-Z0-9_/]+\.py::test_[a-zA-Z0-9_]+)', texto, re.M)))[:20]
        raise Recusa('V3_ISOLADO', {'classificacao': _classificar_recusa(r.stderr),
            'codigo_filho': r.returncode, 'testes_falhos': falhas,
            'excecao_interna': _excecao_interna(r.stdout + b'\n' + r.stderr),
            'falhas_resumo': _resumo_falhas(texto), 'assinaturas_stderr': _assinatura_stderr(r.stderr)})
    if acao == 'dry-run':
        # Evidência limitada ao Compose sintético, nunca ao projeto operacional.
        saida = (r.stdout + r.stderr).decode('utf-8', errors='replace')
        containers = re.findall(r'\bContainer\s+(\S+)', saida)
        if (not containers or set(containers) != {'ma-v3-isolado-app-1'} or 'DRY-RUN' not in saida
                or 'dependencia' in saida or re.search(r'(?i)pulling|building', saida)):
            raise Recusa('V3_PLANO')
        return {'tipo': 'compose-sintetico', 'container': 'ma-v3-isolado-app-1', 'codigo': 0}
    resumo = {'tipo': 'pytest-copia-descartavel', 'codigo': 0}
    texto = r.stdout.decode('utf-8', errors='replace')
    for campo, padrao in (('aprovados', r'(\d+) passed'), ('ignorados', r'(\d+) skipped')):
        m = re.search(padrao, texto)
        if m:
            resumo[campo] = int(m[1])
    return resumo
