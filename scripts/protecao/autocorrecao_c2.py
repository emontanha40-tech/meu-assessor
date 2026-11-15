"""C.2 exclusivamente sintético. Não admite contratos, caminhos ou conteúdo externo.

Journal atômico encadeado detecta corrupção acidental, não autentica contra o dono
do processo. Nenhum mecanismo de aprovação de escrita real é ativado aqui.
"""
from dataclasses import asdict, dataclass
import difflib
import fcntl
import hashlib
import json
import os
import re
import secrets
import stat
import threading
import time

from protecao import autocorrecao as ac


class RecusaC2(RuntimeError):
    def __init__(self, codigo):
        permitidos = {"CONTRATO", "EXPIRADO", "ESCOPO", "JOURNAL", "CONFLITO", "GRAVACAO", "LIMITE", "ESTADO", "SEMANTICA"}
        self.codigo = codigo if codigo in permitidos else "ESTADO"
        super().__init__("C2_" + self.codigo)


def _json(obj):return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()
def _sha(dados):return hashlib.sha256(dados).hexdigest()


@dataclass(frozen=True)
class ContratoSimulado:
    projeto: str = "meu-assessor"
    ambiente: str = "testes"
    categoria: str = "formatacao_documental_sintetica"
    diretorios: tuple = ("documentacao",)
    tipos: tuple = (".md",)
    arquivos: tuple = ("documentacao/manual.md",)
    limite_arquivos: int = 1
    limite_bytes: int = 8192
    limite_alteracao: int = 8192
    usos_por_sessao: int = 2
    duracao_segundos: int = 120
    referencia: str = _sha(ac.FIXTURES["documentacao/manual.md"])
    versao: int = 1
    testes: tuple = ("hash_identidade", "transformacao_exata", "tokens", "diff", "reversao")
    interromper: tuple = ("conflito", "link", "hash", "expiracao", "falha_journal", "falha_teste")
    modo: str = "simulacao"


CONTRATO = ContratoSimulado()
CONTRATO_ID = _sha(_json(asdict(CONTRATO)))
ARQUIVO = "documentacao/manual.md"
ESTADOS = {
    None: {"reservada"},
    "reservada": {"planejada", "interrompida", "conflito"},
    "planejada": {"aplicada", "interrompida", "conflito"},
    "aplicada": {"verificada", "interrompida", "conflito"},
    "verificada": {"revertida", "interrompida", "conflito"},
    "interrompida": set(), "conflito": set(), "revertida": set(),
}
EVIDENCIAS = {"reserva_duravel", "plano_fechado", "copia_transformada", "tokens_diff_hash_ok", "visao_original", "recuperacao_sem_publicacao", "operacao_recusada"}


def proposta_aprovacao():
    """Documento canônico revisável. Não é uma assinatura nem emite autoridade."""
    return {"contrato": asdict(CONTRATO), "sha256": CONTRATO_ID,
            "aprovacao": "pendente", "escrita_real_habilitada": False}


def _contrato(contrato):
    if contrato is not CONTRATO or _sha(_json(asdict(contrato))) != CONTRATO_ID:
        raise RecusaC2("CONTRATO")


def _regular(st):
    if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or stat.S_IMODE(st.st_mode) != 0o600:
        raise RecusaC2("JOURNAL")


class Journal:
    """Somente dentro da raiz própria de uma SessaoSintetica já admitida.

Escrita completa + fsync + replace atômico + fsync de diretório; lock cooperativo,
controle otimista e validação integral do protocolo. Falhas pós-replace são
indeterminadas: só a recuperação decide, nunca há repetição automática.
"""
    def __init__(self, sessao):
        if type(sessao) is not ac.SessaoSintetica:raise RecusaC2("ESCOPO")
        ac._verificar_contexto();sessao._raiz_integra()
        self.sessao = sessao
        self.fd = self.lock = -1
        self.falhou = False
        self._mutex = threading.RLock()
        try:
            try:os.mkdir("journal-c2", 0o700, dir_fd=sessao._fd)
            except FileExistsError:pass
            os.fsync(sessao._fd)
            self.fd = os.open("journal-c2", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=sessao._fd)
            self.ancora = os.fstat(self.fd)
            if stat.S_IMODE(self.ancora.st_mode) != 0o700:raise RecusaC2("JOURNAL")
            self.lock = os.open("lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600, dir_fd=self.fd)
            _regular(os.fstat(self.lock))
            # O snapshot inicial precisa coordenar com os escritores que fazem
            # replace: um inode aberto pode ser desvinculado antes de fstat.
            fcntl.flock(self.lock, fcntl.LOCK_SH)
            try:
                self._integro()
                self.registros, self.esperado = self._ler()
            finally:
                fcntl.flock(self.lock, fcntl.LOCK_UN)
        except BaseException:
            self.fechar();raise RecusaC2("JOURNAL") from None

    def fechar(self):
        if self.lock >= 0:os.close(self.lock);self.lock = -1
        if self.fd >= 0:os.close(self.fd);self.fd = -1

    def _integro(self):
        self.sessao._raiz_integra()
        st = os.stat("journal-c2", dir_fd=self.sessao._fd, follow_symlinks=False)
        if (st.st_dev, st.st_ino, stat.S_IMODE(st.st_mode)) != (self.ancora.st_dev, self.ancora.st_ino, 0o700):
            raise RecusaC2("CONFLITO")
        atual = os.stat("lock", dir_fd=self.fd, follow_symlinks=False)
        _regular(atual)
        if (atual.st_dev, atual.st_ino) != (os.fstat(self.lock).st_dev, os.fstat(self.lock).st_ino):
            raise RecusaC2("CONFLITO")

    def _ler(self):
        try:fd = os.open("eventos.json", os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=self.fd)
        except FileNotFoundError:return [], None
        try:
            st = os.fstat(fd);_regular(st)
            if st.st_size > 262144:raise RecusaC2("JOURNAL")
            dados = bytearray()
            while len(dados) <= 262144:
                bloco = os.read(fd, min(8192, 262145-len(dados)))
                if not bloco:break
                dados.extend(bloco)
            if ac._identidade(st) != ac._identidade(os.fstat(fd)):raise RecusaC2("CONFLITO")
            registros = json.loads(dados)
            self._validar(registros)
            return registros, (_sha(dados), ac._identidade(st))
        except RecusaC2:raise
        except Exception:raise RecusaC2("JOURNAL") from None
        finally:os.close(fd)

    @staticmethod
    def _validar(registros):
        if type(registros) is not list or len(registros) > 32:raise RecusaC2("JOURNAL")
        anterior = "0" * 64;estados = {};reservas = 0
        chaves = {"seq", "operacao", "contrato", "sessao", "arquivo", "antes", "depois", "estado", "evidencia", "anterior", "digest"}
        for i, r in enumerate(registros):
            if type(r) is not dict or set(r) != chaves:raise RecusaC2("JOURNAL")
            if (type(r["seq"]) is not int or r["seq"] != i or r["contrato"] != CONTRATO_ID
                    or r["arquivo"] != ARQUIVO or r["evidencia"] not in EVIDENCIAS
                    or r["anterior"] != anterior):raise RecusaC2("JOURNAL")
            for campo in ("operacao", "sessao", "antes", "depois", "digest"):
                if type(r[campo]) is not str or not re.fullmatch(r"[0-9a-f]{64}", r[campo]):raise RecusaC2("JOURNAL")
            if r["estado"] not in ESTADOS.get(estados.get(r["operacao"]), set()):raise RecusaC2("JOURNAL")
            if registros and r["sessao"] != registros[0]["sessao"]:raise RecusaC2("JOURNAL")
            if r["estado"] == "reservada":reservas += 1
            if reservas > CONTRATO.usos_por_sessao:raise RecusaC2("LIMITE")
            if _sha(_json({k:v for k,v in r.items() if k != "digest"})) != r["digest"]:raise RecusaC2("JOURNAL")
            estados[r["operacao"]] = r["estado"];anterior = r["digest"]

    def registrar(self, operacao, sessao, estado, antes, depois, evidencia):
        with self._mutex:
            return self._registrar(operacao, sessao, estado, antes, depois, evidencia)

    def _registrar(self, operacao, sessao, estado, antes, depois, evidencia):
        if self.falhou:raise RecusaC2("JOURNAL")
        try:
            self._integro()
            fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            atuais, identidade = self._ler()
            if identidade != self.esperado:raise RecusaC2("CONFLITO")
            r = dict(seq=len(atuais), operacao=operacao, contrato=CONTRATO_ID, sessao=sessao,
                     arquivo=ARQUIVO, antes=antes, depois=depois, estado=estado, evidencia=evidencia,
                     anterior=atuais[-1]["digest"] if atuais else "0"*64)
            r["digest"] = _sha(_json(r))
            novos = atuais + [r];self._validar(novos)
            nome = ".parcial-" + secrets.token_hex(16)
            fd = os.open(nome, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=self.fd)
            try:ac._escrever_tudo(fd, _json(novos))
            finally:os.close(fd)
            self._integro()
            if self._ler()[1] != self.esperado:raise RecusaC2("CONFLITO")
            os.replace(nome, "eventos.json", src_dir_fd=self.fd, dst_dir_fd=self.fd)
            os.fsync(self.fd)
            self.registros, self.esperado = self._ler()
            return r["digest"]
        except RecusaC2:
            self.falhou = True;raise
        except BaseException:
            self.falhou = True;raise RecusaC2("GRAVACAO") from None
        finally:
            if self.lock >= 0:fcntl.flock(self.lock, fcntl.LOCK_UN)

    def recuperar(self):
        """Publicação existe só em memória: reinício nunca reaplica correções."""
        self.sessao.reverter()
        ultimos = {}
        for r in self.registros:ultimos[r["operacao"]] = r
        recuperadas = 0
        for r in ultimos.values():
            if r["estado"] not in {"revertida", "interrompida", "conflito"}:
                self.registrar(r["operacao"], r["sessao"], "interrompida", r["antes"], r["depois"], "recuperacao_sem_publicacao")
                recuperadas += 1
        return recuperadas


class LaboratorioC2:
    def __init__(self, autoridade, contrato=CONTRATO):
        _contrato(contrato)
        self.sessao = ac.SessaoSintetica(autoridade)
        self._sessoes = [self.sessao]
        try:self.journal = Journal(self.sessao)
        except BaseException:
            self.sessao.fechar();raise
        self.id = secrets.token_hex(32)
        self.expira = time.monotonic() + CONTRATO.duracao_segundos
        self._mutex = threading.Lock()

    def fechar(self):
        try:self.journal.fechar()
        finally:
            for sessao in self._sessoes:sessao.fechar()

    def executar(self, contrato=CONTRATO):
        with self._mutex:return self._executar(contrato)

    def _executar(self, contrato):
        _contrato(contrato);ac._verificar_contexto()
        if time.monotonic() >= self.expira:raise RecusaC2("EXPIRADO")
        if sum(r["estado"] == "reservada" for r in self.journal.registros) >= CONTRATO.usos_por_sessao:raise RecusaC2("LIMITE")
        if self.sessao._plano is not None:
            # Cada uso do contrato C continua limitado a uma operação. Reutilizar
            # C.2 exige outra admissão oficial e outra raiz sintética, não resetar C.
            from ma import admitir_contrato_sintetico
            self.sessao = ac.SessaoSintetica(admitir_contrato_sintetico(ac.CONTRATO_SINTETICO))
            self._sessoes.append(self.sessao)
        antes, identidade = self.sessao._ler(ARQUIVO)
        op = secrets.token_hex(32);depois = antes
        self.journal.registrar(op, self.id, "reservada", _sha(antes), _sha(antes), "reserva_duravel")
        try:
            if _sha(antes) != CONTRATO.referencia:raise RecusaC2("CONFLITO")
            # Sessão base nunca é reiniciada para reutilizar autoridade consumida.
            plano = self.sessao.planejar("documentacao", (ARQUIVO,))
            self.journal.registrar(op, self.id, "planejada", _sha(antes), _sha(antes), "plano_fechado")
            self.sessao.aplicar(plano)
            depois = self.sessao.ler_visao(ARQUIVO)
            self.journal.registrar(op, self.id, "aplicada", _sha(antes), _sha(depois), "copia_transformada")
            esperado = antes.replace(b"\r\n", b"\n").rstrip(b"\n") + b"\n"
            if (depois != esperado or re.findall(rb"\S+", antes) != re.findall(rb"\S+", depois)
                    or len(depois) > CONTRATO.limite_bytes or abs(len(depois)-len(antes)) > CONTRATO.limite_alteracao
                    or self.sessao._ler(ARQUIVO)[1] != identidade):raise RecusaC2("SEMANTICA")
            diff = "".join(difflib.unified_diff(antes.decode().splitlines(keepends=True), depois.decode().splitlines(keepends=True), fromfile="ficticio:antes", tofile="ficticio:depois"))
            if not diff:raise RecusaC2("SEMANTICA")
            self.sessao._criar_novo("revisoes/diff-" + op + ".patch", diff.encode())
            self.journal.registrar(op, self.id, "verificada", _sha(antes), _sha(depois), "tokens_diff_hash_ok")
            self.sessao.reverter()
            if self.sessao.ler_visao(ARQUIVO) != antes:raise RecusaC2("CONFLITO")
            self.journal.registrar(op, self.id, "revertida", _sha(antes), _sha(depois), "visao_original")
            return {"modo": "simulacao", "risco": "baixo_sintetico", "operacao": op,
                    "contrato": CONTRATO_ID, "diff": diff, "reversao": True,
                    "hash_antes": _sha(antes), "hash_depois": _sha(depois),
                    "journal_eventos": len(self.journal.registros), "escrita_real": False}
        except BaseException as erro:
            self.sessao.reverter()
            conflito = (isinstance(erro, RecusaC2) and erro.codigo == "CONFLITO"
                        or isinstance(erro, ac.CorrecaoRecusada) and erro.codigo == "C_CONCORRENCIA")
            if not self.journal.falhou:
                self.journal.registrar(op, self.id, "conflito" if conflito else "interrompida", _sha(antes), _sha(depois), "operacao_recusada")
            raise RecusaC2("CONFLITO" if conflito else "ESTADO") from None
