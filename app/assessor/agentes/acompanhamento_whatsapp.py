"""Texto do WhatsApp para visitas e estudos (só formatação: recebe o que `acompanhamento.dados_*` devolve)."""
from datetime import date

ICONE = {"visita": "🏠", "enfermo": "🙏", "aconselhamento": "🤝", "outro": "🗒️"}
MAX_LISTA = 30  # visitas por mensagem no grupo (as mais recentes); os dados trazem todas


def _dm(iso: str, formato: str = "%d/%m") -> str:
    return date.fromisoformat(iso).strftime(formato)


def visitas_periodo(d: dict) -> str:
    titulo = f"*Visitas de {_dm(d['inicio'])} a {_dm(d['fim'])}*"
    if not d["total"]:
        return f"{titulo}\nNenhuma visita registrada nesse período."
    linhas = [f"{titulo} — {d['total']}", " · ".join(f"{p['igreja']}: {p['total']}" for p in d["por_igreja"]), ""]
    linhas += [f"#{v['id']} {_dm(v['data'])} {ICONE.get(v['tipo'], '🏠')} {v['pessoa']}"
               + (f" — {v['resumo']}" if v["resumo"] else "") + (" 🔒" if v["tem_detalhes"] else "")
               for v in d["visitas"][-MAX_LISTA:]]
    if any(v["tem_detalhes"] for v in d["visitas"]):
        linhas.append("\n🔒 = tem detalhes com sigilo (\"detalhes da visita 3\").")
    return "\n".join(linhas)


def detalhes_visita(d: dict) -> str:
    if not d["existe"]:
        return "Não achei essa visita. Manda \"visitas do mês\" pra ver os números."
    if not d["detalhes"]:
        return f"A visita #{d['id']} ({d['pessoa']}, {_dm(d['data'])}) não tem detalhes guardados."
    return f"🔒 *Visita #{d['id']}* — {d['pessoa']}, {_dm(d['data'])}\n{d['detalhes']}"


def sem_visita(d: dict, limite: int = 15) -> str:
    onde = f" em {d['igreja']}" if d["igreja"] else ""
    linhas = [f"*Quem está há mais tempo sem visita{onde}*"]
    for p in d["pessoas"][:limite]:
        quando = (f"última {_dm(p['ultima'], '%d/%m/%Y')} ({p['dias']} dias)" if p["ultima"]
                  else "sem visita registrada")
        igreja = f" ({p['igreja']})" if d["por_igreja"] else ""
        situacao = f" · {p['situacao']}" if p["situacao"] else ""
        linhas.append(f"• {p['nome']}{igreja} — {quando}{situacao}")
    if not d["ha_visitas"]:
        linhas.append("\nAinda não há visitas registradas: conta a partir de quando você começar a me contar "
                      "as visitas.")
    return "\n".join(linhas)


def estudos(d: dict) -> str:
    if not d["total"]:
        return ("Nenhum estudo bíblico registrado ainda. Fala assim: \"comecei estudo com o João, "
                "série Está Escrito\".")
    linhas = [f"*Estudos bíblicos* — {d['em_andamento']} em andamento"]
    for e in d["abertos"]:
        total = f"/{e['total_licoes']}" if e["total_licoes"] else ""
        pausa = " (pausado)" if e["status"] == "pausado" else ""
        serie = f" · {e['serie']}" if e["serie"] else ""
        linhas.append(f"• {e['interessado']} — lição {e['licao']}{total}{serie}{pausa}")
    fechados = [f"{n} {nome}" for st, nome in (("concluido", "concluídos"), ("batismo", "para batismo"),
                                               ("desistiu", "encerrados")) if (n := d["encerrados"][st])]
    if fechados:
        linhas.append("\nAlém disso: " + ", ".join(fechados) + ".")
    return "\n".join(linhas)


def relatorio(d: dict) -> str:
    v, e, m = d["visitas"], d["estudos"], d["membros"]
    linhas = [f"📊 *Relatório pastoral — {_dm(d['inicio'])} a {_dm(d['fim'], '%d/%m/%Y')}*", "",
              f"🏠 *Visitas:* {v['total']}"]
    if v["total"]:
        linhas.append("   " + " · ".join(f"{t['tipo']}: {t['total']}" for t in v["por_tipo"]))
        linhas.append("   " + " · ".join(f"{i['igreja']}: {i['total']}" for i in v["por_igreja"]))
    linhas += ["", f"📖 *Estudos bíblicos:* {e['em_andamento']} em andamento · {e['comecaram']} começaram no "
                   f"período · {e['concluidos']} concluídos · {e['para_batismo']} para batismo"]
    linhas += ["", f"👥 *Membros (cadastro ACMS):* {m['total']}",
               "   " + " · ".join(f"{c['classificacao']}: {c['total']}" for c in m["por_classificacao"])]
    linhas.append("\n_Dados oficiais: cadastro do ACMS. Visitas e estudos: o que você registrou comigo._")
    return "\n".join(linhas)
