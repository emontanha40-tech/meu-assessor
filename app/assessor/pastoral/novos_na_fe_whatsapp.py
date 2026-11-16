"""Texto do WhatsApp para "novos na fé" (os dados vêm de novos_na_fe.dados_novos_na_fe).

Regras do pastor: até ~15 linhas, blocos separados por linha em branco, um item por linha com "•"; lista grande
vira resumo + "📱 detalhes no app". A classificação aparece com o valor EXATO do cadastro (ex.: "1. Frequente");
só o vazio é mostrado como "sem classificação".
"""
from datetime import date

LIMITE_LINHAS = 15
MAX_CLASSES = 6  # linhas de classificação mostradas


def _periodo(d: dict) -> str:
    m = d["janela"]["meses"]
    return "no último mês" if m == 1 else f"nos últimos {m} meses"


def _rodape(d: dict) -> str:
    quando = d["fonte"]["cadastro_importado_em"]
    if not quando:
        return "Fonte: cadastro do ACMS (ainda sem importação registrada)."
    return f"Fonte: Data de Batismo no ACMS, cadastro de {date.fromisoformat(quando):%d/%m/%Y}."


def _aviso_lacunas(d: dict) -> list[str]:
    if not d["lacunas"]:
        return []
    return [f"⚠️ {len(d['lacunas'])} aviso(s) sobre o cadastro: 📱 detalhes no app."]


def _rotulo(classificacao: str) -> str:
    return classificacao or "sem classificação"


def _bloco_classes(por_classificacao: list[dict]) -> list[str]:
    """"Por classificação:" e uma linha por valor real. Vazio se nada a mostrar."""
    if not por_classificacao:
        return []
    itens = [f"• {_rotulo(x['classificacao'])} — {x['total']}" for x in por_classificacao[:MAX_CLASSES]]
    if len(por_classificacao) > MAX_CLASSES:
        itens.append(f"… e mais {len(por_classificacao) - MAX_CLASSES}. 📱 detalhes no app")
    return ["Por classificação:", *itens]


def _montar(topo: list[str], itens: list[str], base: list[str], resto: str) -> str:
    """Topo + itens + base, cabendo em LIMITE_LINHAS: se os itens não couberem, corta e avisa quantos faltam."""
    cabe = max(2, LIMITE_LINHAS - len(topo) - len(base))
    if len(itens) > cabe:
        faltam = len(itens) - (cabe - 1)
        itens = [*itens[:cabe - 1], resto.format(n=faltam)]
    return "\n".join([*topo, *itens, *base])


def novos_na_fe(d: dict) -> str:
    if not d["por_igreja"]:
        return "Ainda não tenho o cadastro de igrejas. Ele vem da importação do ACMS."
    if d["igreja"]:
        return _uma_igreja(d)
    return _distrito(d)


def _uma_igreja(d: dict) -> str:
    linha = d["por_igreja"][0]
    periodo, filtro = _periodo(d), d["classificacao"]
    if not linha["membros"]:
        return f"Não tenho membros de {d['igreja']} no cadastro do ACMS, então não sei quem são os novos na fé."
    rodape = ["", _rodape(d), *_aviso_lacunas(d)]
    if not linha["pessoas"]:
        if filtro:
            corpo = [f"Nenhum novo na fé em {d['igreja']} com classificação “{filtro}” {periodo}.",
                     f"Sem o filtro: {linha['total_na_janela']} na janela."]
        else:
            corpo = [f"Nenhum novo na fé em {d['igreja']} {periodo}."]
        return "\n".join([*corpo, *rodape])
    com_filtro = f" · {filtro}" if filtro else ""
    topo = [f"🌱 *Novos na fé — {d['igreja']}{com_filtro}* ({linha['total']} {periodo})", ""]
    base = []
    if filtro:
        base += ["", f"Sem o filtro: {linha['total_na_janela']} na janela."]
    elif bloco := _bloco_classes(linha["por_classificacao"]):
        base += ["", *bloco]
    base += rodape
    itens = [f"• {date.fromisoformat(p['data_batismo']):%d/%m/%Y} — {p['nome']}"
             + (f" ({p['classificacao']})" if p["classificacao"] and not filtro else "") for p in linha["pessoas"]]
    return _montar(topo, itens, base, "… e mais {n}. 📱 lista completa no app")


def _distrito(d: dict) -> str:
    periodo, filtro = _periodo(d), d["classificacao"]
    com_filtro = f" · {filtro}" if filtro else ""
    if not d["total"]:
        corpo = [f"Nenhum novo na fé no distrito{com_filtro} {periodo}."]
        return "\n".join([*corpo, "", _rodape(d), *_aviso_lacunas(d)])
    topo = [f"🌱 *Novos na fé no distrito{com_filtro}* ({d['total']} {periodo})", ""]
    itens = [f"• {ln['nome']} — {ln['total']}" for ln in d["por_igreja"]]
    fim = ["", _rodape(d), *_aviso_lacunas(d)]
    dica = ["", "Para os nomes, peça por igreja: “novos na fé de <igreja>”."]
    resto = "… e mais {n} igrejas. 📱 detalhes no app"
    if not filtro and d["por_classificacao"]:
        # a divisão por classificação entra se couber sem cortar nenhuma igreja; senão vira uma dica de uma linha
        com_classes = [*dica, "", *_bloco_classes(d["por_classificacao"]), *fim]
        if len(topo) + len(itens) + len(com_classes) <= LIMITE_LINHAS:
            return _montar(topo, itens, com_classes, resto)
        dica = ["", "Nomes e divisão por classificação: “novos na fé de <igreja>”, ou 📱 no app."]
    return _montar(topo, itens, [*dica, *fim], resto)
