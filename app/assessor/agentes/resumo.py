"""Resumo da manhã: agenda de hoje + fechamento de ontem (vendas, gastos, lucro, ideias, tarefas)."""
from assessor.agentes import agenda, registro
from assessor.agentes.base import Contexto, tratamento


def texto_resumo(ctx: Contexto) -> str | None:
    partes = []
    if ctx.agenda is not None:
        partes.append(agenda.texto_resumo_dia(ctx))
    bloco = registro.resumo_de_ontem(ctx.s, ctx.agora.date()) if ctx.s is not None else ""
    if bloco:
        if not partes:
            partes.append(f"Bom dia, {tratamento()}! ☀️")
        partes.append(bloco)
    return "\n\n".join(partes) or None
