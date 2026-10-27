"""Texto do WhatsApp para os dados do painel (ficha da igreja e visão do distrito).

Só formatação: recebe o que `painel.dados_*` devolve e monta a mensagem do grupo. Nada de banco aqui, para que
o aplicativo use os mesmos dados com a sua própria tela.
"""
from datetime import date

from assessor.comum import MESES, mes_curto, pct
from assessor.indicadores.catalogo import BOLETINS
from assessor.mordomia.fidelidade_whatsapp import categorias

CLASSES = (("frequentes", "frequentes"), ("nao_frequentes", "não frequentes"), ("a_resgatar", "a resgatar"),
           ("a_transferir", "a transferir"))


def referencias(r: dict) -> str:
    partes = [f"ACMS de {date.fromisoformat(r['acms']):%d/%m/%Y}" if r["acms"]
              else "ACMS (data da exportação não registrada)"]
    pbi = [f"{'C1S1' if b['boletim'] == 'c1s1' else 'Integrados'} {mes_curto(b['periodo'])}"
           + (f" (atualizado {b['atualizado']})" if b["atualizado"] else "") for b in r["powerbi"]]
    if pbi:
        partes.append("Power BI " + ", ".join(pbi))
    return "📅 _Fontes: " + " · ".join(partes) + "_"


def _cadastro(c: dict) -> list[str]:
    if not c["membros"]:
        return ["Sem membros no cadastro do ACMS."]
    cl = c["classes"]
    sem = cl["sem_classificacao"]
    return [f"👥 *{c['membros']} membros* (ACMS): " + " · ".join(f"{cl[k]} {rot}" for k, rot in CLASSES if cl[k])
            + (f" · {sem} sem classificação" if sem else ""),
            f"   {c['novas_geracoes']} de 10 a 30 anos · {c['batizados_12m']} batizados nos últimos 12 meses · "
            f"{c['com_cargo']} com cargo · {c['aniversariantes_mes']} aniversariantes em {MESES[c['mes'] - 1]}"]


def _acompanhamento(a: dict) -> list[str]:
    return [f"🏠 Lançado no grupo: {a['visitas_mes']} visitas em {MESES[a['mes'] - 1]} · {a['estudos_ativos']} "
            f"estudos ativos · {a['sem_visita_90d']} membros sem visita nos últimos 90 dias"]


def _setemount(d: dict) -> list[str]:
    """As duas pontuações do 7Mount numa linha: são rankings diferentes, não um número repetido."""
    if not d["c1s1"] and not d["bim"]:
        return ["🏔️ 7Mount: esta igreja ainda não aparece nos boletins do Power BI."]
    c = d["c1s1"]["geral"] if d["c1s1"] else None
    if c:
        var = f" ({c['variacao_mes']:+d} no mês)" if c["variacao_mes"] is not None else ""
        partes = [f"C1S1 *{c['pontos']} pts · {c['monte'] or '—'}*{var}"]
    else:
        partes = ["C1S1: esta igreja não aparece na tabela do boletim"]
    b = d["bim"]["geral"] if d["bim"] else None
    if b and b["pontos"] is not None:
        partes.append(f"Integrados *{b['pontos']} pts · {b['monte'] or '—'}*")
    elif b and b["nivel"] is not None:
        partes.append(f"Integrados nível {b['nivel']}")
    return ["🏔️ *7Mount*: " + " · ".join(partes)]


def _fidelidade(f: dict) -> list[str]:
    linhas = [f"   {rot}: {categorias(r, tipo)} · de {r['total']} (regulares 4+: "
              f"{round(100 * r['regulares'] / r['total'])}%)"
              for tipo, rot in (("dizimo", "Dízimo"), ("oferta", "Oferta")) if (r := f[tipo]) and r["total"]]
    return ["💰 *Fidelidade* (ACMS, 12 meses)", *linhas] if linhas else []


APP_FICHA = "📱 Ficha completa (todos os indicadores, fidelidade, ES e liderança) no app Pastor One."
PRINCIPAIS = (("dizimistas", "Dizimistas"), ("comunhao", "Comunhão"), ("presenca_es", "Presença ES"))


def ficha_igreja(d: dict) -> str:
    """Curta (regra do WhatsApp curto, 26/10/2026): o essencial em ~8 linhas; o resto fica no app."""
    linhas = [f"⛪ *{d['igreja']['nome']}*"]
    c = d["cadastro"]
    if c["membros"]:
        cl = c["classes"]
        linhas.append(f"👥 {c['membros']} membros · {cl['frequentes']} frequentes"
                      + (f" · {cl['a_resgatar']} a resgatar" if cl["a_resgatar"] else ""))
    else:
        linhas.append("👥 Sem membros no cadastro do ACMS.")
    linhas += [x.replace("*", "") for x in _setemount(d)]
    por_codigo = {i.get("codigo"): i for i in d["indicadores"]}
    principais = [f"{rot} {pct(por_codigo[cod]['fontes'][0]['valor'])}" for cod, rot in PRINCIPAIS
                  if cod in por_codigo]
    if principais:
        linhas.append("📊 " + " · ".join(principais))
    f = d["fidelidade"].get("dizimo")
    if f and f["total"]:
        linhas.append(f"💰 Dízimo regular (ACMS, 4+ meses em 12): {round(100 * f['regulares'] / f['total'])}%")
    zeradas = [("Comunhão" if x["indicador"] == "comunhao" else "Missão") for x in d["cruzamentos"]
               if x["tipo"] == "chamada_es_nao_lancada"]
    linhas += [f"🔎 {x['falta']} frequentes ainda sem dízimo regular no Power BI" for x in d["cruzamentos"]
               if x["tipo"] == "frequentes_sem_engajar"]
    if zeradas:
        linhas.append(f"⚠️ {' e '.join(zeradas)} em 0%: chamada da ES provavelmente não lançada")
    a = d["acompanhamento"]
    linhas.append(f"🏠 {a['visitas_mes']} visitas em {MESES[a['mes'] - 1]} · {a['estudos_ativos']} estudos ativos")
    return "\n".join(linhas + ["", APP_FICHA, referencias(d["referencias"])])


def _linha_igreja(i: dict) -> str:
    pts = f"{i['c1s1_pontos']} pts" if i["no_c1s1"] else "sem C1S1"
    fid = f"{round(100 * i['dizimo_regulares'] / i['dizimo_total'])}%" if i["dizimo_total"] else "—"
    pfreq = f"{round(100 * i['frequentes'] / i['membros'])}%" if i["membros"] else "—"
    return (f"• {i['nome']}: {i['membros']} · {pfreq} · {pts} · {pct(i['dizimistas'])} · {pct(i['comunhao'])} · "
            f"{pct(i['presenca_es'])} · {fid}")


def visao_distrito(d: dict) -> str:
    linhas = ["*Distrito — visão geral*"]
    if (g := d["c1s1_geral"]) is not None:
        b = d["bim_geral"]
        linhas.append(f"🏔️ C1S1: *{g['pontos']} pts · {g['monte']}*"
                      + (f" · Integrados: {b['pontos']} pts · {b['monte']}" if b else ""))
    linhas += _cadastro(d["cadastro"])
    linhas += _fidelidade(d["fidelidade"])
    linhas += ["", "*Por igreja* (membros · frequentes · C1S1 · dizimistas · comunhão · presença ES · "
                   "dízimo regular ACMS)"]
    linhas += [_linha_igreja(i) for i in d["igrejas"]]
    linhas += ["", *_acompanhamento(d["acompanhamento"]), "", referencias(d["referencias"])]
    return "\n".join(linhas)


def indicador(d: dict) -> str:
    if d["nome"] is None:
        return "Não conheço esse indicador. Os que tenho: " + ", ".join(d["conhecidos"]) + "."
    linhas = [f"📈 *{d['nome']}* — {d['igreja'] or 'distrito'}"]
    for f in d["fontes"]:
        extra = [f"{f['pessoas']} pessoas" if f["pessoas"] is not None else "",
                 f"{f['pontos']} pts" if f["pontos"] else "",
                 f"meta {pct(f['meta'])}" if f["meta"] is not None else "",
                 f"{f['crescimento']:+.1f}% vs ano anterior".replace(".", ",") if f["crescimento"] is not None else ""]
        extra = [e for e in extra if e]
        base = f" — {f['base']}" if f["base"] else ""
        linhas.append(f"• {BOLETINS[f['boletim']]} ({mes_curto(f['periodo'])}): *{pct(f['valor'])}*{base}"
                      + (" · " + " · ".join(extra) if extra else ""))
        if f["por_igreja"]:
            linhas.append("   " + " · ".join(f"{x['igreja']} {pct(x['valor'])}" for x in f["por_igreja"]))
    if not d["fontes"]:
        linhas.append("Ainda não tenho esse número no Power BI para este escopo.")
    return "\n".join(linhas + ["", referencias(d["referencias"])])
