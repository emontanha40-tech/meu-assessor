"""Texto do WhatsApp para o painel das automações (só formatação: recebe `automacoes.dados_painel`)."""
from datetime import datetime

STATUS = {"sucesso": "ok", "falha": "falhou", "em_andamento": "rodando"}


def _quando(iso: str, agora: datetime) -> str:
    d = datetime.fromisoformat(iso)
    return f"hoje {d:%H:%M}" if d.date() == agora.date() else f"{d:%d/%m %H:%M}"


def painel(d: dict) -> str:
    agora = datetime.fromisoformat(d["agora"])
    linhas = ["⚙️ *Automações*"]
    for a in d["automacoes"]:
        icone = "✅" if a["ativa"] else "⏸️"
        linhas.append(f"\n{icone} *{a['nome']}* — {a['frequencia']}")
        if not a["ativa"]:
            linhas.append("   pausada" + (f": {a['motivo_pausa']}" if a["motivo_pausa"] else ""))
        u = a["ultima"]
        if u:
            manual = " (pedido seu)" if u["origem"] == "manual" else ""
            linhas.append(f"   última: {_quando(u['inicio'], agora)} · {STATUS.get(u['status'], u['status'])}{manual}"
                          + (f" · {u['resultado']}" if u["resultado"] else ""))
        else:
            linhas.append("   ainda não rodou desde que o controle começou")
        if a["falhas_hoje"]:
            linhas.append(f"   ❌ falhas hoje: {a['falhas_hoje']} de {d['max_tentativas']}")
    linhas.append("\n_Comandos: pausar automação resumo · retomar automação resumo · reexecutar resumo_")
    return "\n".join(linhas)
