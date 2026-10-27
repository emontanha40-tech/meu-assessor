"""Texto do WhatsApp para a fidelidade (só formatação: recebe o que `fidelidade.dados_*` devolve)."""
from assessor.comum import MARCA_RESTRITA, MESES, mes_curto

TIPOS = {"dizimo": "dízimo", "oferta": "oferta"}
NO_NA = {"dizimo": "no dízimo", "oferta": "na oferta"}
NENHUM = {"dizimo": "não dizimistas", "oferta": "não ofertantes"}
SINGULAR = (("recorrentes", "recorrente", "recorrentes"), ("sazonais", "sazonal", "sazonais"),
            ("pontuais", "pontual", "pontuais"))
CATEGORIA = {"recorrentes": "recorrente (8 a 12 meses)", "sazonais": "sazonal (4 a 7 meses)",
             "pontuais": "pontual (1 a 3 meses)"}
NOTA = ("_Recorrente = 8 a 12 dos 12 meses · sazonal = 4 a 7 · pontual = 1 a 3 (faixas do Power BI). "
        "Regular (4+ meses) é a régua de membros engajados no 7Mount. Sem valores._")


def categorias(f: dict, tipo: str) -> str:
    """"52 recorrentes · 26 sazonais · 16 pontuais · 42 não dizimistas" (as que forem zero ficam de fora)."""
    partes = [f"{f[k]} {plural if f[k] > 1 else um}" for k, um, plural in SINGULAR if f[k]]
    if f["nenhum"]:
        partes.append(f"{f['nenhum']} {NENHUM[tipo] if f['nenhum'] > 1 else NENHUM[tipo][:-1]}")
    return " · ".join(partes) or "ninguém"


def faixa(meses: int, categoria: str, tipo: str = "dizimo") -> str:
    return CATEGORIA.get(categoria) or ("não dizimista" if tipo == "dizimo" else "sem oferta registrada")


def janela(periodo: str) -> str:
    """Os 12 meses que terminam no período: "2026-09" → "out/25 a set/26"."""
    ano, mes = map(int, periodo.split("-"))
    ini_mes, ini_ano = (mes % 12) + 1, ano - 1 if mes < 12 else ano
    return f"{MESES[ini_mes - 1][:3]}/{str(ini_ano)[2:]} a {MESES[mes - 1][:3]}/{str(ano)[2:]}"


def _linha(f: dict, tipo: str) -> str:
    pct = round(100 * f["regulares"] / f["total"]) if f["total"] else 0
    return f"{categorias(f, tipo)} · de {f['total']} (regulares 4+: {f['regulares']}, {pct}%)"


def por_igreja(d: dict) -> str:
    if d["periodo"] is None:
        return f"Ainda não tenho os dados de fidelidade {NO_NA[d['tipo']]}. Eles vêm do relatório do ACMS."
    linhas = [f"{MARCA_RESTRITA} *Fidelidade {NO_NA[d['tipo']]} — {d['onde']}* ({janela(d['periodo'])}, ACMS)"]
    for i in d["igrejas"]:
        linhas.append(f"\n⛪ *{i['nome']}*: {_linha(i, d['tipo'])}")
        linhas += [f"   • {c['classe']}: {_linha(c, d['tipo'])}" for c in i["classes"]]
    if d["distrito"]:
        linhas.append(f"\n*Distrito*: {_linha(d['distrito'], d['tipo'])}")
    linhas.append("\n" + NOTA)
    return "\n".join(linhas)


def _reais(v: str) -> str:
    inteiro, _, cent = f"{float(v):,.2f}".partition(".")
    return f"R$ {inteiro.replace(',', '.')},{cent}"


def pessoa(d: dict) -> str:
    """🔒 Uma pessoa: regularidade e, se o relatório mensal foi importado, mês a mês com o valor.
    Curto e com espaço (regra do pastor): um bloco por tipo, um mês por linha."""
    if not d["achados"]:
        return f"Não achei ninguém com \"{d['pedido']}\" no cadastro."
    if d["achados"] > 1:
        opcoes = "\n".join(f"• {o['nome']} ({o['igreja']})" for o in d["opcoes"])
        mais = f"\n… e mais {d['achados'] - 10}. Me diga o sobrenome." if d["achados"] > 10 else ""
        return f"Achei {d['achados']} pessoas com \"{d['pedido']}\". De qual você quer a fidelidade?\n{opcoes}{mais}"
    p = d["pessoa"]
    blocos = [f"{MARCA_RESTRITA} *{p['nome']}* — {p['igreja']} · {p['classe']}"]
    icone = {"dizimo": "💰", "oferta": "🙏"}
    for r in d["registros"]:
        titulo = (f"{icone.get(r['tipo'], '•')} *{TIPOS[r['tipo']].capitalize()}* — {r['meses']} de 12 meses · "
                  f"{CATEGORIA.get(r['categoria'], 'sem registro')}")
        if r.get("mensal"):  # curto: só os meses com valor; os demais numa linha só
            com = [m for m in r["mensal"] if m["valor"]]
            janela_txt = f"{mes_curto(r['mensal'][0]['periodo'])} a {mes_curto(r['mensal'][-1]['periodo'])}"
            linhas = [f"• {mes_curto(m['periodo'])} — {_reais(m['valor'])}" for m in com]
            sem = len(r["mensal"]) - len(com)
            if not com:
                linhas = [f"Nenhum lançamento de {janela_txt}."]
            elif sem:
                linhas.append(f"_Sem lançamento nos outros {sem} meses ({janela_txt})._")
            blocos.append(titulo + "\n" + "\n".join(linhas))
        else:
            blocos.append(f"{titulo} ({janela(r['periodo'])})\n_Valores mês a mês: ainda não importados do ACMS._")
    if not d["registros"]:
        blocos.append("Sem dado de fidelidade importado para esta pessoa.")
    blocos.append("_🔒 Só para o pastor. Fonte: ACMS._")
    return "\n\n".join(blocos)
