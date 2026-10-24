"""Confirmação explícita para ações sensíveis (IA-003): nada é criado/alterado sem um 'sim'."""
import re
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from assessor.models import ConfirmacaoPendente

SIM = {"sim", "s", "confirmo", "confirma", "pode", "pode sim", "ok", "isso", "claro", "manda", "pode criar", "beleza"}
NAO = {"não", "nao", "n", "cancela", "cancelar", "deixa", "esquece", "não precisa", "nao precisa"}


def _utc(dt: datetime) -> datetime:
    """Normaliza para UTC. Datas sem fuso (vindas do banco) já estão em UTC, pois só gravamos em UTC."""
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


def classificar_resposta(texto: str) -> str | None:
    t = re.sub(r"[!.?,]+$", "", texto.strip().lower()).strip()
    if t in SIM:
        return "sim"
    if t in NAO:
        return "nao"
    return None


def criar(s: Session, acao: str, payload: dict, agora: datetime, minutos: int = 30) -> ConfirmacaoPendente:
    for antiga in s.scalars(select(ConfirmacaoPendente).where(ConfirmacaoPendente.status == "pendente")):
        antiga.status = "expirada"  # só vale a pergunta mais recente
    c = ConfirmacaoPendente(acao=acao, payload=payload, expira_em=_utc(agora) + timedelta(minutes=minutos))
    s.add(c)
    s.commit()
    return c


def pendente(s: Session, agora: datetime) -> ConfirmacaoPendente | None:
    c = s.scalar(select(ConfirmacaoPendente).where(ConfirmacaoPendente.status == "pendente")
                 .order_by(ConfirmacaoPendente.id.desc()))
    if c is None:
        return None
    if _utc(c.expira_em) < _utc(agora):
        c.status = "expirada"
        s.commit()
        return None
    return c
