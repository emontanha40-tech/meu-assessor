"""Texto do WhatsApp para o "status" do sistema (só formatação: recebe `processamento.dados_status`)."""
from datetime import date


def status(d: dict) -> str:
    google = ("conectada" + (f" ({d['conta_google']})" if d["conta_google"] else "")) if d["google_agenda"] \
        else "não conectada"
    a = d["automacoes"]
    automacoes = f"{a['ativas']} ativas" + (f" · {a['pausadas']} pausadas" if a["pausadas"] else "") \
        + (f" · ⚠️ {a['falhas_hoje']} falhas hoje" if a["falhas_hoje"] else " · nenhuma falha hoje")
    custo = f"US$ {d['custo_ia_hoje_usd']:.4f}".replace(".", ",")
    copia = f"{date.fromisoformat(d['ultima_copia']):%d/%m/%Y}" if d["ultima_copia"] else "⚠️ nenhuma encontrada"
    return ("*Status do Meu Assessor*\n"
            "• WhatsApp: conectado\n"
            f"• Inteligência: {'ligada' if d['ia'] else 'desligada (falta OPENAI_API_KEY)'}\n"
            f"• Google Agenda: {google}\n"
            f"• Automações: {automacoes} (detalhes: *automações*)\n"
            f"• Custo da IA hoje: {custo} (detalhes: *custo da IA*)\n"
            f"• Última cópia do banco: {copia}\n"
            f"• Mensagens recebidas no histórico: {d['mensagens_recebidas']}")
