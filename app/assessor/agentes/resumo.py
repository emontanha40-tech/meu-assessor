"""Resumo da manhã: agenda de hoje + fechamento de ontem (vendas, gastos, lucro, ideias, tarefas) + alertas."""
from assessor import alertas, alertas_whatsapp
from assessor.agentes import agenda, registro
from assessor.agentes.base import Contexto, tratamento


def texto_resumo(ctx: Contexto) -> str | None:
    partes = []
    if ctx.agenda is not None:
        partes.append(agenda.texto_resumo_dia(ctx))
    blocos = []
    if ctx.s is not None:
        blocos.append(registro.resumo_de_ontem(ctx.s, ctx.agora.date()))
        # alertas ligados (aprovado pelo pastor em 26/10/2026); uma falha aqui não derruba o resumo
        try:
            blocos.append(alertas_whatsapp.bloco_resumo(alertas.dados_alertas(ctx.s, ctx.agora)))
        except Exception:  # noqa: BLE001
            ctx.s.rollback()
    blocos = [b for b in blocos if b]
    if blocos and not partes:
        partes.append(f"Bom dia, {tratamento()}! ☀️")
    partes += blocos
    return "\n\n".join(partes) or None
