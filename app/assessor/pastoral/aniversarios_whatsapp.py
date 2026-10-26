"""Texto do WhatsApp para os aniversários (só formatação: recebe o que `aniversarios.dados_*` devolve)."""
from datetime import date

from assessor.comum import telefone_legivel

ROTULO = {"enviado": "✅ enviado", "pulado": "⏭️ pulado", "erro": "⚠️ não foi"}


def lista_do_dia(d: dict) -> str:
    """A mensagem padrão aparece uma vez; só os textos trocados com 'mudar' aparecem na pessoa."""
    dia = date.fromisoformat(d["data"])
    linhas = [f"🎂 *Aniversariantes de hoje ({dia:%d/%m})*", ""]
    for p in d["propostas"]:
        situacao = f" — {ROTULO[p['status']]}" if p["status"] in ROTULO else ""
        if p["sem_whatsapp"]:
            situacao = " — ⚠️ número sem WhatsApp: ligue ou fale pessoalmente"
        linhas.append(f"*{p['ordem']}. {p['nome']}* ({p['igreja']}, {p['idade']} anos){situacao}")
        if p["texto_proprio"]:
            linhas.append(f"   ✏️ texto próprio: {p['texto_proprio']}")
        elif p["status"] == "escolher" and p.get("motivo_escolha") == "numero_diferente":
            linhas.append("   O número do cadastro do ACMS é diferente do seu contato. Qual usar?")
            for i, s in enumerate(p["sugestoes"]):
                rotulo = f"seu contato \"{s['nome_contato']}\"" if i == 0 else s["nome_contato"]
                recomendado = " (recomendado)" if i == 0 else ""
                linhas.append(f"   {s['letra']}) {rotulo} — {telefone_legivel(s['numero'])}{recomendado}")
            linhas.append(f"   Responde *usar {p['ordem']}a* (seu contato) ou *usar {p['ordem']}b* (cadastro)")
        elif p["status"] == "escolher":
            linhas.append("   O número do cadastro não tem WhatsApp. É algum destes contatos seus?")
            linhas += [f"   {s['letra']}) {s['nome_contato']} — {telefone_legivel(s['numero'])}"
                       for s in p["sugestoes"]]
            linhas.append(f"   Responde *usar {p['ordem']}a* (ou *usar {p['ordem']} nenhum*)")
    for p in d["sem_celular"]:
        linhas.append(f"• {p['nome']} ({p['igreja']}, {p['idade']} anos) — sem celular: ligue ou fale pessoalmente")
    for p in d["sem_whatsapp"]:
        linhas.append(f"• {p['nome']} ({p['igreja']}, {p['idade']} anos) — o número do cadastro não tem "
                      "WhatsApp: ligue ou fale pessoalmente")
    if d["pendentes"]:
        linhas += ["", "📝 *Mensagem* (vai com o primeiro nome de cada um):", "", d["modelo"], "",
                   "Nada é enviado sem você mandar. Responde:",
                   "• *enviar 1 2* (ou *enviar todos*)\n• *pular 2*\n• *mudar 1: seu texto*"]
    return "\n".join(linhas)


def semana(d: dict) -> str:
    hoje = date.fromisoformat(d["hoje"])
    if not d["aniversariantes"]:
        return f"Ninguém faz aniversário nos próximos {d['dias']} dias."
    linhas = [f"🎂 *Aniversariantes dos próximos {d['dias']} dias*"]
    for a in d["aniversariantes"]:
        dia = date.fromisoformat(a["data"])
        quando = "hoje" if dia == hoje else "amanhã" if (dia - hoje).days == 1 else f"{dia:%d/%m}"
        linhas.append(f"• {quando}: {a['nome']} ({a['igreja']}, faz {a['idade']})")
    return "\n".join(linhas)
