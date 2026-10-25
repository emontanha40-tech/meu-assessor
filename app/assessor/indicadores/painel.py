"""Consultas rápidas que cruzam o cadastro do ACMS, os indicadores do Power BI e o que o pastor lança no grupo.

Toda resposta termina com a data de referência de cada fonte: o ACMS é a foto do dia da exportação e o
Power BI é o mês fechado. Tudo aqui é só leitura e montado pelo código (a IA só entende a pergunta).
"""
import re
from collections import Counter
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from assessor.indicadores.catalogo import BOLETINS, CATALOGO
from assessor.indicadores.lembrete import MESES
from assessor.models import (EstudoBiblico, FidelidadeMembro, Igreja, IndicadorValor, Lider, LoteImportacao, Membro,
                             PresencaES, Visita)

CLASSES = (("1.", "frequentes"), ("2.", "não frequentes"), ("5.", "a resgatar"), ("3.", "a transferir"))


def _idade(nasc: date, hoje: date) -> int:
    return hoje.year - nasc.year - ((hoje.month, hoje.day) < (nasc.month, nasc.day))


def _mes(periodo: str) -> str:
    ano, mes = periodo.split("-")
    return f"{MESES[int(mes) - 1][:3]}/{ano}"


def _pct(v: float | None) -> str:
    return "—" if v is None else f"{v:.1f}".rstrip("0").rstrip(".").replace(".", ",") + "%"


def periodo_oficial(s: Session, boletim: str) -> str | None:
    return s.scalar(select(func.max(IndicadorValor.periodo)).where(IndicadorValor.boletim == boletim,
                                                                  IndicadorValor.fonte == "oficial"))


def referencias(s: Session) -> str:
    partes = []
    lote = s.scalar(select(LoteImportacao).where(LoteImportacao.fonte == "acms")
                    .order_by(LoteImportacao.referencia.desc(), LoteImportacao.id.desc()).limit(1))
    partes.append(f"ACMS de {lote.referencia:%d/%m/%Y}" if lote else "ACMS (data da exportação não registrada)")
    pbi = []
    for b in CATALOGO:
        if p := periodo_oficial(s, b):
            origem = s.scalar(select(IndicadorValor.origem).filter_by(boletim=b, periodo=p, escopo="distrito")
                              .limit(1)) or ""
            quando = re.search(r"\d{2}/\d{2}/\d{4}", origem)
            pbi.append(f"{'C1S1' if b == 'c1s1' else 'Integrados'} {_mes(p)}"
                       + (f" (atualizado {quando.group()[:5]})" if quando else ""))
    if pbi:
        partes.append("Power BI " + ", ".join(pbi))
    return "📅 _Fontes: " + " · ".join(partes) + "_"


def _membros(s: Session, igreja_id: int | None) -> list[Membro]:
    q = select(Membro).where(Membro.e_membro)
    if igreja_id:
        q = q.where(Membro.igreja_id == igreja_id)
    return list(s.scalars(q))


def _oficiais(s: Session, boletim: str, igreja: str) -> dict[str, IndicadorValor]:
    p = periodo_oficial(s, boletim)
    if p is None:
        return {}
    escopo = "igreja" if igreja else "distrito"
    return {v.indicador: v for v in s.scalars(select(IndicadorValor).filter_by(
        boletim=boletim, periodo=p, escopo=escopo, igreja=igreja, fonte="oficial"))}


def _bloco_cadastro(s: Session, igreja_id: int | None, hoje: date) -> list[str]:
    ms = _membros(s, igreja_id)
    n = len(ms)
    if not n:
        return ["Sem membros no cadastro do ACMS."]
    cont = Counter(next((rot for pre, rot in CLASSES if m.classificacao.startswith(pre)), "sem classificação")
                   for m in ms)
    linhas = [f"👥 *{n} membros* (ACMS): " + " · ".join(f"{cont[r]} {r}" for _, r in CLASSES if cont[r])
              + (f" · {cont['sem classificação']} sem classificação" if cont["sem classificação"] else "")]
    ng = sum(1 for m in ms if m.data_nascimento and 10 <= _idade(m.data_nascimento, hoje) <= 30)
    batizados = sum(1 for m in ms if m.data_batismo and hoje - timedelta(days=365) <= m.data_batismo <= hoje)
    q = select(func.count(func.distinct(Lider.membro_id)))
    if igreja_id:
        q = q.where(Lider.igreja_id == igreja_id)
    lideres = s.scalar(q) or 0
    aniv = sum(1 for m in ms if m.data_nascimento and m.data_nascimento.month == hoje.month)
    linhas.append(f"   {ng} de 10 a 30 anos · {batizados} batizados nos últimos 12 meses · {lideres} com cargo · "
                  f"{aniv} aniversariantes em {MESES[hoje.month - 1]}")
    return linhas


def _bloco_acompanhamento(s: Session, igreja_id: int | None, hoje: date) -> list[str]:
    ini = hoje.replace(day=1)
    qv = select(func.count()).select_from(Visita).where(Visita.data >= ini, Visita.data <= hoje)
    qe = select(func.count()).select_from(EstudoBiblico).where(EstudoBiblico.status == "ativo")
    if igreja_id:
        qv, qe = qv.where(Visita.igreja_id == igreja_id), qe.where(EstudoBiblico.igreja_id == igreja_id)
    visitados = {v for v in s.scalars(select(Visita.membro_id).where(Visita.membro_id.is_not(None),
                                                                     Visita.data >= hoje - timedelta(days=90)))}
    sem = sum(1 for m in _membros(s, igreja_id) if m.id not in visitados)
    return [f"🏠 Lançado no grupo: {s.scalar(qv)} visitas em {MESES[hoje.month - 1]} · {s.scalar(qe)} estudos ativos "
            f"· {sem} membros sem visita nos últimos 90 dias"]


def _linha_c1s1(of: dict[str, IndicadorValor]) -> list[str]:
    if not of:
        return []
    g = of.get("geral")
    linhas = []
    if g:
        var = f" ({g.variacao_mes:+d} no mês)" if g.variacao_mes is not None else ""
        linhas.append(f"🏔️ *7Mount (C1S1): {g.pontos} pts · {g.monte or '—'}*{var}")
    nomes = {i.codigo: i.nome for i in CATALOGO["c1s1"]}
    itens = []
    for ind in CATALOGO["c1s1"]:
        v = of.get(ind.codigo)
        if v is None or v.valor is None:
            continue
        pessoas = f" ({v.pessoas})" if v.pessoas is not None else ""
        pts = f" {v.pontos}pts" if v.pontos is not None else ""
        itens.append(f"   • {ind.nome}: {_pct(v.valor)}{pessoas}{pts}")
    linhas += itens
    fracos = sorted((v for k, v in of.items() if k != "geral" and v.pontos is not None), key=lambda v: v.pontos)[:3]
    if fracos:
        linhas.append("   🎯 Mais pontos a ganhar: " + ", ".join(f"{nomes[v.indicador]} ({v.pontos})" for v in fracos))
    return linhas


def _linha_bim(of: dict[str, IndicadorValor]) -> list[str]:
    if not of:
        return []
    g = of.get("geral")
    cab = "📘 *Integrados na Missão*"
    if g and g.pontos is not None:
        cab += f": {g.pontos} pts · {g.monte or ''}".rstrip(" ·")
    elif g and g.nivel is not None:
        cab += f": nível {g.nivel}"
    itens = [f"{i.nome} {_pct(of[i.codigo].valor)}" for i in CATALOGO["bim"]
             if i.codigo in of and of[i.codigo].valor is not None]
    return [cab] + (["   " + " · ".join(itens)] if itens else [])


def _regulares(s: Session, igreja_id: int | None, tipo: str) -> tuple[int, int] | None:
    """(regulares 4+ meses, total) na fidelidade do ACMS; None se ainda não importada."""
    periodo = s.scalar(select(func.max(FidelidadeMembro.periodo)).where(FidelidadeMembro.tipo == tipo))
    if periodo is None:
        return None
    q = (select(FidelidadeMembro.meses).join(Membro, Membro.id == FidelidadeMembro.membro_id)
         .where(FidelidadeMembro.periodo == periodo, FidelidadeMembro.tipo == tipo, Membro.e_membro))
    if igreja_id:
        q = q.where(Membro.igreja_id == igreja_id)
    meses = list(s.scalars(q))
    return sum(1 for m in meses if m >= 4), len(meses)


def _bloco_fidelidade(s: Session, igreja_id: int | None) -> list[str]:
    partes = []
    for tipo, rotulo in (("dizimo", "dízimo"), ("oferta", "oferta")):
        r = _regulares(s, igreja_id, tipo)
        if r and r[1]:
            partes.append(f"{rotulo} regular {r[0]} de {r[1]} ({round(100 * r[0] / r[1])}%)")
    return [f"💰 Fidelidade (ACMS, 12 meses): " + " · ".join(partes)] if partes else []


def _bloco_es(s: Session, igreja_id: int | None) -> list[str]:
    """Escola Sabatina por pessoa (Minha ES), quando a igreja foi importada."""
    periodo = s.scalar(select(func.max(PresencaES.periodo)).where(PresencaES.igreja_id == igreja_id)) \
        if igreja_id else None
    if periodo is None:
        return []
    regs = list(s.scalars(select(PresencaES).where(PresencaES.igreja_id == igreja_id,
                                                   PresencaES.periodo == periodo)))
    vieram = sum(1 for r in regs if r.presenca > 0)
    return [f"📖 Escola Sabatina ({_mes(periodo)}, Minha ES): {len(regs)} matriculados · {vieram} vieram ao menos "
            f"uma vez · {sum(1 for r in regs if r.presenca == 100)} todos os sábados · "
            f"{sum(r.tem_licao for r in regs)} com lição · {sum(r.discipulando for r in regs)} discipulando"]


def _cruzamentos(s: Session, igreja_id: int | None, of_c1s1: dict[str, IndicadorValor]) -> list[str]:
    """Leituras que só aparecem juntando ACMS e Power BI (datas diferentes: são aproximações)."""
    out = []
    freq = sum(1 for m in _membros(s, igreja_id) if m.classificacao.startswith("1."))
    eng = of_c1s1.get("engajados")
    if eng is not None and eng.pessoas is not None and freq:
        falta = freq - eng.pessoas
        if falta > 0:
            out.append(f"🔎 {freq} frequentes no ACMS e {eng.pessoas} engajados no Power BI: cerca de {falta} "
                       "frequentes ainda não dizimaram 4 vezes em 12 meses.")
    for cod in ("comunhao", "missao"):
        v = of_c1s1.get(cod)
        if v is not None and v.valor == 0 and freq:
            out.append(f"⚠️ {'Comunhão' if cod == 'comunhao' else 'Missão'} em 0% com {freq} frequentes: provável "
                       "chamada da Escola Sabatina não lançada.")
    return out


def ficha_igreja(s: Session, igreja: Igreja, hoje: date) -> str:
    of_c = _oficiais(s, "c1s1", igreja.nome)
    of_b = _oficiais(s, "bim", igreja.nome)
    linhas = [f"⛪ *{igreja.nome}*", *_bloco_cadastro(s, igreja.id, hoje)]
    linhas += _linha_c1s1(of_c) or ["🏔️ 7Mount (C1S1): esta igreja não aparece na tabela do boletim."]
    linhas += _linha_bim(of_b)
    linhas += _bloco_fidelidade(s, igreja.id)
    linhas += _bloco_es(s, igreja.id)
    linhas += _cruzamentos(s, igreja.id, of_c)
    linhas += _bloco_acompanhamento(s, igreja.id, hoje)
    return "\n".join(linhas + ["", referencias(s)])


def visao_distrito(s: Session, hoje: date) -> str:
    linhas = ["*Distrito — visão geral*"]
    c_dist = _oficiais(s, "c1s1", "")
    b_dist = _oficiais(s, "bim", "")
    if (g := c_dist.get("geral")) is not None:
        linhas.append(f"🏔️ C1S1: *{g.pontos} pts · {g.monte}*" +
                      (f" · Integrados: {b_dist['geral'].pontos} pts · {b_dist['geral'].monte}"
                       if b_dist.get("geral") else ""))
    linhas += _bloco_cadastro(s, None, hoje)
    linhas += _bloco_fidelidade(s, None)
    linhas += ["", "*Por igreja* (membros · frequentes · C1S1 · dizimistas · comunhão · presença ES · "
                   "dízimo regular ACMS)"]
    for i in s.scalars(select(Igreja).order_by(Igreja.nome)):
        ms = _membros(s, i.id)
        freq = sum(1 for m in ms if m.classificacao.startswith("1."))
        oc, ob = _oficiais(s, "c1s1", i.nome), _oficiais(s, "bim", i.nome)
        pts = f"{oc['geral'].pontos} pts" if oc.get("geral") else "sem C1S1"
        diz = _pct(ob["dizimistas"].valor) if ob.get("dizimistas") else "—"
        com = _pct(ob["comunhao"].valor) if ob.get("comunhao") else "—"
        pres = _pct(ob["presenca_es"].valor) if ob.get("presenca_es") else "—"
        reg = _regulares(s, i.id, "dizimo")
        fid = f"{round(100 * reg[0] / reg[1])}%" if reg and reg[1] else "—"
        pfreq = f"{round(100 * freq / len(ms))}%" if ms else "—"
        linhas.append(f"• {i.nome}: {len(ms)} · {pfreq} · {pts} · {diz} · {com} · {pres} · {fid}")
    linhas += ["", *_bloco_acompanhamento(s, None, hoje), "", referencias(s)]
    return "\n".join(linhas)


def nomes_indicadores() -> dict[str, str]:
    """código → nome, juntando os dois boletins (para a IA escolher)."""
    out: dict[str, str] = {}
    for b in CATALOGO:
        for i in CATALOGO[b]:
            out.setdefault(i.codigo, i.nome)
    return out


def consultar_indicador(s: Session, codigo: str, igreja: Igreja | None) -> str:
    nome = nomes_indicadores().get(codigo)
    if nome is None:
        return "Não conheço esse indicador. Os que tenho: " + ", ".join(nomes_indicadores().values()) + "."
    linhas = [f"📈 *{nome}* — {igreja.nome if igreja else 'distrito'}"]
    achou = False
    for b in CATALOGO:
        if codigo not in {i.codigo for i in CATALOGO[b]}:
            continue
        v = _oficiais(s, b, igreja.nome if igreja else "").get(codigo)
        if v is None or v.valor is None:
            continue
        achou = True
        extra = [f"{v.pessoas} pessoas" if v.pessoas is not None else "", f"{v.pontos} pts" if v.pontos else "",
                 f"meta {_pct(v.meta)}" if v.meta is not None else "",
                 f"{v.crescimento:+.1f}% vs ano anterior".replace(".", ",") if v.crescimento is not None else ""]
        linhas.append(f"• {BOLETINS[b]} ({_mes(v.periodo)}): *{_pct(v.valor)}*"
                      + (" · " + " · ".join(e for e in extra if e) if any(extra) else ""))
        if igreja is None:  # no distrito, mostra também por igreja
            p = v.periodo
            por = list(s.scalars(select(IndicadorValor).filter_by(boletim=b, periodo=p, escopo="igreja",
                                                                  indicador=codigo, fonte="oficial")))
            por = sorted((x for x in por if x.valor is not None), key=lambda x: -x.valor)
            if por:
                linhas.append("   " + " · ".join(f"{x.igreja} {_pct(x.valor)}" for x in por))
    if not achou:
        linhas.append("Ainda não tenho esse número no Power BI para este escopo.")
    return "\n".join(linhas + ["", referencias(s)])
