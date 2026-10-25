"""Texto do WhatsApp para o resumo mensal de um boletim (só formatação: recebe `leituras.dados_resumo`)."""
from assessor.comum import mes_extenso
from assessor.indicadores.catalogo import BOLETINS


def _num(v: float | None, casas: int = 1) -> str:
    if v is None:
        return "—"
    return (f"{v:.{casas}f}".rstrip("0").rstrip(".") if casas else f"{v:.0f}").replace(".", ",")


def resumo(d: dict) -> str:
    out = [f"📊 *{BOLETINS[d['boletim']]} — {mes_extenso(d['periodo'])}*"]
    if g := d["geral"]:
        nivel = f" (nível {g['nivel']})" if g["nivel"] is not None else ""
        partes = [f"*{_num(g['pontos'], 0)} pontos*", f"{g['monte']}{nivel}" if g["monte"] else ""]
        if g["variacao_mes"] is not None:
            partes.append(f"{g['variacao_mes']:+d} no mês")
        if g["variacao_12m"] is not None:
            partes.append(f"{g['variacao_12m']:+d} em 12 meses")
        out.append("Distrito: " + " · ".join(p for p in partes if p))
    out.append("")
    for i in d["indicadores"]:
        if i["valor"] is None:
            out.append(f"• {i['nome']}: sem número no boletim")
            continue
        pessoas = f" ({i['pessoas']})" if i["pessoas"] is not None else ""
        if i["pontos_pela_formula"]:
            pts = f" — ≈{i['pontos']} pts (pela fórmula)"
        else:
            pts = f" — {i['pontos']} pts" if i["pontos"] is not None else ""
        if i["variacao_pontos"] is not None:
            pts += f" ({i['variacao_pontos']:+d})"
        meta = ""
        if i["meta"] is not None:
            meta = f" · meta {_num(i['meta'])}% {'✅' if i['valor'] >= i['meta'] else '⚠️'}"
        out.append(f"• {i['nome']}: {_num(i['valor'])}%{pessoas}{pts}{meta}")
    if d["mais_pontos_a_ganhar"]:
        out += ["", "🎯 *Onde há mais pontos a ganhar:* " + ", ".join(
            f"{f['nome']} ({'≈' if f['pela_formula'] else ''}{f['pontos']})" for f in d["mais_pontos_a_ganhar"])]
    if d["igrejas"]:
        out += ["", "⛪ *Igrejas:*"]
        for v in d["igrejas"]:
            partes = [f"{v['pontos']} pts" if v["pontos"] is not None else "",
                      v["monte"] or (f"nível {v['nivel']}" if v["nivel"] is not None else "")]
            var = f" ({v['variacao_mes']:+d} no mês)" if v["variacao_mes"] is not None else ""
            out.append(f"• {v['nome']}: {' · '.join(p for p in partes if p) or '—'}{var}")
    if d["comunhao_missao_zeradas"]:
        out += ["", "⚠️ Comunhão/Missão em 0% (provável chamada da ES não lançada): "
                + ", ".join(d["comunhao_missao_zeradas"])]
    return "\n".join(out)
