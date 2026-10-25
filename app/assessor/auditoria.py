"""Trilha de auditoria: registra a consulta (ação e escopo), nunca o conteúdo da resposta."""
from sqlalchemy.orm import Session

from assessor.models import LogAuditoria


def registrar(s: Session, acao: str, escopo: str = "", detalhe: str = "", canal: str = "whatsapp",
              usuario: str = "pastor") -> None:
    s.add(LogAuditoria(acao=acao[:60], escopo=escopo[:120], detalhe=detalhe[:255], canal=canal, usuario=usuario))
    s.commit()
