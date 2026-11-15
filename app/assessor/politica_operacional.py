"""Política de efeitos externos aplicada antes dos pontos operacionais.

Não configura o Guardião Matrix nem substitui isolamento de rede.
"""
from dataclasses import dataclass
from enum import Enum


class Efeito(str, Enum):
    AGENDADOR = "agendador"
    WHATSAPP = "whatsapp"
    OAUTH = "oauth"
    IA = "ia"
    INTEGRACAO = "integracao"
    ROTINA = "rotina"


class OperacaoNaoAutorizada(RuntimeError):
    pass


@dataclass(frozen=True)
class PoliticaOperacional:
    modo: str = "homologacao"
    permissoes: frozenset[Efeito] = frozenset()

    def __post_init__(self):
        if self.modo not in ("homologacao", "producao"):
            raise ValueError("modo operacional inválido")
        # Não aceitar strings, conjuntos mutáveis ou efeitos desconhecidos.
        if type(self.permissoes) is not frozenset or any(
            type(p) is not Efeito for p in self.permissoes
        ):
            raise ValueError("permissões operacionais inválidas")
        if self.modo == "homologacao" and self.permissoes:
            raise ValueError("homologação não permite efeitos externos")

    def exigir(self, efeito: Efeito) -> None:
        if (type(efeito) is not Efeito or self.modo != "producao"
                or efeito not in self.permissoes):
            raise OperacaoNaoAutorizada("efeito operacional não autorizado")


def exigir_efeito(efeito: Efeito) -> None:
    # Import local evita ciclo Settings -> política -> Settings.
    from assessor.config import get_settings
    get_settings().politica_operacional().exigir(efeito)


def efeito_permitido(efeito: Efeito) -> bool:
    try:
        exigir_efeito(efeito)
    except OperacaoNaoAutorizada:
        return False
    return True
