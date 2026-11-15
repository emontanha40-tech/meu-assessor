"""D/E: verificação pública Ed25519 e consumo durável, SOMENTE simulação.

Não contém gerador/assinador, chave privada, cadastro real ou admissão no ma.py.
Assinatura é uma condição adicional; nunca substitui o executor oficial.
"""
from dataclasses import asdict, dataclass
import fcntl
import hashlib
import json
import os
import re
import secrets
import time

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from protecao import autocorrecao as ac
from protecao import autocorrecao_c2 as c2


class RecusaD(RuntimeError):
    def __init__(self, codigo):
        self.codigo = codigo if codigo in {"ASSINATURA", "CONTRATO", "PRAZO", "REVOGADA", "LIMITE", "JOURNAL", "OCUPADO", "POLITICA", "CONFLITO"} else "CONTRATO"
        super().__init__("D_"+self.codigo)


PROCEDIMENTOS = {
    "documentacao": ("documentacao/manual.md",),
    "formatacao": ("documentacao/manual.md",),
    "diagnostico": ("documentacao/mensagens.json",),
    "relatorio": ("relatorios/testes.json",),
    "organizacao_propria": ("gerados/resumo.txt",),
}


def sha(dados):return hashlib.sha256(dados).hexdigest()
def canonico(obj):return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode()
def hexadecimal(valor):return type(valor) is str and re.fullmatch(r"[a-f0-9]{64}", valor) is not None


@dataclass(frozen=True)
class ContratoD:
    identificador: str
    chave: str
    projeto: str
    ambiente: str
    sessao: str
    categoria: str
    operacao: str
    arquivos: tuple
    referencia_projeto: str
    referencia_fonte: str
    emitido: int
    expira: int
    usos: int = 1
    versao: int = 1
    politica: str = "simulacao-dg-v1"
    max_bytes: int = 8192
    max_arquivos: int = 1
    modo: str = "simulacao"


def bytes_contrato(contrato):
    if type(contrato) is not ContratoD:raise RecusaD("CONTRATO")
    for campo in ("identificador","chave","projeto","ambiente","sessao","categoria","operacao","referencia_projeto","referencia_fonte","politica","modo"):
        if type(getattr(contrato,campo)) is not str or len(getattr(contrato,campo))>128:raise RecusaD("CONTRATO")
    if type(contrato.arquivos) is not tuple or len(contrato.arquivos)!=1 or type(contrato.arquivos[0]) is not str:raise RecusaD("CONTRATO")
    if any(type(getattr(contrato,n)) is not int for n in ("emitido","expira","usos","versao","max_bytes","max_arquivos")):raise RecusaD("CONTRATO")
    return b"MEU-ASSESSOR:D-SIMULACAO:v1\n" + canonico(asdict(contrato))


class Verificador:
    def __init__(self, chaves_publicas):
        if type(chaves_publicas) is not dict or not 1 <= len(chaves_publicas) <= 3:raise RecusaD("CONTRATO")
        self._chaves = {}
        for id, chave in chaves_publicas.items():
            if type(chave) is not bytes or len(chave) != 32 or id != sha(chave):raise RecusaD("CONTRATO")
            self._chaves[id] = Ed25519PublicKey.from_public_bytes(chave)

    def verificar(self, contrato, assinatura, projeto, sessao, referencia, agora=None):
        ac._verificar_contexto()  # não substitui nem amplia o ma.py
        dados = bytes_contrato(contrato)
        if contrato.chave not in self._chaves or type(assinatura) is not bytes or len(assinatura) != 64:raise RecusaD("ASSINATURA")
        try:self._chaves[contrato.chave].verify(assinatura, dados)
        except (InvalidSignature, ValueError):raise RecusaD("ASSINATURA") from None
        if (contrato.projeto != projeto.identificador or projeto.identificador not in ("sintetico-a", "sintetico-b", "sintetico-c")
                or contrato.ambiente != "testes" or contrato.sessao != sessao or contrato.referencia_projeto != referencia):raise RecusaD("CONTRATO")
        if (contrato.versao != 1 or type(contrato.versao) is not int or contrato.politica != "simulacao-dg-v1"
                or contrato.modo != "simulacao" or contrato.operacao != "corrigir_copia"
                or contrato.categoria not in PROCEDIMENTOS or type(contrato.arquivos) is not tuple
                or contrato.arquivos != PROCEDIMENTOS[contrato.categoria]
                or type(contrato.max_bytes) is not int or contrato.max_bytes != 8192
                or type(contrato.max_arquivos) is not int or contrato.max_arquivos != 1
                or type(contrato.usos) is not int or not 1 <= contrato.usos <= 2):raise RecusaD("POLITICA")
        nome = contrato.arquivos[0]
        if contrato.referencia_fonte != sha(ac.FIXTURES[nome]):raise RecusaD("CONTRATO")
        if not all(hexadecimal(x) for x in (contrato.identificador, contrato.chave, contrato.sessao, contrato.referencia_projeto, contrato.referencia_fonte)):raise RecusaD("CONTRATO")
        agora = int(time.time()) if agora is None else agora
        if (type(contrato.emitido) is not int or type(contrato.expira) is not int
                or not contrato.emitido <= agora < contrato.expira or not 1 <= contrato.expira-contrato.emitido <= 120):raise RecusaD("PRAZO")
        return sha(dados)


class JournalAutoridade(c2.Journal):
    """Mesmo backend atômico C.2; protocolo adicional, raiz própria por projeto.

Transação sob flock relê o estado para consumir/revogar sem lost update entre
processos. Não há retry de recusa. Cadeia não é âncora contra rollback hostil.
"""
    def __init__(self,sessao):
        novo=not (sessao.raiz_sintetica/"journal-c2").exists()
        super().__init__(sessao)
        try:
            if self.esperado is None:
                if not novo:raise RecusaD("JOURNAL")
                sessao._criar_novo("journal-c2/eventos.json",b"[]")
                os.fsync(self.fd)
                self.registros,self.esperado=self._ler()
        except BaseException:
            self.fechar();raise RecusaD("JOURNAL") from None

    @staticmethod
    def _validar(registros):
        if type(registros) is not list or len(registros) > 256:raise RecusaD("JOURNAL")
        anterior = "0"*64;usos = {};revogados = set();pendentes = {};vistos=set();projeto = None
        chaves = {"seq", "evento", "autorizacao", "contrato", "projeto", "sessao", "uso", "limite", "operacao", "evidencia", "anterior", "digest", "categoria", "arquivos", "fonte", "referencia", "ambiente"}
        for i,r in enumerate(registros):
            if type(r) is not dict or set(r) != chaves:raise RecusaD("JOURNAL")
            if (type(r["seq"]) is not int or r["seq"] != i or r["anterior"] != anterior
                    or r["projeto"] not in ("sintetico-a", "sintetico-b", "sintetico-c")
                    or r["evento"] not in ("consumida", "revogada", "revertida", "interrompida")
                    or r["evidencia"] not in ("assinatura_escopo_ok", "revogacao_sintetica", "hash_tokens_diff_reversao_ok", "recuperacao", "conflito")
                    or type(r["limite"]) is not int or not 1<=r["limite"]<=2
                    or type(r["uso"]) is not int or not 0<=r["uso"]<=2):raise RecusaD("JOURNAL")
            if projeto is not None and r["projeto"] != projeto:raise RecusaD("JOURNAL")
            projeto = r["projeto"]
            if (r["categoria"] not in PROCEDIMENTOS or r["arquivos"]!=list(PROCEDIMENTOS[r["categoria"]])
                    or r["ambiente"]!="testes" or not hexadecimal(r["referencia"])
                    or r["fonte"]!=sha(ac.FIXTURES[r["arquivos"][0]])):raise RecusaD("JOURNAL")
            if not all(hexadecimal(r[n]) for n in ("autorizacao", "contrato", "sessao", "operacao", "digest")):raise RecusaD("JOURNAL")
            id = r["autorizacao"];vinculo = usos.get(id, (0,r["contrato"],r["sessao"],r["limite"]))
            if vinculo[1:] != (r["contrato"], r["sessao"], r["limite"]):raise RecusaD("JOURNAL")
            if r["evento"] == "consumida":
                if id in revogados or r["uso"] != vinculo[0]+1 or r["uso"]>r["limite"] or r["operacao"] in vistos:raise RecusaD("JOURNAL")
                usos[id]=(r["uso"],)+vinculo[1:];pendentes[r["operacao"]]=(id,r["uso"])
                vistos.add(r["operacao"])
            elif r["evento"] == "revogada":
                if id in revogados or r["uso"] != vinculo[0]:raise RecusaD("JOURNAL")
                revogados.add(id);usos[id]=vinculo
            else:
                if pendentes.get(r["operacao"]) != (id,r["uso"]):raise RecusaD("JOURNAL")
                del pendentes[r["operacao"]]
            if sha(canonico({k:v for k,v in r.items() if k!="digest"})) != r["digest"]:raise RecusaD("JOURNAL")
            anterior=r["digest"]

    def transacionar(self, contrato, digest, evento, evidencia, operacao=None):
        if self.falhou:raise RecusaD("JOURNAL")
        with self._mutex:
            travado = False
            try:
                self._integro()
                try:fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB);travado=True
                except BlockingIOError:raise RecusaD("OCUPADO") from None
                registros, identidade = self._ler()
                if self.esperado is not None and identidade is None:raise RecusaD("JOURNAL")
                if (len(registros)<len(self.registros) or registros[:len(self.registros)]!=self.registros
                        or len(registros)==len(self.registros) and identidade!=self.esperado):raise RecusaD("CONFLITO")
                anteriores=[r for r in registros if r["autorizacao"]==contrato.identificador]
                if registros and registros[0]["projeto"]!=contrato.projeto:raise RecusaD("CONTRATO")
                if anteriores and any(r["contrato"]!=digest for r in anteriores):raise RecusaD("CONTRATO")
                if evento in ("consumida", "revogada") and any(r["evento"]=="revogada" for r in anteriores):raise RecusaD("REVOGADA")
                usados=sum(r["evento"]=="consumida" for r in anteriores)
                if evento=="consumida" and usados>=contrato.usos:raise RecusaD("LIMITE")
                uso=usados+(evento=="consumida")
                if evento in ("revertida","interrompida"):
                    reserva=next((r for r in anteriores if r["operacao"]==operacao and r["evento"]=="consumida"),None)
                    if reserva is None:raise RecusaD("JOURNAL")
                    uso=reserva["uso"]
                r=dict(seq=len(registros),evento=evento,autorizacao=contrato.identificador,contrato=digest,
                       projeto=contrato.projeto,sessao=contrato.sessao,uso=int(uso),limite=contrato.usos,
                       categoria=contrato.categoria,arquivos=list(contrato.arquivos),fonte=contrato.referencia_fonte,
                       referencia=contrato.referencia_projeto,ambiente=contrato.ambiente,
                       operacao=operacao or secrets.token_hex(32),evidencia=evidencia,
                       anterior=registros[-1]["digest"] if registros else "0"*64)
                r["digest"]=sha(canonico(r));novos=registros+[r];self._validar(novos)
                nome=".parcial-d-"+secrets.token_hex(16)
                fd=os.open(nome,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=self.fd)
                try:ac._escrever_tudo(fd,canonico(novos))
                finally:os.close(fd)
                self._integro()
                if self._ler()[1]!=identidade:raise RecusaD("CONFLITO")
                os.replace(nome,"eventos.json",src_dir_fd=self.fd,dst_dir_fd=self.fd);os.fsync(self.fd)
                self.registros,self.esperado=self._ler()
                return dict(r)
            except RecusaD:raise
            except BaseException:
                self.falhou=True;raise RecusaD("JOURNAL") from None
            finally:
                if travado:fcntl.flock(self.lock,fcntl.LOCK_UN)

    def recuperar(self):
        self.sessao.reverter()
        registros,_=self._ler();pendentes={}
        for r in registros:
            if r["evento"]=="consumida":pendentes[r["operacao"]]=r
            elif r["evento"] in ("revertida","interrompida"):pendentes.pop(r["operacao"],None)
        for r in pendentes.values():
            # Recuperação usa somente vínculo já verificado no journal, sem assinatura
            # nova e sem autorizar consumo ou transformação.
            from types import SimpleNamespace
            c=SimpleNamespace(identificador=r["autorizacao"],projeto=r["projeto"],sessao=r["sessao"],usos=r["limite"],
                categoria=r["categoria"],arquivos=tuple(r["arquivos"]),referencia_fonte=r["fonte"],referencia_projeto=r["referencia"],ambiente=r["ambiente"])
            self.transacionar(c,r["contrato"],"interrompida","recuperacao",r["operacao"])
        return len(pendentes)


class AutoridadeLaboratorio:
    def __init__(self, cadastro, projeto, sessao, verificador, journal):
        self.cadastro=cadastro;self.projeto=projeto;self.sessao=sessao
        self.verificador=verificador;self.journal=journal
        cadastro.conferir(projeto)

    def conferir(self, contrato, assinatura):
        referencia=self.cadastro.conferir(self.projeto)
        return self.verificador.verificar(contrato,assinatura,self.projeto,self.sessao,referencia)

    def consumir(self, contrato, assinatura):
        digest=self.conferir(contrato,assinatura)
        return self.journal.transacionar(contrato,digest,"consumida","assinatura_escopo_ok")

    def revogar(self, contrato, assinatura):
        # Somente simulação; assinatura do próprio contrato é exigida. Não é uma
        # interface de revogação operacional do proprietário.
        digest=self.conferir(contrato,assinatura)
        return self.journal.transacionar(contrato,digest,"revogada","revogacao_sintetica")


class JornaisSeparados:
    """Três journals físicos distintos, criados somente por admissões oficiais C."""
    def __init__(self,cadastro):
        from protecao.projetos_sinteticos import CadastroSintetico
        from ma import admitir_contrato_sintetico
        if type(cadastro) is not CadastroSintetico:raise RecusaD("CONTRATO")
        self.cadastro=cadastro;self._sessoes=[];self._journals={}
        try:
            for id in ("sintetico-a","sintetico-b","sintetico-c"):
                cadastro.conferir(cadastro.obter(id))
                s=ac.SessaoSintetica(admitir_contrato_sintetico(ac.CONTRATO_SINTETICO));self._sessoes.append(s)
                self._journals[id]=JournalAutoridade(s)
        except BaseException:self.fechar();raise RecusaD("JOURNAL") from None

    def obter(self,projeto):
        self.cadastro.conferir(projeto)
        return self._journals[projeto.identificador]

    def fechar(self):
        try:
            for j in self._journals.values():j.fechar()
        finally:
            for s in self._sessoes:s.fechar()
