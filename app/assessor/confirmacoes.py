"""Confirmação explícita para ações sensíveis (IA-003): nada é criado/alterado sem um 'sim'."""
import re
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from assessor.models import ConfirmacaoPendente

SIM = {"sim", "s", "confirmo", "confirma", "pode", "pode sim", "ok", "isso", "claro", "manda", "pode criar", "beleza",
       "sim pode", "pode mandar", "manda ver", "pode fazer", "isso mesmo", "com certeza", "positivo", "tá bom",
       "ta bom", "ok pode", "pode enviar", "pode marcar", "sim por favor", "sim pode mandar", "fechado", "bora"}
NAO = {"não", "nao", "n", "cancela", "cancelar", "deixa", "esquece", "não precisa", "nao precisa", "não manda",
       "nao manda", "cancela isso", "deixa pra lá", "deixa pra la", "negativo", "não obrigado", "nao obrigado",
       "agora não", "agora nao"}


def _utc(dt: datetime) -> datetime:
    """Normaliza para UTC. Datas sem fuso (vindas do banco) já estão em UTC, pois só gravamos em UTC."""
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


def classificar_resposta(texto: str) -> str | None:
    t = texto.strip().lower()
    t = re.sub(r"^(meu\s+)?assessor[\s,:!.-]*", "", t)  # vocativo comum no áudio
    t = re.sub(r"[!.?,;…]+", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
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
