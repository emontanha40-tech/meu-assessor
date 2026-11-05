from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from assessor.config import get_settings
from assessor.comum import MARCA_RESTRITA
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
    restrito: bool = False

    def __post_init__(self):
        # Compatibilidade com agentes antigos, inclusive respostas compostas.
        self.restrito = self.restrito or MARCA_RESTRITA in self.resposta


@dataclass
class Contexto:
    s: Session | None = None
    agenda: AgendaAPI | None = None  # None = Google Agenda ainda não conectada
    agora: datetime = field(default_factory=lambda: datetime.now(FUSO))
    status: str = ""
    ia: Any = None  # ProvedorIA, para executores de confirmação que precisam de IA
    avisar: Callable[[str], None] | None = None  # mensagem intermediária ("lendo o PDF…")
    planilha: Any = None  # PlanilhaAPI, ou None quando o Google não está conectado
    mensagem_id: int | None = None  # mensagem do grupo que originou o pedido
    origem: str = "texto"  # texto | audio
    historico: list[tuple[str, str]] = field(default_factory=list)  # (quem, texto), mais antiga primeiro
    canal: Any = None  # Canal do WhatsApp, para envios aprovados a terceiros (aniversários)
    enviar_arquivo: Callable[[bytes, str, str], None] | None = None  # (conteúdo, nome do arquivo, legenda) ao grupo
    permitir_restritas: bool = False  # concedido pelo servidor, nunca pela IA ou pelo cliente


DIAS_SEMANA = ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"]


def com_historico(ctx: Contexto, texto: str) -> str:
    """Mensagem atual precedida da conversa recente, para a IA entender "e amanhã?", "me refiro a hoje"…"""
    if not ctx.historico:
        return texto
    conversa = "\n".join(f"{quem}: {t}" for quem, t in ctx.historico)
    return f"Conversa recente (mais antiga primeiro):\n{conversa}\n\nMensagem atual do pastor: {texto}"


def calendario_referencia(agora: datetime, dias: int = 14, antes: int = 1) -> str:
    """Datas prontas para a IA não errar a conta do dia da semana (`antes` dias para trás, `dias` para frente)."""
    nomes = {-1: "ontem", 0: "HOJE", 1: "amanhã"}
    linhas = []
    for i in range(-antes, dias):
        d = (agora + timedelta(days=i)).date()
        rotulo = f" ({nomes[i]})" if i in nomes else ""
        linhas.append(f"{DIAS_SEMANA[d.weekday()]} {d:%d/%m/%Y} = {d.isoformat()}{rotulo}")
    return "\n".join(linhas)
