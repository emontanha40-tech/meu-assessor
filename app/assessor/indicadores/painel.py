"""Consultas rápidas que cruzam o cadastro do ACMS, os indicadores do Power BI e o que o pastor lança no grupo.

As funções `dados_*` devolvem só dados (números, listas, nomes), prontos para o aplicativo; o texto do
WhatsApp é montado em `painel_whatsapp.py`. As funções sem `dados_` continuam devolvendo o texto do grupo.

Toda resposta termina com a data de referência de cada fonte: o ACMS é a foto do dia da exportação e o
Power BI é o mês fechado. Tudo aqui é só leitura e montado pelo código (a IA só entende a pergunta).
"""
import re
from collections import Counter
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from assessor.indicadores import painel_whatsapp
from assessor.indicadores.catalogo import CATALOGO, DEFINICOES, MESMA_DEFINICAO
from assessor.mordomia import fidelidade
from assessor.models import (EstudoBiblico, FidelidadeMembro, Igreja, IndicadorValor, Lider, LoteImportacao, Membro,
                             PresencaES, Visita)

CLASSES = (("1.", "frequentes"), ("2.", "nao_frequentes"), ("5.", "a_resgatar"), ("3.", "a_transferir"))


def _idade(nasc: date, hoje: date) -> int:
    return hoje.year - nasc.year - ((hoje.month, hoje.day) < (nasc.month, nasc.day))


def periodo_oficial(s: Session, boletim: str) -> str | None:
    return s.scalar(select(func.max(IndicadorValor.periodo)).where(IndicadorValor.boletim == boletim,
                                                                  IndicadorValor.fonte == "oficial"))


def dados_referencias(s: Session) -> dict:
    """Data de cada fonte: o ACMS é a foto do dia da exportação; o Power BI é o mês fechado."""
    lote = s.scalar(select(LoteImportacao).where(LoteImportacao.fonte == "acms")
                    .order_by(LoteImportacao.referencia.desc(), LoteImportacao.id.desc()).limit(1))
    pbi = []
    for b in CATALOGO:
        if p := periodo_oficial(s, b):
            origem = s.scalar(select(IndicadorValor.origem).filter_by(boletim=b, periodo=p, escopo="distrito")
                              .limit(1)) or ""
            quando = re.search(r"\d{2}/\d{2}/\d{4}", origem)
            pbi.append({"boletim": b, "periodo": p, "atualizado": quando.group()[:5] if quando else None})
    return {"acms": lote.referencia.isoformat() if lote else None, "powerbi": pbi}


def _recencia(s: Session) -> dict[str, tuple[str, str]]:
    """Por boletim: (mês fechado, dia em que o Power BI atualizou, AAAA-MM-DD). Maior = mais atualizado."""
    out = {}
    for b in CATALOGO:
        if p := periodo_oficial(s, b):
            origem = s.scalar(select(IndicadorValor.origem).filter_by(boletim=b, periodo=p, escopo="distrito")
                              .limit(1)) or ""
            m = re.search(r"(\d{2})/(\d{2})/(\d{4})", origem)
            out[b] = (p, f"{m[3]}-{m[2]}-{m[1]}" if m else "")
    return out


def _unificados(ofs: dict[str, dict[str, IndicadorValor]], rec: dict[str, tuple[str, str]]) -> list[dict]:
    """Os indicadores dos dois boletins numa lista só: o que é o mesmo indicador aparece uma vez, com o boletim
    mais atualizado; o que tem conta diferente (comunhão, batismos de qualidade) traz os dois números."""
    codigos = [i.codigo for i in CATALOGO["c1s1"]]
    codigos += [i.codigo for i in CATALOGO["bim"] if i.codigo not in codigos]
    nomes = {i.codigo: i.nome for b in ("bim", "c1s1") for i in CATALOGO[b]}  # o nome do C1S1 prevalece
    itens = []
    for cod in codigos:
        fontes = [{"boletim": b, "periodo": v.periodo, "atualizado": rec[b][1] or None, "valor": v.valor,
                   "pessoas": v.pessoas, "pontos": v.pontos, "definicao": DEFINICOES.get(cod, {}).get(b)}
                  for b, of in ofs.items() if (v := of.get(cod)) is not None and v.valor is not None]
        if not fontes:
            continue
        fontes.sort(key=lambda f: rec[f["boletim"]], reverse=True)
        itens.append({"codigo": cod, "nome": nomes[cod],
                      "fontes": fontes[:1] if cod in MESMA_DEFINICAO else fontes})
    return itens


def _mais_atualizado(rec: dict[str, tuple[str, str]]) -> dict | None:
    if not rec:
        return None
    b = max(rec, key=rec.get)
    return {"boletim": b, "periodo": rec[b][0], "atualizado": rec[b][1] or None}


def referencias(s: Session) -> str:
    return painel_whatsapp.referencias(dados_referencias(s))


def _membros(s: Session, igreja_id: int | None) -> list[Membro]:
    q = select(Membro).where(Membro.e_membro)
    if igreja_id:
        q = q.where(Membro.igreja_id == igreja_id)
    return list(s.scalars(q))


def _oficiais(s: Session, boletim: str, igreja: Igreja | None) -> dict[str, IndicadorValor]:
    """Os números oficiais do último mês de uma igreja (pela ligação com o cadastro) ou do distrito (None)."""
    p = periodo_oficial(s, boletim)
    if p is None:
        return {}
    q = select(IndicadorValor).filter_by(boletim=boletim, periodo=p, fonte="oficial")
    q = q.filter_by(escopo="igreja", igreja_id=igreja.id) if igreja else q.filter_by(escopo="distrito", igreja="")
    return {v.indicador: v for v in s.scalars(q)}


def _cadastro(s: Session, igreja_id: int | None, hoje: date) -> dict:
    ms = _membros(s, igreja_id)
    if not ms:
        return {"membros": 0}
    cont = Counter(next((cod for pre, cod in CLASSES if m.classificacao.startswith(pre)), "sem_classificacao")
                   for m in ms)
    q = select(func.count(func.distinct(Lider.membro_id)))
    if igreja_id:
        q = q.where(Lider.igreja_id == igreja_id)
    return {
        "membros": len(ms),
        "classes": {cod: cont[cod] for _, cod in CLASSES} | {"sem_classificacao": cont["sem_classificacao"]},
        "novas_geracoes": sum(1 for m in ms if m.data_nascimento and 10 <= _idade(m.data_nascimento, hoje) <= 30),
        "batizados_12m": sum(1 for m in ms if m.data_batismo and hoje - timedelta(days=365) <= m.data_batismo <= hoje),
        "com_cargo": s.scalar(q) or 0,
        "aniversariantes_mes": sum(1 for m in ms if m.data_nascimento and m.data_nascimento.month == hoje.month),
        "mes": hoje.month,
    }


def _acompanhamento(s: Session, igreja_id: int | None, hoje: date) -> dict:
    ini = hoje.replace(day=1)
    qv = select(func.count()).select_from(Visita).where(Visita.data >= ini, Visita.data <= hoje)
    qe = select(func.count()).select_from(EstudoBiblico).where(EstudoBiblico.status == "ativo")
    if igreja_id:
        qv, qe = qv.where(Visita.igreja_id == igreja_id), qe.where(EstudoBiblico.igreja_id == igreja_id)
    visitados = {v for v in s.scalars(select(Visita.membro_id).where(Visita.membro_id.is_not(None),
                                                                     Visita.data >= hoje - timedelta(days=90)))}
    return {"visitas_mes": s.scalar(qv), "estudos_ativos": s.scalar(qe), "mes": hoje.month,
            "sem_visita_90d": sum(1 for m in _membros(s, igreja_id) if m.id not in visitados)}


def _geral(v: IndicadorValor | None) -> dict | None:
    if v is None:
        return None
    return {"pontos": v.pontos, "monte": v.monte, "nivel": v.nivel, "variacao_mes": v.variacao_mes}


def _boletim(of: dict[str, IndicadorValor], boletim: str) -> dict | None:
    """Um boletim de uma igreja ou do distrito: geral, indicadores na ordem do catálogo e os 3 mais fracos."""
    if not of:
        return None
    nomes = {i.codigo: i.nome for i in CATALOGO[boletim]}
    fracos = sorted((v for k, v in of.items() if k != "geral" and v.pontos is not None), key=lambda v: v.pontos)[:3]
    return {
        "boletim": boletim,
        "periodo": next(iter(of.values())).periodo,
        "geral": _geral(of.get("geral")),
        "indicadores": [{"codigo": i.codigo, "nome": i.nome, "valor": of[i.codigo].valor,
                         "pessoas": of[i.codigo].pessoas, "pontos": of[i.codigo].pontos}
                        for i in CATALOGO[boletim] if i.codigo in of and of[i.codigo].valor is not None],
        "mais_pontos_a_ganhar": [{"codigo": v.indicador, "nome": nomes[v.indicador], "pontos": v.pontos}
                                 for v in fracos],
    }


def _regulares(s: Session, igreja_id: int | None, tipo: str) -> dict | None:
    """Categorias da fidelidade do ACMS (recorrentes, sazonais, pontuais, nenhum, regulares 4+, total);
    None se ainda não importada."""
    periodo = s.scalar(select(func.max(FidelidadeMembro.periodo)).where(FidelidadeMembro.tipo == tipo))
    if periodo is None:
        return None
    q = (select(FidelidadeMembro.meses).join(Membro, Membro.id == FidelidadeMembro.membro_id)
         .where(FidelidadeMembro.periodo == periodo, FidelidadeMembro.tipo == tipo, Membro.e_membro))
    if igreja_id:
        q = q.where(Membro.igreja_id == igreja_id)
    return fidelidade.contar(list(s.scalars(q)))


def _fidelidade(s: Session, igreja_id: int | None) -> dict:
    out = {}
    for tipo in ("dizimo", "oferta"):
        out[tipo] = _regulares(s, igreja_id, tipo)
    return out


def _escola_sabatina(s: Session, igreja_id: int | None) -> dict | None:
    """Escola Sabatina por pessoa (Minha ES), quando a igreja foi importada."""
    periodo = s.scalar(select(func.max(PresencaES.periodo)).where(PresencaES.igreja_id == igreja_id)) \
        if igreja_id else None
    if periodo is None:
        return None
    regs = list(s.scalars(select(PresencaES).where(PresencaES.igreja_id == igreja_id,
                                                   PresencaES.periodo == periodo)))
    return {"periodo": periodo, "fonte": "Minha ES", "matriculados": len(regs),
            "vieram": sum(1 for r in regs if r.presenca > 0),
            "todos_sabados": sum(1 for r in regs if r.presenca == 100),
            "com_licao": sum(r.tem_licao for r in regs), "discipulando": sum(r.discipulando for r in regs)}


def _cruzamentos(s: Session, igreja_id: int | None, of_c1s1: dict[str, IndicadorValor]) -> list[dict]:
    """Leituras que só aparecem juntando ACMS e Power BI (datas diferentes: são aproximações)."""
    out = []
    freq = sum(1 for m in _membros(s, igreja_id) if m.classificacao.startswith("1."))
    eng = of_c1s1.get("engajados")
    if eng is not None and eng.pessoas is not None and freq and freq - eng.pessoas > 0:
        out.append({"tipo": "frequentes_sem_engajar", "frequentes": freq, "engajados": eng.pessoas,
                    "falta": freq - eng.pessoas})
    for cod in ("comunhao", "missao"):
        v = of_c1s1.get(cod)
        if v is not None and v.valor == 0 and freq:
            out.append({"tipo": "chamada_es_nao_lancada", "indicador": cod, "frequentes": freq})
    return out


def dados_ficha_igreja(s: Session, igreja: Igreja, hoje: date) -> dict:
    """Tudo de uma igreja, só dados (sem texto do WhatsApp): serve ao grupo e ao aplicativo."""
    of_c, of_b = _oficiais(s, "c1s1", igreja), _oficiais(s, "bim", igreja)
    rec = _recencia(s)
    return {
        "igreja": {"id": igreja.id, "nome": igreja.nome},
        "cadastro": _cadastro(s, igreja.id, hoje),
        "c1s1": _boletim(of_c, "c1s1"),
        "bim": _boletim(of_b, "bim"),
        "indicadores": _unificados({"c1s1": of_c, "bim": of_b}, rec),
        "mais_atualizado": _mais_atualizado(rec),
        "fidelidade": _fidelidade(s, igreja.id),
        "escola_sabatina": _escola_sabatina(s, igreja.id),
        "cruzamentos": _cruzamentos(s, igreja.id, of_c),
        "acompanhamento": _acompanhamento(s, igreja.id, hoje),
        "comissao_intencional": _comissao_intencional(s, igreja, hoje),
        "novos_na_fe": _novos_na_fe(s, igreja.id, hoje),
        "referencias": dados_referencias(s),
    }


def _novos_na_fe(s: Session, igreja_id: int, hoje: date) -> dict:
    """Quantos batizados nos últimos 12 meses (Data de Batismo do ACMS); os nomes ficam em pastoral/novos_na_fe."""
    from assessor.pastoral import novos_na_fe
    return novos_na_fe.total_da_igreja(s, igreja_id, hoje)


def _comissao_intencional(s: Session, igreja: Igreja, hoje: date) -> dict:
    """Pautas do mês da Comissão Intencional e quantos itens o assessor já preenche (pastoral/comissao_intencional)."""
    from assessor.pastoral import comissao_intencional
    return comissao_intencional.dados_resumo(s, igreja, hoje)


def ficha_igreja(s: Session, igreja: Igreja, hoje: date) -> str:
    return painel_whatsapp.ficha_igreja(dados_ficha_igreja(s, igreja, hoje))


def _valor(of: dict[str, IndicadorValor], codigo: str) -> float | None:
    return of[codigo].valor if of.get(codigo) else None


def _valor_atual(ofs: dict[str, dict[str, IndicadorValor]], rec: dict[str, tuple[str, str]],
                 codigo: str) -> float | None:
    """O número do boletim mais atualizado que tem esse indicador."""
    for b in sorted(ofs, key=lambda b: rec.get(b, ("", "")), reverse=True):
        if (v := _valor(ofs[b], codigo)) is not None:
            return v
    return None


def dados_distrito(s: Session, hoje: date) -> dict:
    """O distrito e uma linha por igreja, só dados (sem texto do WhatsApp)."""
    igrejas = []
    rec = _recencia(s)
    for i in s.scalars(select(Igreja).order_by(Igreja.nome)):
        ms = _membros(s, i.id)
        oc, ob = _oficiais(s, "c1s1", i), _oficiais(s, "bim", i)
        reg = _regulares(s, i.id, "dizimo")
        ci = _comissao_intencional(s, i, hoje)
        igrejas.append({
            "id": i.id, "nome": i.nome, "membros": len(ms),
            "frequentes": sum(1 for m in ms if m.classificacao.startswith("1.")),
            "no_c1s1": oc.get("geral") is not None,
            "c1s1_pontos": oc["geral"].pontos if oc.get("geral") else None,
            "dizimistas": _valor_atual({"c1s1": oc, "bim": ob}, rec, "dizimistas"),
            "comunhao": _valor(ob, "comunhao"),
            "presenca_es": _valor(ob, "presenca_es"),
            "dizimo_regulares": reg["regulares"] if reg else None, "dizimo_total": reg["total"] if reg else None,
            "dizimo_recorrentes": reg["recorrentes"] if reg else None,
            "ci_com_dados": ci["com_dados"], "ci_total": ci["total"],
            "novos_na_fe": _novos_na_fe(s, i.id, hoje)["total"],
        })
    return {
        "c1s1_geral": _geral(_oficiais(s, "c1s1", None).get("geral")),
        "bim_geral": _geral(_oficiais(s, "bim", None).get("geral")),
        "cadastro": _cadastro(s, None, hoje),
        "fidelidade": _fidelidade(s, None),
        "igrejas": igrejas,
        "acompanhamento": _acompanhamento(s, None, hoje),
        "referencias": dados_referencias(s),
    }


def visao_distrito(s: Session, hoje: date) -> str:
    return painel_whatsapp.visao_distrito(dados_distrito(s, hoje))


def nomes_indicadores() -> dict[str, str]:
    """código → nome, juntando os dois boletins (para a IA escolher)."""
    out: dict[str, str] = {}
    for b in CATALOGO:
        for i in CATALOGO[b]:
            out.setdefault(i.codigo, i.nome)
    return out


def dados_indicador(s: Session, codigo: str, igreja: Igreja | None) -> dict:
    """Um indicador numa igreja ou no distrito, só dados. O mesmo número nos dois boletins: vale o mais atualizado."""
    nome = nomes_indicadores().get(codigo)
    d = {"codigo": codigo, "nome": nome, "igreja": igreja.nome if igreja else None, "fontes": [],
         "referencias": dados_referencias(s)}
    if nome is None:
        d["conhecidos"] = list(nomes_indicadores().values())
        return d
    boletins = list(CATALOGO)
    if codigo in MESMA_DEFINICAO:
        rec = _recencia(s)
        boletins.sort(key=lambda x: rec.get(x, ("", "")), reverse=True)
    for b in boletins:
        if codigo not in {i.codigo for i in CATALOGO[b]}:
            continue
        v = _oficiais(s, b, igreja).get(codigo)
        if v is None or v.valor is None:
            continue
        if d["fontes"] and codigo in MESMA_DEFINICAO:
            break
        por = []
        if igreja is None:  # no distrito, mostra também por igreja
            linhas = s.scalars(select(IndicadorValor).filter_by(boletim=b, periodo=v.periodo, escopo="igreja",
                                                                indicador=codigo, fonte="oficial"))
            por = [{"igreja": x.igreja, "igreja_id": x.igreja_id, "valor": x.valor}
                   for x in sorted((x for x in linhas if x.valor is not None), key=lambda x: (-x.valor, x.igreja))]
        d["fontes"].append({"boletim": b, "periodo": v.periodo, "valor": v.valor,
                            "base": DEFINICOES.get(codigo, {}).get(b), "pessoas": v.pessoas, "pontos": v.pontos,
                            "meta": v.meta, "crescimento": v.crescimento, "por_igreja": por})
    return d


def dados_historico(s: Session, codigo: str, igreja: Igreja | None) -> dict:
    """Um indicador mês a mês (cada boletim que o tem), para o gráfico de evolução. Só os meses gravados."""
    q = select(IndicadorValor).filter_by(indicador=codigo, fonte="oficial").order_by(IndicadorValor.periodo)
    q = q.filter_by(escopo="igreja", igreja_id=igreja.id) if igreja else q.filter_by(escopo="distrito", igreja="")
    series: dict[str, list[dict]] = {}
    for v in s.scalars(q):
        if v.valor is not None:
            series.setdefault(v.boletim, []).append({"periodo": v.periodo, "valor": v.valor, "pontos": v.pontos})
    return {"codigo": codigo, "nome": nomes_indicadores().get(codigo), "igreja": igreja.nome if igreja else None,
            "series": [{"boletim": b, "pontos": p} for b, p in series.items()]}


def consultar_indicador(s: Session, codigo: str, igreja: Igreja | None) -> str:
    return painel_whatsapp.indicador(dados_indicador(s, codigo, igreja))
