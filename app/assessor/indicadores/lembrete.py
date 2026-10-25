"""Lembrete mensal dos boletins do Power BI.

O assessor ainda não lê os boletins sozinho (a leitura do e-mail institucional depende de aprovação da TI).
Então ele avisa no grupo quando o mês fechado deve ter saído, pelo ciclo observado (C1S1 por volta do dia 9,
Integrados na Missão por volta do dia 16), e diz o que é preciso para a leitura feita junto com o pastor.
Se a leitura do mês ainda não foi gravada, repete a cada REPETIR_DIAS dias (até DIAS_MAX depois do dia
esperado). Para sozinho quando os números do mês fechado entram no banco.
"""
from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from assessor.models import IndicadorValor, Preferencia

REPETIR_DIAS = 2
DIAS_MAX = 12

MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro",
         "novembro", "dezembro"]


@dataclass(frozen=True)
class Boletim:
    codigo: str
    nome: str
    assunto_email: str  # como o e-mail da assinatura chega no Outlook da igreja
    dia: int  # dia do mês em que costuma atualizar (observado em out/2026)


BOLETINS = (
    Boletim("c1s1", "Boletim Estratégico (C1S1)", "Subscription for Boletim Estratégico (Visão Geral)", 9),
    Boletim("bim", "Boletim Integrados na Missão", "Subscription for Boletim Integrados na Missão", 16),
)


def _chave(b: Boletim) -> str:
    return f"lembrete_indicadores:{b.codigo}"


def _periodo_fechado(hoje: date) -> tuple[int, int]:
    return (hoje.year, hoje.month - 1) if hoje.month > 1 else (hoje.year - 1, 12)


def mes_fechado(hoje: date) -> str:
    ano, mes = _periodo_fechado(hoje)
    return f"{MESES[mes - 1]}/{ano}"


def ja_lido(s: Session, b: Boletim, hoje: date) -> bool:
    ano, mes = _periodo_fechado(hoje)
    return s.scalar(select(IndicadorValor.id).filter_by(boletim=b.codigo, periodo=f"{ano}-{mes:02d}",
                                                        fonte="oficial").limit(1)) is not None


def texto(b: Boletim, hoje: date, repeticao: bool = False) -> str:
    if repeticao:
        return (f"🔁 *Lembrete: {b.nome}*\nAinda não lemos os números de *{mes_fechado(hoje)}*. Quando puder, abra "
                "o Claude no PC e me chame: *vamos ler os indicadores*. Confira também se chegou no seu e-mail da "
                f"igreja o \"{b.assunto_email}\" (fica fixado no topo e sinalizado).")
    return (f"📊 *Indicadores do Power BI — {b.nome}*\n"
            f"Pelo ciclo que observamos, os números de *{mes_fechado(hoje)}* devem ter saído "
            f"(costuma atualizar por volta do dia {b.dia}). No seu e-mail da igreja deve ter chegado "
            f"\"{b.assunto_email}\".\n\n"
            "Para lermos juntos, como da última vez:\n"
            "1. Abra o Claude no PC, no projeto Meu Assessor, e me chame: *vamos ler os indicadores*.\n"
            "2. Deixe o Power BI aberto e logado com a sua conta da igreja no navegador do Claude.\n"
            "3. Se puder, exporte do ACMS o CSV de membros atualizado, para eu cruzar com o Power BI.\n\n"
            "Eu leio os indicadores, os pontos do 7Mount, a tabela por igreja e comparo com o mês anterior.")


def _ultimo_aviso(s: Session, b: Boletim) -> date | None:
    pref = s.scalar(select(Preferencia).where(Preferencia.chave == _chave(b)))
    if pref is None or not pref.valor:
        return None
    try:
        return date.fromisoformat(pref.valor if len(pref.valor) == 10 else pref.valor + "-01")  # antigo: AAAA-MM
    except ValueError:
        return None


def pendentes(s: Session, hoje: date) -> list[tuple[Boletim, bool]]:
    """(boletim, é repetição) para cada boletim cujo dia chegou, ainda não lido e sem aviso nos últimos dias."""
    out = []
    for b in BOLETINS:
        if not (b.dia <= hoje.day <= b.dia + DIAS_MAX) or ja_lido(s, b, hoje):
            continue
        ultimo = _ultimo_aviso(s, b)
        avisado_no_mes = ultimo is not None and (ultimo.year, ultimo.month) == (hoje.year, hoje.month)
        if not avisado_no_mes:
            out.append((b, False))
        elif ultimo.day > 1 and hoje - ultimo >= timedelta(days=REPETIR_DIAS):
            out.append((b, True))
    return out


def marcar(s: Session, b: Boletim, hoje: date) -> None:
    pref = s.scalar(select(Preferencia).where(Preferencia.chave == _chave(b)))
    if pref is None:
        pref = Preferencia(chave=_chave(b), valor="", origem="sistema")
        s.add(pref)
    pref.valor = hoje.isoformat()
    s.commit()
