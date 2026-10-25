"""Texto do WhatsApp para o "status" do sistema (só formatação: recebe `processamento.dados_status`)."""


def status(d: dict) -> str:
    google = ("conectada" + (f" ({d['conta_google']})" if d["conta_google"] else "")) if d["google_agenda"] \
        else "não conectada"
    return ("*Status do Meu Assessor*\n"
            "• WhatsApp: conectado\n"
            f"• Inteligência: {'ligada' if d['ia'] else 'desligada (falta OPENAI_API_KEY)'}\n"
            f"• Google Agenda: {google}\n"
            f"• Mensagens recebidas no histórico: {d['mensagens_recebidas']}\n"
            f"• Etapa atual: {d['etapa']}")
