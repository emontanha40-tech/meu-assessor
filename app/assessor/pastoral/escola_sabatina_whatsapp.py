"""Texto do WhatsApp para a Escola Sabatina (só formatação: recebe o que `escola_sabatina.dados_*` devolve)."""
from assessor.comum import MARCA_RESTRITA, mes_extenso, pct


def resumo(d: dict) -> str:
    if d["tipo"] == "sem_dados":
        return f"Ainda não tenho a Escola Sabatina de {d['onde']}. Ela vem do relatório de Presença do Minha ES."
    if d["tipo"] == "igreja_powerbi":
        return (f"📖 *Escola Sabatina — {d['igreja'] or 'distrito'}* ({mes_extenso(d['periodo'])}, Power BI Integrados)\n"
                f"✅ Presença: *{pct(d['presenca'])}* · Participação: *{pct(d['participacao'])}*\n"
                f"_A lista por pessoa vem do Minha ES; a conta do pastor abre só Cornélio Procópio._")
    if d["tipo"] == "distrito_powerbi":
        linhas = [f"📖 *Escola Sabatina — distrito por igreja* ({mes_extenso(d['periodo'])}, Power BI Integrados)",
                  f"Distrito: presença *{pct(d['distrito']['presenca'])}* · participação "
                  f"*{pct(d['distrito']['participacao'])}*", "", "_(presença · participação)_"]
        linhas += [f"• {i['nome']}: {pct(i['presenca'])} · {pct(i['participacao'])}" for i in d["igrejas"]]
        if d["com_lista"]:
            linhas.append(f"\n📋 Lista por pessoa (Minha ES): {', '.join(d['com_lista'])}. Peça \"Escola Sabatina de "
                          f"{d['com_lista'][0]}\" para o detalhe.")
        return "\n".join(linhas)
    n, fx = d["matriculados"], d["faixas"]
    linhas = [f"📖 *Escola Sabatina — {', '.join(d['igrejas'])}* ({mes_extenso(d['periodo'])}, Minha ES)",
              f"👥 {n} matriculados ({d['batizados']} batizados, {d['interessados']} interessados)",
              f"✅ Presença no mês: {d['vieram']} vieram ao menos uma vez ({round(100 * d['vieram'] / n) if n else 0}%) · "
              f"todos os sábados: {fx['100']} · 3/4: {fx['75']} · metade: {fx['50']} · 1/4: {fx['25']} · "
              f"nenhum: {fx['0']}",
              f"📘 Com lição: {d['com_licao']} · assinatura: {d['assinatura']} · amigo de fé: {d['amigo_fe']}",
              f"🤝 Discipulando: {d['discipulando']} · estudo bíblico: {d['estudo_biblico']}"]
    if not d["discipulando"] and not d["estudo_biblico"]:
        linhas.append("⚠️ Ninguém marcado como discipulando ou com estudo bíblico no mês: confira se os professores "
                      "lançaram esses relatos no cartão/quiz.")
    if d["sem_ligacao"]:
        linhas.append(f"_{d['sem_ligacao']} nomes do Minha ES não batem com o cadastro do ACMS (interessados ou grafia "
                      "diferente)._")
    return "\n".join(linhas)


def pessoa(d: dict) -> str:
    if d["periodo"] is None:
        return "Ainda não tenho dados da Escola Sabatina."
    if not d["achados"]:
        return f"Não achei \"{d['pedido']}\" na Escola Sabatina de {mes_extenso(d['periodo'])}."
    if d["achados"] > 1:
        return (f"Achei {d['achados']} pessoas com \"{d['pedido']}\" na Escola Sabatina. De qual?\n"
                + "\n".join(f"• {n}" for n in d["opcoes"]))
    r = d["pessoa"]
    sim = lambda v: "sim" if v else "não"  # noqa: E731
    return (f"{MARCA_RESTRITA} *{r['nome']}* — Escola Sabatina ({mes_extenso(d['periodo'])})\n"
            f"• Presença: *{r['presenca']}%* dos sábados · lição: {sim(r['tem_licao'])} · "
            f"assinatura: {sim(r['assinatura'])}\n"
            f"• Discipulando: {sim(r['discipulando'])} · estudo bíblico: {sim(r['estudo_biblico'])} · "
            f"amigo de fé: {sim(r['amigo_fe'])}\n_Fonte: Minha ES._")


def revisar_classificacao(d: dict) -> str:
    cs = d["candidatos"]
    if not cs:
        return f"Ninguém fora de \"Frequente\" com sinais de frequência em {d['onde']}."
    linhas = [f"{MARCA_RESTRITA} *Revisar classificação — {d['onde']}* ({len(cs)} pessoas)",
              "Fora de \"Frequente\" no ACMS, mas vêm à ES (metade dos sábados ou mais) e/ou dizimam 4+ meses:"]
    for c in cs:
        sinais = ([f"ES {c['es_presenca']}%"] if c["es_presenca"] is not None else []) \
            + ([f"dízimo {c['dizimo_meses']}/12"] if c["dizimo_meses"] is not None else [])
        ig = f" ({c['igreja']})" if d["por_igreja"] else ""
        linhas.append(f"• {c['nome']}{ig} · {c['situacao']} · {' · '.join(sinais)}")
    linhas.append("_Se de fato frequentam, atualizar para Frequente no ACMS sobe o indicador de engajados._")
    return "\n".join(linhas)
