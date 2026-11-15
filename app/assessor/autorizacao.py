"""Decisões explícitas de autorização, independentes de HTTP, IA e banco.

Somente código confiável do servidor constrói o contexto após autenticar o ator.
O esquema atual não possui tenants: contexto sem tenant nunca autoriza operações
de tenant. Este módulo não filtra automaticamente consultas SQLAlchemy legadas.
"""
from dataclasses import dataclass
from enum import Enum
from uuid import UUID


class AcessoNegado(PermissionError):
    """Recusa genérica que não revela a existência ou o dono de um recurso."""


class Permissao(Enum):
    CONSULTAR_USUARIO = "consultar_usuario"
    ALTERAR_USUARIO = "alterar_usuario"
    CONSULTAR_TENANT = "consultar_tenant"
    ALTERAR_TENANT = "alterar_tenant"


@dataclass(frozen=True, slots=True)
class ContextoAutorizado:
    usuario_id: int
    permissoes: frozenset[Permissao]
    tenant_id: UUID | None = None

    def __post_init__(self):
        if type(self.usuario_id) is not int or self.usuario_id <= 0:
            raise ValueError("identidade de usuário inválida")
        if self.tenant_id is not None and not isinstance(self.tenant_id, UUID):
            raise ValueError("identidade de tenant inválida")
        # Não reter um conjunto mutável passado pelo chamador.
        object.__setattr__(self, "permissoes", frozenset(self.permissoes))
        if any(not isinstance(p, Permissao) for p in self.permissoes):
            raise ValueError("permissão inválida")


def _exigir(contexto: ContextoAutorizado | None, permissao: Permissao) -> ContextoAutorizado:
    if not isinstance(contexto, ContextoAutorizado) or permissao not in contexto.permissoes:
        raise AcessoNegado("acesso não autorizado")
    return contexto


def exigir_usuario(contexto: ContextoAutorizado | None, usuario_id: int,
                   permissao: Permissao = Permissao.CONSULTAR_USUARIO) -> None:
    ctx = _exigir(contexto, permissao)
    if (permissao not in (Permissao.CONSULTAR_USUARIO, Permissao.ALTERAR_USUARIO)
            or type(usuario_id) is not int or ctx.usuario_id != usuario_id):
        raise AcessoNegado("acesso não autorizado")


def exigir_tenant(contexto: ContextoAutorizado | None, tenant_id: UUID | None,
                  permissao: Permissao = Permissao.CONSULTAR_TENANT) -> None:
    ctx = _exigir(contexto, permissao)
    if (permissao not in (Permissao.CONSULTAR_TENANT, Permissao.ALTERAR_TENANT)
            or ctx.tenant_id is None or not isinstance(tenant_id, UUID) or ctx.tenant_id != tenant_id):
        raise AcessoNegado("acesso não autorizado")
