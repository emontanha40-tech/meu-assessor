"""Acesso ao aplicativo (Pastor One): senha + código de 6 dígitos (TOTP, padrão do Google Authenticator) e sessões.

- A senha nunca é guardada: só o hash scrypt com sal (biblioteca padrão do Python).
- O segredo do código de 6 dígitos fica cifrado (Fernet, SECRET_KEY) e cada código só vale uma vez.
- 5 tentativas erradas bloqueiam o login por 15 minutos (sem dizer se errou a senha ou o código).
- Sessão: só o hash do token fica no banco; expira com 2 h sem uso ou 12 h no total. Dado restrito (🔒) exige
  o código de novo a cada 10 minutos.
"""
import base64
import hashlib
import hmac
import secrets
import struct
import time
from datetime import datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session, object_session

from assessor.agentes.base import FUSO
from assessor.autorizacao import AcessoNegado, ContextoAutorizado, Permissao, exigir_usuario
from assessor.models import SessaoApp, UsuarioApp
from assessor.seguranca import cifrar, decifrar

SENHA_MINIMA = 10
MAX_FALHAS = 5
BLOQUEIO = timedelta(minutes=15)
SESSAO_OCIOSA = timedelta(hours=2)
SESSAO_MAXIMA = timedelta(hours=12)
CONFIRMACAO_RESTRITO = timedelta(minutes=10)
PASSO_TOTP = 30


# ---------------- senha ----------------

def hash_senha(senha: str) -> str:
    sal = secrets.token_bytes(16)
    h = hashlib.scrypt(senha.encode(), salt=sal, n=2 ** 14, r=8, p=1, dklen=64)
    return "scrypt$16384$8$1$" + base64.b64encode(sal).decode() + "$" + base64.b64encode(h).decode()


def senha_confere(senha: str, guardado: str) -> bool:
    try:
        _, n, r, p, sal, h = guardado.split("$")
        calc = hashlib.scrypt(senha.encode(), salt=base64.b64decode(sal), n=int(n), r=int(r), p=int(p), dklen=64)
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(calc, base64.b64decode(h))


# ---------------- código de 6 dígitos (TOTP, RFC 6238) ----------------

def novo_segredo_totp() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode().rstrip("=")


def codigo_totp(segredo_b32: str, passo: int) -> str:
    chave = base64.b32decode(segredo_b32.upper() + "=" * (-len(segredo_b32) % 8))
    h = hmac.new(chave, struct.pack(">Q", passo), hashlib.sha1).digest()
    o = h[-1] & 0x0F
    return f"{(struct.unpack('>I', h[o:o + 4])[0] & 0x7FFFFFFF) % 1_000_000:06d}"


def passo_do_codigo(segredo_b32: str, codigo: str, agora: float | None = None) -> int | None:
    """O passo de tempo em que o código vale (aceita 30 s antes ou depois, pelo relógio do celular).
    None se não vale."""
    codigo = (codigo or "").strip().replace(" ", "")
    if len(codigo) != 6 or not codigo.isdigit():
        return None
    atual = int((agora if agora is not None else time.time()) // PASSO_TOTP)
    return next((p for p in (atual, atual - 1, atual + 1) if hmac.compare_digest(codigo_totp(segredo_b32, p), codigo)),
                None)


def uri_autenticador(segredo_b32: str, nome: str) -> str:
    """Link otpauth:// para o aplicativo autenticador (também dá para digitar o segredo à mão)."""
    from urllib.parse import quote
    return f"otpauth://totp/{quote('Pastor One:' + nome)}?secret={segredo_b32}&issuer={quote('Pastor One')}"


def codigo_valido(u: UsuarioApp, codigo: str, agora: datetime) -> bool:
    """Consome o passo atomicamente na transação do chamador, sem confiar no cache ORM."""
    passo = passo_do_codigo(decifrar(u.totp_cifrado), codigo, agora.timestamp())
    if passo is None or passo <= (u.ultimo_passo_totp or 0):
        return False
    s = object_session(u)
    if s is None:
        return False
    resultado = s.execute(update(UsuarioApp).where(
        UsuarioApp.id == u.id,
        UsuarioApp.ultimo_passo_totp < passo,
        UsuarioApp.totp_cifrado == u.totp_cifrado,
        UsuarioApp.senha_hash == u.senha_hash,
    ).values(ultimo_passo_totp=passo).execution_options(synchronize_session=False))
    if resultado.rowcount != 1:
        return False
    s.expire(u, ['ultimo_passo_totp'])
    return True


# ---------------- usuário e login ----------------

def criar_usuario(s: Session, nome: str, senha: str) -> tuple[UsuarioApp, str]:
    """Cria o usuário ainda inativo e devolve o segredo do autenticador; só ativa após o primeiro código certo."""
    if len(senha) < SENHA_MINIMA:
        raise ValueError(f"a senha precisa ter pelo menos {SENHA_MINIMA} caracteres")
    segredo = novo_segredo_totp()
    u = UsuarioApp(nome=nome.strip()[:80], senha_hash=hash_senha(senha), totp_cifrado=cifrar(segredo), ativo=False)
    s.add(u)
    s.commit()
    return u, segredo


def _local(d: datetime | None) -> datetime | None:
    if d is None:
        return None
    return d.replace(tzinfo=FUSO) if d.tzinfo is None else d.astimezone(FUSO)


def login(s: Session, nome: str, senha: str, codigo: str, agora: datetime | None = None) -> str | None:
    """Devolve o token da sessão (só o hash fica no banco) ou None. A mensagem de erro é sempre a mesma."""
    agora = agora or datetime.now(FUSO)
    u = s.scalar(select(UsuarioApp).where(UsuarioApp.nome == nome.strip(), UsuarioApp.ativo))
    if u is None:
        senha_confere(senha, hash_senha("tempo-constante"))  # não deixa descobrir quem existe pelo tempo
        return None
    if (bloq := _local(u.bloqueado_ate)) is not None and bloq > agora:
        return None
    if not (senha_confere(senha, u.senha_hash) and codigo_valido(u, codigo, agora)):
        u.falhas = (u.falhas or 0) + 1
        if u.falhas >= MAX_FALHAS:
            u.bloqueado_ate, u.falhas = agora + BLOQUEIO, 0
        s.commit()
        return None
    u.falhas, u.bloqueado_ate = 0, None
    token = secrets.token_urlsafe(32)
    s.add(SessaoApp(usuario_id=u.id, token_hash=_hash_token(token), criada_em=agora, ultimo_uso=agora,
                    confirmado_em=agora))
    s.commit()
    return token


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def sessao(s: Session, token: str | None, agora: datetime | None = None) -> SessaoApp | None:
    """A sessão válida desse token (e renova o "último uso"), ou None."""
    if not token:
        return None
    agora = agora or datetime.now(FUSO)
    se = s.scalar(select(SessaoApp).where(SessaoApp.token_hash == _hash_token(token), SessaoApp.encerrada.is_(False)))
    if se is None or agora - _local(se.criada_em) >= SESSAO_MAXIMA or agora - _local(se.ultimo_uso) >= SESSAO_OCIOSA:
        return None
    if contexto_da_sessao(s, se) is None:
        return None
    se.ultimo_uso = agora
    s.commit()
    return se


def contexto_da_sessao(s: Session, se: SessaoApp) -> ContextoAutorizado | None:
    """Emite identidade pelo vínculo persistido, sem confiar em IDs da requisição.

    O tenant permanece ausente até existir vínculo persistido e homologado.
    Reconsulta o estado do usuário, inclusive se ele já estiver no cache ORM.
    Validade temporal e token são verificados por sessao() antes desta função.
    """
    u = s.scalar(select(UsuarioApp).where(UsuarioApp.id == se.usuario_id)
                 .execution_options(populate_existing=True))
    if se.encerrada or u is None or not u.ativo:
        return None
    return ContextoAutorizado(usuario_id=u.id, permissoes=frozenset({
        Permissao.CONSULTAR_USUARIO, Permissao.ALTERAR_USUARIO}))


def consultar_sessao_autorizada(s: Session, contexto: ContextoAutorizado | None,
                               sessao_id: int) -> SessaoApp | None:
    """Consulta filtrada por proprietário; recurso alheio e inexistente são indistintos."""
    if not isinstance(contexto, ContextoAutorizado):
        raise AcessoNegado("acesso não autorizado")
    exigir_usuario(contexto, contexto.usuario_id)
    return s.scalar(select(SessaoApp).where(SessaoApp.id == sessao_id,
                                           SessaoApp.usuario_id == contexto.usuario_id))


def encerrar_sessao_autorizada(s: Session, contexto: ContextoAutorizado | None,
                              sessao_id: int) -> bool:
    """Encerra somente sessão do ator; não grava nada se o recurso não pertence a ele."""
    if not isinstance(contexto, ContextoAutorizado):
        raise AcessoNegado("acesso não autorizado")
    exigir_usuario(contexto, contexto.usuario_id, Permissao.ALTERAR_USUARIO)
    se = consultar_sessao_autorizada(s, contexto, sessao_id)
    if se is None:
        return False
    encerrar(s, se)
    return True


def confirmado_recentemente(se: SessaoApp, agora: datetime | None = None) -> bool:
    agora = agora or datetime.now(FUSO)
    return se.confirmado_em is not None and agora - _local(se.confirmado_em) <= CONFIRMACAO_RESTRITO


def confirmar(s: Session, se: SessaoApp, codigo: str, agora: datetime | None = None) -> bool:
    """Reconfirma o código para liberar dado restrito por CONFIRMACAO_RESTRITO."""
    agora = agora or datetime.now(FUSO)
    if contexto_da_sessao(s, se) is None:
        return False
    u = s.get(UsuarioApp, se.usuario_id)
    if not codigo_valido(u, codigo, agora):
        s.commit()
        return False
    se.confirmado_em = agora
    s.commit()
    return True


def encerrar(s: Session, se: SessaoApp) -> None:
    se.encerrada = True
    s.commit()
