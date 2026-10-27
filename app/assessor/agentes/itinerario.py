"""Itinerário pastoral (pedido do pastor, 27/10/2026): só o período pedido, por semana e por dia, sem poluição.

"meu itinerário de novembro" → só novembro; "itinerário da semana que vem" → só aquela semana; sem período →
os próximos 30 dias. As fontes são as mesmas da agenda em PDF: o itinerário lido do PDF mais o que foi
acrescentado à mão no calendário "Itinerário" do Google, sem repetir. Entendido direto pelo texto, sem IA.
"""
import re
from datetime import date, datetime, timedelta

from sqlalchemy import func, select

from assessor.agenda import servico
from assessor.agentes.base import FUSO, Contexto, Resultado
from assessor.anp import sincronizacao
from assessor.comum import MESES, normalizar
from assessor.models import EventoAnp

DIAS_PADRAO = 30
DIAS_SEMANA = ("seg", "ter", "qua", "qui", "sex", "sáb", "dom")
RE_PEDIDO = re.compile(r"^(meu assessor\s+)?(me\s+)?(manda|mostra|mostre|passa|envia|envie|ver|veja|qual|como esta)?\s*"
                       r"(e\s+)?(o\s+|meu\s+|o meu\s+)?(itinerario|roteiro)(\s+pastoral)?\b(?P<resto>.*)$")
NAO_E_CONSULTA = re.compile(r"\b(marca|marcar|muda|mudar|tira|tirar|apaga|apagar|cancela|cancelar|coloca|colocar|"
                            r"inclui|incluir|acrescenta|pdf)\b")


def periodo_do_texto(texto: str, hoje: date) -> tuple[date, date, str] | None:
    """(início, fim, rótulo) do período citado; None = nada citado (vale o padrão)."""
    t = normalizar(texto)
    for n, nome in enumerate(MESES, start=1):
        if re.search(rf"\b{normalizar(nome)}\b", t):
            ano = int(m.group(1)) if (m := re.search(r"\b(20\d\d)\b", t)) else (
                hoje.year + 1 if n < hoje.month else hoje.year)
            ini = date(ano, n, 1)
            fim = (date(ano + (n == 12), n % 12 + 1, 1) - timedelta(1))
            return ini, fim, f"{nome}/{ano}"
    if re.search(r"\b(este|esse|deste|desse) mes\b|\bmes atual\b", t):
        ini = hoje.replace(day=1)
        return ini, (ini + timedelta(32)).replace(day=1) - timedelta(1), f"{MESES[hoje.month - 1]}/{hoje.year}"
    if re.search(r"\b(proximo mes|mes que vem)\b", t):
        ini = (hoje.replace(day=1) + timedelta(32)).replace(day=1)
        return ini, (ini + timedelta(32)).replace(day=1) - timedelta(1), f"{MESES[ini.month - 1]}/{ini.year}"
    domingo = hoje - timedelta((hoje.weekday() + 1) % 7)  # a semana vai de domingo a sábado
    if re.search(r"\b(proxima semana|semana que vem)\b", t):
        ini = domingo + timedelta(7)
        return ini, ini + timedelta(6), "semana que vem"
    if re.search(r"\b(esta|essa|desta|dessa) semana\b|\bsemana\b", t):
        return hoje, domingo + timedelta(6), "esta semana"
    return None


def dados_itinerario(ctx: Contexto, ini: date, fim: date) -> dict:
    """Os compromissos do itinerário no período, só dados (WhatsApp e aplicativo)."""
    itens = []
    fonte = sincronizacao.ultima_fonte(ctx.s, tipo="itinerario")
    do_pdf = []
    if fonte is not None:
        do_pdf = list(ctx.s.scalars(select(EventoAnp).where(
            EventoAnp.fonte_id == fonte.id, EventoAnp.status != "ignorado",
            func.coalesce(EventoAnp.data_fim, EventoAnp.data_inicio) >= ini,
            EventoAnp.data_inicio <= fim).order_by(EventoAnp.data_inicio, EventoAnp.hora_inicio)))
    for e in do_pdf:
        itens.append({"inicio": e.data_inicio.isoformat(), "fim": (e.data_fim or e.data_inicio).isoformat(),
                      "hora": f"{e.hora_inicio:%H:%M}" if e.hora_inicio else None, "titulo": e.titulo.strip(),
                      "local": (e.local or "").strip(), "pendente": e.status in ("extraido", "validado")})
    if ctx.agenda is not None:
        a = datetime.combine(ini, datetime.min.time(), FUSO)
        for g in servico.eventos_periodo(ctx.agenda, a, a + timedelta(days=(fim - ini).days + 1), "itinerario"):
            if any(e.data_inicio <= g.inicio.date() <= (e.data_fim or e.data_inicio)
                   and servico.mesmo_compromisso(e.titulo, e.local, g.titulo) for e in do_pdf):
                continue
            ultimo = (g.fim - timedelta(1)).date() if g.dia_inteiro else g.inicio.date()
            itens.append({"inicio": g.inicio.date().isoformat(), "fim": max(ultimo, g.inicio.date()).isoformat(),
                          "hora": None if g.dia_inteiro else f"{g.inicio:%H:%M}", "titulo": g.titulo.strip(),
                          "local": "", "pendente": False})
    itens.sort(key=lambda x: (x["inicio"], x["hora"] or ""))
    return {"inicio": ini.isoformat(), "fim": fim.isoformat(), "itens": itens,
            "sem_fonte": fonte is None and ctx.agenda is None}


# ---------------- texto do WhatsApp ----------------

def _atividade(item: dict) -> tuple[str, str]:
    """("Central", "Culto") a partir de "Culto em Central" @ Central: o lugar uma vez só."""
    titulo, local = item["titulo"], item["local"]
    if local:
        # "Culto em Central" @ Central, "Semana de Oração em Uraí" @ IASD Uraí: o fim já é o lugar
        m = re.search(r"\s+(em|na|no)\s+(.+)$", titulo, flags=re.IGNORECASE)
        if m and normalizar(m.group(2)) in normalizar(local):
            return local, titulo[:m.start()]
        return local, titulo
    return "", titulo


def _dia(d: date) -> str:
    return f"{DIAS_SEMANA[d.weekday()]} {d:%d}"


def texto(d: dict, rotulo: str) -> str:
    ini, fim = date.fromisoformat(d["inicio"]), date.fromisoformat(d["fim"])
    linhas = [f"🗓️ *Itinerário — {rotulo}*"]
    if not d["itens"]:
        return "\n".join(linhas + ["Nada no itinerário nesse período."])
    # cada compromisso entra no dia em que começa (ou no 1º dia do período, se começou antes)
    por_dia: dict[date, list[dict]] = {}
    for it in d["itens"]:
        por_dia.setdefault(max(date.fromisoformat(it["inicio"]), ini), []).append(it)
    semana_atual = None
    for dia in sorted(por_dia):
        domingo = dia - timedelta((dia.weekday() + 1) % 7)
        if domingo != semana_atual:
            semana_atual = domingo
            a, b = max(domingo, ini), min(domingo + timedelta(6), fim)
            # numerada a partir da 1ª semana do período (uma semana vazia no meio conta, para não pular)
            n = (domingo - (ini - timedelta((ini.weekday() + 1) % 7))).days // 7 + 1
            linhas += ["", f"*{n}ª semana · {a:%d/%m} a {b:%d/%m}*"]
        locais: dict[str, list[str]] = {}
        longos = []
        for it in por_dia[dia]:
            local, ativ = _atividade(it)
            ativ = (f"{it['hora']} " if it["hora"] else "") + ativ + (" 🔎" if it["pendente"] else "")
            if it["fim"] > it["inicio"]:  # vários dias: linha própria com o intervalo
                f_ = date.fromisoformat(it["fim"])
                longos.append(f"• {date.fromisoformat(it['inicio']):%d/%m} a {f_:%d/%m} · "
                              + (f"*{local}*: " if local else "") + ativ)
            else:
                locais.setdefault(local, []).append(ativ)
        for local, ativs in locais.items():
            linhas.append(f"• {_dia(dia)} · " + (f"*{local}*: " if local else "") + ", ".join(ativs))
        linhas += longos
    if any(it["pendente"] for it in d["itens"]):
        linhas += ["", "_🔎 = veio do PDF e ainda não está no calendário (mande *revisar*)._"]
    return "\n".join(linhas)


def responder(texto_pedido: str, ctx: Contexto) -> Resultado | None:
    """"meu itinerário", "itinerário de novembro", "me mostra o roteiro da semana que vem"; senão None."""
    t = normalizar(texto_pedido).strip(" ?!.,")
    if ctx.s is None or not (m := RE_PEDIDO.match(t)) or NAO_E_CONSULTA.search(t):
        return None
    hoje = ctx.agora.date()
    periodo = periodo_do_texto(m["resto"], hoje)
    if periodo is None:
        if m["resto"].strip(" ,") and len(m["resto"].split()) > 4:
            return None  # frase longa sobre outra coisa ("o itinerário ficou ótimo, obrigado…")
        ini, fim, rotulo = hoje, hoje + timedelta(DIAS_PADRAO - 1), f"próximos {DIAS_PADRAO} dias"
    else:
        ini, fim, rotulo = periodo
    d = dados_itinerario(ctx, ini, fim)
    if d["sem_fonte"]:
        return Resultado("institucional", "Ainda não tenho o itinerário pastoral. Me manda o PDF aqui no grupo.")
    return Resultado("institucional", texto(d, rotulo), "institucional")
