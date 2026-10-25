"""Texto do WhatsApp para finanças e anotações (só formatação: recebe o que `registro.dados_*` devolve)."""
from datetime import date
from decimal import Decimal

from assessor.comum import MESES

ROTULO = {"ganho": ("💵", "Ganho"), "gasto": ("💸", "Gasto"), "ideia": ("💡", "Ideia"),
          "tarefa": ("📝", "Tarefa"), "outro": ("🗒️", "Anotação")}


def brl(v: Decimal | float | str) -> str:
    s = f"{Decimal(v):,.2f}"
    return "R$ " + s.replace(",", "X").replace(".", ",").replace("X", ".")


def mes(d: dict) -> str:
    ate = date.fromisoformat(d["ate"])
    titulo = f"{MESES[ate.month - 1].capitalize()} " + ("(fechado)" if d["fechado"] else f"até {ate:%d/%m}")
    linhas = [f"📅 *{titulo}*: ganhos {brl(d['ganhos'])} · gastos {brl(d['gastos'])} · saldo *{brl(d['saldo'])}*"]
    if d["maiores_gastos"]:
        linhas.append("Onde mais saiu: "
                      + ", ".join(f"{g['categoria']} {brl(g['valor'])}" for g in d["maiores_gastos"]))
    return "\n".join(linhas)


def ontem(d: dict) -> str:
    linhas = []
    if dia := d["dia"]:
        linhas.append(f"📊 *Ontem ({date.fromisoformat(dia['data']):%d/%m})*: entrou {brl(dia['ganhos'])} · "
                      f"saiu {brl(dia['gastos'])}")
        linhas += [f"• {ROTULO[l['tipo']][0]} {l['descricao']} — {brl(l['valor'])}" for l in dia["lancamentos"]]
        for chave, cab in (("ideias", "💡 Ideias"), ("tarefas", "📝 Tarefas")):
            if dia[chave]:
                linhas.append(f"{cab}:")
                linhas += [f"• {x}" for x in dia[chave]]
    if d["mes"]:
        linhas.append("\n" + mes(d["mes"]))
    return "\n".join(linhas).strip()


def situacao_do_mes(d: dict | None) -> str:
    if not d:
        return ("Ainda não tenho nenhum ganho ou gasto anotado este mês. "
                "Manda tipo \"gastei 30 de gasolina\" que eu começo a somar.")
    return mes(d)
