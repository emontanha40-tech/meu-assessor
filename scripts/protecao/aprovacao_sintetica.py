"""H: cadastro e aprovação humana verificáveis SOMENTE em laboratório.

Sem emissor, chave privada, leitura de trust store ou integração operacional.
As âncoras recebidas pelos testes não representam a identidade do proprietário.
"""
from dataclasses import asdict, dataclass
import time

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from protecao import autoridade_sintetica as d


class RecusaH(RuntimeError):
    def __init__(self,codigo):
        self.codigo=codigo if codigo in {"CADASTRO","ASSINATURA","APROVACAO","REVOGADA","PRAZO","ANCORA"} else "APROVACAO"
        super().__init__("H_"+self.codigo)


@dataclass(frozen=True)
class CadastroPublico:
    epoca: int
    aprovador_publico: str
    projetos: tuple
    emitido: int
    expira: int
    revogadas: tuple = ()
    versao: int = 1
    modo: str = "simulacao"


@dataclass(frozen=True)
class Aprovacao:
    contrato: str
    cadastro: str
    desafio: str
    sessao: str
    usos: int
    emitido: int
    expira: int
    decisao: str = "aprovar_simulacao"


def bytes_cadastro(cadastro):
    if type(cadastro) is not CadastroPublico:raise RecusaH("CADASTRO")
    if (type(cadastro.epoca) is not int or cadastro.epoca<1 or cadastro.versao!=1
            or type(cadastro.versao) is not int or cadastro.modo!="simulacao"
            or type(cadastro.aprovador_publico) is not str or not d.hexadecimal(cadastro.aprovador_publico)
            or type(cadastro.projetos) is not tuple or cadastro.projetos!=("sintetico-a","sintetico-b","sintetico-c")
            or type(cadastro.revogadas) is not tuple or len(cadastro.revogadas)>3
            or any(not d.hexadecimal(k) for k in cadastro.revogadas)
            or len(set(cadastro.revogadas))!=len(cadastro.revogadas)
            or type(cadastro.emitido) is not int or type(cadastro.expira) is not int):raise RecusaH("CADASTRO")
    return b"MA:H:CADASTRO-SIMULADO:v1\n"+d.canonico(asdict(cadastro))


def bytes_aprovacao(aprovacao):
    if type(aprovacao) is not Aprovacao:raise RecusaH("APROVACAO")
    if (any(not d.hexadecimal(getattr(aprovacao,k)) for k in ("contrato","cadastro","desafio","sessao"))
            or type(aprovacao.usos) is not int or not 1<=aprovacao.usos<=2
            or type(aprovacao.emitido) is not int or type(aprovacao.expira) is not int
            or aprovacao.decisao!="aprovar_simulacao"):raise RecusaH("APROVACAO")
    return b"MA:H:APROVACAO-SIMULADA:v1\n"+d.canonico(asdict(aprovacao))


def _assinatura(chave,assinatura,dados):
    if type(chave) is not bytes or len(chave)!=32 or type(assinatura) is not bytes or len(assinatura)!=64:raise RecusaH("ASSINATURA")
    try:Ed25519PublicKey.from_public_bytes(chave).verify(assinatura,dados)
    except (InvalidSignature,ValueError):raise RecusaH("ASSINATURA") from None


def _prazo(emitido,expira,agora):
    if not emitido<=agora<expira or not 1<=expira-emitido<=120:raise RecusaH("PRAZO")


class VerificadorComAprovacao(d.Verificador):
    """Papéis distintos: raiz assina cadastro, aprovador assina contrato e decisão.

Pin e época mínima são âncoras INJETADAS PELO LABORATÓRIO, não carregadas de um
arquivo editável nem ativadas como configuração do proprietário.
"""
    def __init__(self,raiz_publica,cadastro,assinatura_cadastro,epoca_minima,digest_esperado):
        dados=bytes_cadastro(cadastro)
        _assinatura(raiz_publica,assinatura_cadastro,dados)
        if (type(epoca_minima) is not int or cadastro.epoca<epoca_minima
                or not d.hexadecimal(digest_esperado) or d.sha(dados)!=digest_esperado):raise RecusaH("ANCORA")
        publica=bytes.fromhex(cadastro.aprovador_publico)
        if publica==raiz_publica:raise RecusaH("CADASTRO")
        self._raiz_publica=raiz_publica
        self._cadastro=cadastro
        self._assinatura_cadastro=assinatura_cadastro
        self._digest_cadastro=digest_esperado
        self._aprovacoes={}
        super().__init__({d.sha(publica):publica})
        self._conferir_cadastro()

    def _conferir_cadastro(self):
        dados=bytes_cadastro(self._cadastro)
        _assinatura(self._raiz_publica,self._assinatura_cadastro,dados)
        if d.sha(dados)!=self._digest_cadastro:raise RecusaH("ANCORA")
        _prazo(self._cadastro.emitido,self._cadastro.expira,int(time.time()))
        if d.sha(bytes.fromhex(self._cadastro.aprovador_publico)) in self._cadastro.revogadas:raise RecusaH("REVOGADA")

    def registrar_aprovacao(self,aprovacao,assinatura):
        self._conferir_cadastro()
        dados=bytes_aprovacao(aprovacao)
        _assinatura(bytes.fromhex(self._cadastro.aprovador_publico),assinatura,dados)
        if aprovacao.cadastro!=self._digest_cadastro:raise RecusaH("APROVACAO")
        _prazo(aprovacao.emitido,aprovacao.expira,int(time.time()))
        existente=self._aprovacoes.get(aprovacao.contrato)
        if existente is not None and existente!=(aprovacao,assinatura):raise RecusaH("APROVACAO")
        self._aprovacoes[aprovacao.contrato]=(aprovacao,assinatura)

    def verificar(self,contrato,assinatura,projeto,sessao,referencia,agora=None):
        self._conferir_cadastro()
        digest=super().verificar(contrato,assinatura,projeto,sessao,referencia,agora)
        aprovado=self._aprovacoes.get(digest)
        if aprovado is None:raise RecusaH("APROVACAO")
        a,sig=aprovado
        _assinatura(bytes.fromhex(self._cadastro.aprovador_publico),sig,bytes_aprovacao(a))
        _prazo(a.emitido,a.expira,int(time.time()))
        if (a.cadastro!=self._digest_cadastro or a.contrato!=digest or a.sessao!=sessao
                or a.usos!=contrato.usos or a.expira>contrato.expira
                or a.expira>self._cadastro.expira):raise RecusaH("APROVACAO")
        return digest


def resumo_pedido(contrato,cadastro,desafio):
    """Pacote revisável; não aprova, não assina e não emite capacidade."""
    digest=d.sha(d.bytes_contrato(contrato));pin=d.sha(bytes_cadastro(cadastro))
    if not d.hexadecimal(desafio):raise RecusaH("APROVACAO")
    return {"contrato_sha256":digest,"cadastro_sha256":pin,"desafio":desafio,
            "projeto":contrato.projeto,"ambiente":contrato.ambiente,
            "arquivos":contrato.arquivos,"usos":contrato.usos,
            "expira":contrato.expira,"aprovado":False,"escrita_real":False}
