from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from assessor.config import get_settings
from assessor.google.calendar import AgendaAPI

FUSO = ZoneInfo("America/Sao_Paulo")


def tratamento() -> str:
    """Como o assessor chama o pastor: "pastor Eduardo" ou, sem nome configurado, "pastor"."""
    nome = get_settings().pastor_nome.strip()
    return f"pastor {nome}" if nome else "pastor"


@dataclass
class Resultado:
    intencao: str
    resposta: str
    agente: str = "coordenador"


@dataclass
class Contexto:
    s: Session | None = None
    agenda: AgendaAPI | None = None  # None = Google Agenda ainda não conectada
    agora: datetime = field(default_factory=lambda: datetime.now(FUSO))
    status: str = ""
    ia: Any = None  # ProvedorIA, para executores de confirmação que precisam de IA
    avisar: Callable[[str], None] | None = None  # mensagem intermediária ("lendo o PDF…")
