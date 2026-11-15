"""Etapa C: laboratório sintético copy-on-write. Fontes nunca são sobrescritas.

Sem CLI, destino livre, execução de comandos, rede ou ativação em arquivos reais.
A admissão ocorre em ma.admitir_contrato_sintetico; texto/JSON não emite autoridade.
"""
from dataclasses import asdict, dataclass, field
import hashlib
import json
import os
from pathlib import Path
import secrets
import stat
import tempfile
import threading
import time


@dataclass(frozen=True)
class Contrato:
    projeto: str = "meu-assessor"
    ambiente: str = "testes"
    categoria: str = "laboratorio_baixo_risco"
    arquivos: tuple = ("documentacao/manual.md", "documentacao/mensagens.json", "relatorios/testes.json", "gerados/resumo.txt")
    condicoes: tuple = ("contexto_oficial", "hook_integro", "somente_sintetico", "fontes_intocadas", "sem_efeitos_externos")
    testes: tuple = ("escopo", "hashes", "utf8", "forma", "fontes_inalteradas", "artefatos_verificados")
    limite_arquivos: int = 4
    limite_bytes_arquivo: int = 8192
    limite_bytes_operacao: int = 32768
    limite_operacoes: int = 1
    validade_segundos: int = 120
    reversao: str = "despublicacao_logica_sem_escrita_nas_fontes"


CONTRATO_SINTETICO = Contrato()
# Digest calculado a partir do contrato fixo e conferido também pelo executor.
DIGEST_CONTRATO = "0772d174977c76231e6d4b26d6e6c1b2b37d0069ee11f837570cac33f524d185"
CATEGORIAS = {
    "documentacao": ("documentacao/manual.md",),
    "formatacao": CONTRATO_SINTETICO.arquivos,
    "diagnostico": ("documentacao/mensagens.json",),
    "relatorio": ("relatorios/testes.json",),
    "organizacao_propria": ("gerados/resumo.txt",),
}
FIXTURES = {
    "documentacao/manual.md": b"# Manual FICTICIO\r\nNota anterior preservada.\r\n\r\n",
    "documentacao/mensagens.json": b'{"mensagem":"FICTICIO: isolameto nao homologado", "etapa":"sandbox"}',
    "relatorios/testes.json": b'{"sintetico":true, "resultado":"pendente", "testes":0}',
    "gerados/resumo.txt": b"FICTICIO\r\n",
}
MENSAGENS = {
    "C_AUTORIDADE": "contrato ou autoridade sintética inválida",
    "C_EXPIRADO": "autoridade sintética expirada ou consumida",
    "C_ESCOPO": "categoria ou arquivo fora do contrato fechado",
    "C_CAMINHO": "caminho ou tipo de arquivo recusado",
    "C_CONCORRENCIA": "estado mudou; fontes preservadas",
    "C_LIMITE": "limite de alteração excedido",
    "C_FORMA": "forma sintética inválida",
    "C_GRAVACAO": "gravação própria não concluída",
    "C_VERIFICACAO": "verificação obrigatória falhou",
    "C_INTERROMPIDA": "operação interrompida com despublicação segura",
    "C_INESPERADO": "falha inesperada; nenhuma publicação mantida",
}


class CorrecaoRecusada(RuntimeError):
    def __init__(self, codigo):
        self.codigo = codigo if codigo in MENSAGENS else "C_INESPERADO"
        super().__init__(self.codigo + ": " + MENSAGENS[self.codigo])


def digest_contrato(contrato):
    if type(contrato) is not Contrato:raise CorrecaoRecusada("C_AUTORIDADE")
    return hashlib.sha256(json.dumps(asdict(contrato), sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def conferir_contrato(contrato):
    if contrato is not CONTRATO_SINTETICO or digest_contrato(contrato) != DIGEST_CONTRATO:
        raise CorrecaoRecusada("C_AUTORIDADE")


_SELO = object()


class _AutoridadeSintetica:
    def __init__(self, selo):
        if selo is not _SELO:raise CorrecaoRecusada("C_AUTORIDADE")
        self.contrato = CONTRATO_SINTETICO
        self.expira = time.monotonic() + self.contrato.validade_segundos
        self.consumida = False
        self.lock = threading.Lock()

    def __repr__(self):return "AutoridadeSintetica(opaca)"


def _emitir_para_executor():
    # Interno: não concede acesso a qualquer raiz recebida do chamador.
    return _AutoridadeSintetica(_SELO)


def _verificar_contexto():
    try:
        from ma import RAIZ, verificar, hook_ativo
        cfg, _ = verificar(RAIZ, Path.cwd(), "testes")
        if not hook_ativo(cfg):raise CorrecaoRecusada("C_AUTORIDADE")
    except Exception:
        raise CorrecaoRecusada("C_AUTORIDADE") from None


@dataclass(frozen=True)
class Estado:
    sha256: str
    identidade: tuple


@dataclass(frozen=True)
class Plano:
    operacao: str
    categoria: str
    arquivos: tuple
    estados: tuple
    evidencias: tuple
    contrato_sha256: str
    _conteudos: tuple = field(repr=False)

    def resumo(self):
        return {"operacao": self.operacao, "categoria": self.categoria, "arquivos": list(self.arquivos),
                "hashes_antes": [e.sha256 for e in self.estados], "contrato_sha256": self.contrato_sha256,
                "evidencias": list(self.evidencias), "ativacao_real": False}


def _identidade(st):
    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns, stat.S_IMODE(st.st_mode), st.st_nlink)


def _escrever_tudo(fd, dados):
    pos = 0
    while pos < len(dados):
        n = os.write(fd, dados[pos:])
        if n <= 0:raise CorrecaoRecusada("C_GRAVACAO")
        pos += n
    os.fsync(fd)


def _transformar(categoria, nome, dados):
    try:
        texto = dados.decode("utf-8")
        if nome.endswith(".json"):
            objeto = json.loads(texto)
            esperado = {"mensagem", "etapa"} if "mensagens" in nome else {"sintetico", "resultado", "testes"}
            if type(objeto) is not dict or set(objeto) != esperado:raise CorrecaoRecusada("C_FORMA")
            if "mensagens" in nome:
                if objeto["etapa"] != "sandbox" or type(objeto["mensagem"]) is not str or len(objeto["mensagem"]) > 256:
                    raise CorrecaoRecusada("C_FORMA")
                if categoria == "diagnostico":
                    objeto["mensagem"] = objeto["mensagem"].replace("isolameto nao homologado", "isolamento não homologado")
            elif (objeto["sintetico"] is not True or objeto["resultado"] != "pendente"
                  or type(objeto["testes"]) is not int or objeto["testes"] != 0):
                raise CorrecaoRecusada("C_FORMA")
            # Não inventar resultado de testes ou homologação ao formatar o relatório.
            return (json.dumps(objeto, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()
        return (texto.replace("\r\n", "\n").rstrip("\n") + "\n").encode()
    except CorrecaoRecusada:raise
    except Exception:raise CorrecaoRecusada("C_FORMA") from None


class SessaoSintetica:
    """Sem raiz configurável. Toda saída é nova; publicação é uma visão em memória.

O laboratório não remove arquivos: a limpeza dos fictícios pertence ao teste que os
criou. Isso evita apagar artefatos que outro processo tenha modificado.
"""
    def __init__(self, autoridade):
        if type(autoridade) is not _AutoridadeSintetica:raise CorrecaoRecusada("C_AUTORIDADE")
        # Revalidar também no consumidor: uma referência opaca não substitui contexto.
        _verificar_contexto()
        conferir_contrato(autoridade.contrato)
        with autoridade.lock:
            if autoridade.consumida or time.monotonic() >= autoridade.expira:raise CorrecaoRecusada("C_EXPIRADO")
            autoridade.consumida = True
        self._autoridade = autoridade
        self._fd = -1
        try:
            self._raiz = Path(tempfile.mkdtemp(prefix="ma-autocorrecao-sintetica-", dir="/private/tmp"))
            self._fd = os.open(self._raiz, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            self._ancora = os.fstat(self._fd)
        except BaseException:
            if self._fd >= 0:os.close(self._fd)
            self._fd = -1
            raise CorrecaoRecusada("C_GRAVACAO") from None
        self._lock = threading.RLock()
        self._plano = None
        self._estado = "preparada"
        self._saidas = {}
        self._memoria = []
        self._trilha = ["laboratorio_criado"]
        self._op = secrets.token_hex(16)
        try:
            for nome in ("documentacao", "relatorios", "gerados", "revisoes"):
                os.mkdir(nome, 0o700, dir_fd=self._fd)
            for nome, dados in FIXTURES.items():self._criar_novo(nome, dados)
        except BaseException:
            os.close(self._fd);self._fd = -1
            raise CorrecaoRecusada("C_GRAVACAO") from None

    @property
    def raiz_sintetica(self):return self._raiz

    def fechar(self):
        if self._fd >= 0:os.close(self._fd);self._fd = -1

    def _raiz_integra(self):
        if self._fd < 0:raise CorrecaoRecusada("C_CAMINHO")
        try:atual = os.stat(self._raiz, follow_symlinks=False)
        except OSError:raise CorrecaoRecusada("C_CAMINHO") from None
        if not stat.S_ISDIR(atual.st_mode) or (atual.st_dev, atual.st_ino) != (self._ancora.st_dev, self._ancora.st_ino):
            raise CorrecaoRecusada("C_CAMINHO")
        if time.monotonic() >= self._autoridade.expira:raise CorrecaoRecusada("C_EXPIRADO")

    def _pai(self, caminho):
        self._raiz_integra()
        partes = caminho.split("/")
        if any(p in ("", ".", "..") for p in partes):raise CorrecaoRecusada("C_CAMINHO")
        fd = os.dup(self._fd)
        try:
            for parte in partes[:-1]:
                novo = os.open(parte, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
                os.close(fd);fd = novo
            return fd, partes[-1]
        except BaseException:
            os.close(fd);raise CorrecaoRecusada("C_CAMINHO") from None

    def _ler(self, caminho):
        pai, nome = self._pai(caminho)
        fd = -1
        try:
            fd = os.open(nome, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=pai)
            st = os.fstat(fd)
            if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:raise CorrecaoRecusada("C_CAMINHO")
            if st.st_size > CONTRATO_SINTETICO.limite_bytes_arquivo:raise CorrecaoRecusada("C_LIMITE")
            dados = bytearray()
            while len(dados) <= CONTRATO_SINTETICO.limite_bytes_arquivo:
                bloco = os.read(fd, 8193 - len(dados))
                if not bloco:break
                dados.extend(bloco)
            if len(dados) > CONTRATO_SINTETICO.limite_bytes_arquivo:raise CorrecaoRecusada("C_LIMITE")
            if _identidade(st) != _identidade(os.fstat(fd)):raise CorrecaoRecusada("C_CONCORRENCIA")
            return bytes(dados), Estado(hashlib.sha256(dados).hexdigest(), _identidade(st))
        except CorrecaoRecusada:raise
        except Exception:raise CorrecaoRecusada("C_CAMINHO") from None
        finally:
            if fd >= 0:os.close(fd)
            os.close(pai)

    def _criar_novo(self, caminho, dados):
        pai, nome = self._pai(caminho)
        fd = -1
        try:
            fd = os.open(nome, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=pai)
            _escrever_tudo(fd, dados)
        except OSError:
            raise CorrecaoRecusada("C_GRAVACAO") from None
        finally:
            if fd >= 0:os.close(fd)
            os.close(pai)

    def _validar_plano(self, plano):
        _verificar_contexto()
        conferir_contrato(self._autoridade.contrato)
        if plano is not self._plano or self._estado != "planejada":raise CorrecaoRecusada("C_AUTORIDADE")
        self._raiz_integra()
        for nome, esperado in zip(plano.arquivos, plano.estados):
            if self._ler(nome)[1] != esperado:raise CorrecaoRecusada("C_CONCORRENCIA")

    def planejar(self, categoria, arquivos):
        with self._lock:
            if self._estado != "preparada":raise CorrecaoRecusada("C_EXPIRADO")
            if (type(categoria) is not str or categoria not in CATEGORIAS or type(arquivos) is not tuple
                or not arquivos or len(arquivos) > CONTRATO_SINTETICO.limite_arquivos
                or any(type(n) is not str or n not in CATEGORIAS[categoria] for n in arquivos)
                or len(set(arquivos)) != len(arquivos)):
                raise CorrecaoRecusada("C_ESCOPO")
            estados=[];conteudos=[]
            for nome in arquivos:
                dados, estado = self._ler(nome);estados.append(estado);conteudos.append(dados)
            if sum(map(len, conteudos)) > CONTRATO_SINTETICO.limite_bytes_operacao:raise CorrecaoRecusada("C_LIMITE")
            self._plano = Plano(self._op, categoria, arquivos, tuple(estados),
                ("fixture_propria", "estado_anterior_capturado"), DIGEST_CONTRATO, tuple(conteudos))
            self._estado = "planejada";self._trilha.append("plano_criado")
            return self._plano

    def _verificar_resultados(self, plano, saidas):
        for nome, (caminho, esperado) in saidas.items():
            dados, observado = self._ler(caminho)
            if observado != esperado or dados != _transformar(plano.categoria, nome, plano._conteudos[plano.arquivos.index(nome)]):
                raise CorrecaoRecusada("C_VERIFICACAO")
        self._validar_plano(plano)

    def aplicar(self, plano):
        with self._lock:
            # Uma repetição não deve despublicar uma operação anterior concluída.
            if plano is not self._plano or self._estado != "planejada":
                raise CorrecaoRecusada("C_AUTORIDADE")
            try:
                self._validar_plano(plano)
                novos = {n: _transformar(plano.categoria, n, d) for n, d in zip(plano.arquivos, plano._conteudos)}
                if sum(map(len, novos.values())) > CONTRATO_SINTETICO.limite_bytes_operacao:raise CorrecaoRecusada("C_LIMITE")
                if any(len(d) > CONTRATO_SINTETICO.limite_bytes_arquivo for d in novos.values()):raise CorrecaoRecusada("C_LIMITE")
                revisoes = os.open("revisoes", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=self._fd)
                try:
                    try:os.mkdir(self._op, 0o700, dir_fd=revisoes)
                    except FileExistsError:raise CorrecaoRecusada("C_CONCORRENCIA") from None
                finally:os.close(revisoes)
                saidas = {}
                for nome, dados in novos.items():
                    self._validar_plano(plano)
                    caminho = "revisoes/" + self._op + "/" + nome.replace("/", "__")
                    self._criar_novo(caminho, dados)
                    saidas[nome] = (caminho, self._ler(caminho)[1])
                self._verificar_resultados(plano, saidas)
                registro = {"operacao": self._op, "categoria": plano.categoria, "arquivos": list(plano.arquivos),
                    "hashes_antes": [e.sha256 for e in plano.estados],
                    "hashes_depois": [saidas[n][1].sha256 for n in plano.arquivos],
                    "testes_obrigatorios": list(CONTRATO_SINTETICO.testes), "resultado": "concluida_sintetica",
                    "contrato_sha256": DIGEST_CONTRATO, "autoriza_novas_operacoes": False}
                evidencias = {"estado": "prepublicacao", "operacao": self._op,
                    "contrato_sha256": DIGEST_CONTRATO, "arquivos": list(plano.arquivos),
                    "verificacoes": list(CONTRATO_SINTETICO.testes), "autoriza_novas_operacoes": False}
                self._criar_novo("revisoes/" + self._op + "/evidencias.json", (json.dumps(evidencias, sort_keys=True) + "\n").encode())
                self._verificar_resultados(plano, saidas)
                self._saidas = saidas;self._estado = "concluida";self._memoria = [registro]
                self._trilha.append("publicada_logicamente")
                return json.loads(json.dumps(registro))
            except BaseException as erro:
                self._saidas = {};self._memoria = [];self._estado = "revertida"
                self._trilha.append("despublicada_fontes_preservadas")
                if isinstance(erro, CorrecaoRecusada):raise
                if isinstance(erro, (KeyboardInterrupt, SystemExit)):raise CorrecaoRecusada("C_INTERROMPIDA") from None
                raise CorrecaoRecusada("C_INESPERADO") from None

    def ler_visao(self, nome):
        if nome not in CONTRATO_SINTETICO.arquivos:raise CorrecaoRecusada("C_ESCOPO")
        with self._lock:
            if self._estado == "concluida":
                try:
                    for origem, esperado in zip(self._plano.arquivos, self._plano.estados):
                        if self._ler(origem)[1] != esperado:raise CorrecaoRecusada("C_CONCORRENCIA")
                    if nome in self._saidas:
                        caminho, esperado = self._saidas[nome]
                        dados, estado = self._ler(caminho)
                        if estado != esperado:raise CorrecaoRecusada("C_CONCORRENCIA")
                        return dados
                except BaseException:
                    self.reverter()
                    raise CorrecaoRecusada("C_CONCORRENCIA") from None
            return self._ler(nome)[0]

    def reverter(self):
        # Não reescrever fonte, não apagar artefato alterado por outro processo.
        with self._lock:
            self._saidas = {};self._memoria = [];self._estado = "revertida"
            self._trilha.append("reversao_logica_sem_exclusao")
            return {"resultado": "revertida", "fontes_reescritas": False, "artefatos_excluidos": False}

    def memoria_operacional(self):
        if self._estado != "concluida":return []
        for nome in self._plano.arquivos:self.ler_visao(nome)
        return json.loads(json.dumps(self._memoria))

    def trilha(self):return tuple(self._trilha)


# C.1: especialização documental separada; contrato e sessão sintéticos intactos.
import difflib as _difflib
import re as _re


@dataclass(frozen=True)
class ContratoC1:
    projeto: str = "meu-assessor"
    ambiente: str = "desenvolvimento"
    fonte: str = "docs/guardiao-matrix-2/ETAPA-C.md"
    fonte_sha256: str = "d134a7317e3fc4a5046c7ab100be93c817517c919ca3337a56c0f09ebaaedc4e"
    destino_logico: str = "documentacao/manual.md"
    transformacoes: tuple = ("normalizar_crlf", "newline_final_unica")
    testes: tuple = ("fonte_hash_identidade", "copia_isolada", "transformacao_exata", "tokens_iguais", "diff", "reversao_logica")
    limite_bytes: int = 8192
    limite_arquivos: int = 1
    validade_segundos: int = 120
    reversao: str = "despublicar_sem_reescrever_fontes"


CONTRATO_C1 = ContratoC1()
DIGEST_CONTRATO_C1 = "a27f90234bce9f13bfa6e4ddb4b721a273f70663592e91235a22f0e9c7952170"
ERROS_C1 = {
    "C1_CONTRATO": "contrato C.1 recusado",
    "C1_CONTEXTO": "contexto C.1 recusado",
    "C1_FONTE": "fonte fixa indisponível ou tipo recusado",
    "C1_HASH": "hash ou limite da fonte divergente",
    "C1_CONCORRENCIA": "identidade ou conteúdo mudou durante a operação",
    "C1_SEMANTICA": "resultado não corresponde exclusivamente à transformação permitida",
    "C1_GRAVACAO": "artefato próprio não foi gravado",
    "C1_LIMPEZA": "fechamento de recursos não confirmado",
    "C1_EXECUCAO": "piloto interrompido com reversão lógica",
}


class PilotoC1Recusado(RuntimeError):
    def __init__(self, codigo):
        self.codigo = codigo if codigo in ERROS_C1 else "C1_EXECUCAO"
        super().__init__(self.codigo + ": " + ERROS_C1[self.codigo])


def digest_contrato_c1(contrato):
    if type(contrato) is not ContratoC1:raise PilotoC1Recusado("C1_CONTRATO")
    return hashlib.sha256(json.dumps(asdict(contrato), sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def conferir_contrato_c1(contrato):
    if contrato is not CONTRATO_C1 or digest_contrato_c1(contrato) != DIGEST_CONTRATO_C1:
        raise PilotoC1Recusado("C1_CONTRATO")


_SELO_C1 = object()


class _AutoridadeC1:
    def __init__(self, selo):
        if selo is not _SELO_C1:raise PilotoC1Recusado("C1_CONTRATO")
        self.contrato = CONTRATO_C1
        self.expira = time.monotonic() + self.contrato.validade_segundos
        self.consumida = False
        self.lock = threading.Lock()

    def __repr__(self):return "AutoridadeC1(opaca)"


def _emitir_c1_para_executor():return _AutoridadeC1(_SELO_C1)


def _contexto_c1():
    try:
        from ma import RAIZ, verificar, hook_ativo
        cfg, _ = verificar(RAIZ, Path.cwd(), "desenvolvimento")
        if not hook_ativo(cfg):raise PilotoC1Recusado("C1_CONTEXTO")
        return Path(RAIZ).resolve()
    except Exception:raise PilotoC1Recusado("C1_CONTEXTO") from None


def _ler_fonte_c1():
    raiz = _contexto_c1()
    conferir_contrato_c1(CONTRATO_C1)
    fd = -1
    try:
        fd = os.open(raiz, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        partes = CONTRATO_C1.fonte.split("/")
        for parte in partes[:-1]:
            proximo = os.open(parte, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd);fd = proximo
        arquivo = os.open(partes[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
        try:
            st = os.fstat(arquivo)
            if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:raise PilotoC1Recusado("C1_FONTE")
            if st.st_size > CONTRATO_C1.limite_bytes:raise PilotoC1Recusado("C1_HASH")
            dados = bytearray()
            while len(dados) <= CONTRATO_C1.limite_bytes:
                bloco = os.read(arquivo, CONTRATO_C1.limite_bytes + 1 - len(dados))
                if not bloco:break
                dados.extend(bloco)
            if _identidade(st) != _identidade(os.fstat(arquivo)):raise PilotoC1Recusado("C1_CONCORRENCIA")
            estado = Estado(hashlib.sha256(dados).hexdigest(), _identidade(st))
            if len(dados) > CONTRATO_C1.limite_bytes or estado.sha256 != CONTRATO_C1.fonte_sha256:
                raise PilotoC1Recusado("C1_HASH")
            dados.decode("utf-8")
            return bytes(dados), estado
        finally:os.close(arquivo)
    except PilotoC1Recusado:raise
    except Exception:raise PilotoC1Recusado("C1_FONTE") from None
    finally:
        if fd >= 0:os.close(fd)


def _equivalencia_c1(antes, depois):
    esperado = _transformar("documentacao", CONTRATO_C1.destino_logico, antes)
    if depois != esperado or _re.findall(rb"\S+", antes) != _re.findall(rb"\S+", depois):
        raise PilotoC1Recusado("C1_SEMANTICA")
    return True


class SessaoC1(SessaoSintetica):
    # Reutiliza os helpers seguros de arquivos, a reversão e a memória; não usa
    # a admissão/constructor/contexto de testes da sessão sintética.
    def __init__(self, autoridade):
        if type(autoridade) is not _AutoridadeC1:raise PilotoC1Recusado("C1_CONTRATO")
        conferir_contrato_c1(autoridade.contrato)
        _contexto_c1()
        with autoridade.lock:
            if autoridade.consumida or time.monotonic() >= autoridade.expira:raise PilotoC1Recusado("C1_CONTRATO")
            autoridade.consumida = True
        self._autoridade = autoridade
        self._fonte_dados, self._fonte_estado = _ler_fonte_c1()
        self._fd = -1
        self._lock = threading.RLock()
        self._plano = None;self._estado = "preparada";self._saidas = {};self._memoria = []
        self._trilha = ["c1_fonte_conferida"]
        self._op = secrets.token_hex(16)
        try:
            self._raiz = Path(tempfile.mkdtemp(prefix="ma-autocorrecao-c1-", dir="/private/tmp"))
            self._fd = os.open(self._raiz, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            self._ancora = os.fstat(self._fd)
            os.mkdir("documentacao", 0o700, dir_fd=self._fd)
            os.mkdir("revisoes", 0o700, dir_fd=self._fd)
            self._criar_novo(CONTRATO_C1.destino_logico, self._fonte_dados)
            self._conferir_fonte()
        except BaseException:
            self.fechar()
            raise PilotoC1Recusado("C1_GRAVACAO") from None

    def _conferir_fonte(self):
        try:
            dados, estado = _ler_fonte_c1()
            if estado != self._fonte_estado or dados != self._fonte_dados:raise PilotoC1Recusado("C1_CONCORRENCIA")
            return estado
        except Exception:raise PilotoC1Recusado("C1_CONCORRENCIA") from None

    def planejar(self):
        with self._lock:
            self._conferir_fonte()
            if self._estado != "preparada":raise PilotoC1Recusado("C1_CONTRATO")
            dados, estado = self._ler(CONTRATO_C1.destino_logico)
            if dados != self._fonte_dados:raise PilotoC1Recusado("C1_CONCORRENCIA")
            self._plano = Plano(self._op, "documentacao", (CONTRATO_C1.destino_logico,), (estado,),
                ("fonte_fixa_somente_leitura", "hash_identidade_c1"), DIGEST_CONTRATO_C1, (dados,))
            self._estado = "planejada";self._trilha.append("c1_plano_fechado")
            return self._plano

    def _validar_plano(self, plano):
        _contexto_c1();conferir_contrato_c1(self._autoridade.contrato)
        if plano is not self._plano or self._estado != "planejada":raise PilotoC1Recusado("C1_CONTRATO")
        self._raiz_integra();self._conferir_fonte()
        if self._ler(CONTRATO_C1.destino_logico)[1] != plano.estados[0]:raise PilotoC1Recusado("C1_CONCORRENCIA")

    def _verificar_resultados(self, plano, saidas):
        self._validar_plano(plano)
        dados, estado = self._ler(saidas[CONTRATO_C1.destino_logico][0])
        if estado != saidas[CONTRATO_C1.destino_logico][1]:raise PilotoC1Recusado("C1_CONCORRENCIA")
        _equivalencia_c1(self._fonte_dados, dados)

    def aplicar(self, plano):
        with self._lock:
            if plano is not self._plano or self._estado != "planejada":raise PilotoC1Recusado("C1_CONTRATO")
            try:
                self._validar_plano(plano)
                dados = _transformar("documentacao", CONTRATO_C1.destino_logico, plano._conteudos[0])
                _equivalencia_c1(self._fonte_dados, dados)
                if len(dados) > CONTRATO_C1.limite_bytes:raise PilotoC1Recusado("C1_HASH")
                revisoes = os.open("revisoes", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=self._fd)
                try:os.mkdir(self._op, 0o700, dir_fd=revisoes)
                finally:os.close(revisoes)
                destino = "revisoes/" + self._op + "/documentacao__manual.md"
                self._criar_novo(destino, dados)
                saidas = {CONTRATO_C1.destino_logico: (destino, self._ler(destino)[1])}
                self._verificar_resultados(plano, saidas)
                self._saidas = saidas;self._estado = "concluida"
                registro = {"operacao": self._op, "categoria": "documentacao_c1", "arquivos": [CONTRATO_C1.destino_logico],
                    "resultado": "concluida_c1", "contrato_sha256": DIGEST_CONTRATO_C1,
                    "fonte_sha256": self._fonte_estado.sha256, "resultado_sha256": saidas[CONTRATO_C1.destino_logico][1].sha256,
                    "autoriza_novas_operacoes": False}
                self._memoria = [registro];self._trilha.append("c1_publicada_logicamente")
                return json.loads(json.dumps(registro))
            except BaseException as erro:
                self.reverter()
                if isinstance(erro, PilotoC1Recusado):raise
                if isinstance(erro, CorrecaoRecusada) and erro.codigo == "C_GRAVACAO":
                    raise PilotoC1Recusado("C1_GRAVACAO") from None
                raise PilotoC1Recusado("C1_EXECUCAO") from None

    def ler_visao(self, nome):
        if nome != CONTRATO_C1.destino_logico:raise PilotoC1Recusado("C1_CONTRATO")
        self._conferir_fonte()
        return super().ler_visao(nome)


def executar_piloto_c1(autoridade):
    # Uma execução; nenhum retry, importação de fonte livre ou limpeza destrutiva.
    sessao = None
    resultado = None
    falha = None
    try:
        sessao = SessaoC1(autoridade)
        plano = sessao.planejar()
        registro = sessao.aplicar(plano)
        dados = sessao.ler_visao(CONTRATO_C1.destino_logico)
        _equivalencia_c1(sessao._fonte_dados, dados)
        estado_depois = sessao._conferir_fonte()
        diff = "".join(_difflib.unified_diff(sessao._fonte_dados.decode().splitlines(keepends=True),
            dados.decode().splitlines(keepends=True), fromfile="ETAPA-C.md:fonte", tofile="ETAPA-C.md:copia"))
        sessao._criar_novo("diferencas.patch", diff.encode())
        caminho_resultado = sessao._saidas[CONTRATO_C1.destino_logico][0]
        reversao = sessao.reverter()
        visao_revertida = sessao.ler_visao(CONTRATO_C1.destino_logico)
        if visao_revertida != sessao._fonte_dados:raise PilotoC1Recusado("C1_SEMANTICA")
        estado_final = sessao._conferir_fonte()
        resultado = {"acao": "piloto-c1", "status": "aprovado", "contrato_sha256": DIGEST_CONTRATO_C1,
            "fonte": CONTRATO_C1.fonte, "area_temporaria": str(sessao.raiz_sintetica),
            "copia": CONTRATO_C1.destino_logico, "resultado": caminho_resultado, "diff": "diferencas.patch",
            "hash_antes": sessao._fonte_estado.sha256, "hash_depois": estado_final.sha256,
            "identidade_antes": list(sessao._fonte_estado.identidade), "identidade_depois": list(estado_final.identidade),
            "hash_resultado": registro["resultado_sha256"], "tokens_iguais": True,
            "transformacao_exata": True, "fonte_intacta": estado_final == sessao._fonte_estado,
            "diff_linhas": len(diff.splitlines()), "reversao": reversao,
            "visao_revertida_sha256": hashlib.sha256(visao_revertida).hexdigest(),
            "escrita_no_original": False, "autoriza_outras_operacoes": False}
        sessao._criar_novo("relatorio.json", (json.dumps(resultado, sort_keys=True, indent=2) + "\n").encode())
        sessao._conferir_fonte()
    except BaseException as erro:
        if sessao is not None:sessao.reverter()
        falha = erro if isinstance(erro, PilotoC1Recusado) else PilotoC1Recusado("C1_EXECUCAO")
    finally:
        if sessao is not None:
            try:sessao.fechar()
            except BaseException:falha = PilotoC1Recusado("C1_LIMPEZA")
    if falha is not None:raise falha from None
    resultado["descritores_fechados"] = True
    return resultado
