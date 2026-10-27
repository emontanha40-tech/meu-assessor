"""Alertas (etapa G): calculados na hora, a partir dos dados que o assessor já tem. Nada novo roda sozinho.

Cada tipo pode ser ligado ou desligado pelo pastor ("desligar alerta de queda"), na preferência
"alerta:<tipo>" (sem preferência = ligado, decisão do pastor em 26/10/2026). Sempre por igreja: cada alerta diz
a igreja (ou "distrito"/"sistema") e de onde veio o número. Só números agregados, nenhum nome de pessoa.
"""
from dataclasses import dataclass
from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from assessor import automacoes
from assessor.agentes.base import FUSO
from assessor.comum import mes_extenso, normalizar
from assessor.indicadores import lembrete, leituras, painel
from assessor.indicadores.catalogo import CATALOGO, MESMA_DEFINICAO, ROTULOS
from assessor.models import Igreja, IndicadorValor, Preferencia

QUEDA_MINIMA = 5.0  # pontos percentuais de um mês para o outro
ATRASO_LEITURA = 3  # dias depois do dia em que o boletim costuma sair


@dataclass(frozen=True)
class Tipo:
    codigo: str
    nome: str
    descricao: str
    icone: str
    palavras: tuple[str, ...]  # como o pastor chama este alerta ("desligar alerta de queda")


TIPOS = (
    Tipo("automacao", "Falha de automação", "rotina automática que falhou ou está pausada", "🛠️",
         ("automacao", "automacoes", "falha", "falhas", "rotina", "rotinas")),
    Tipo("leitura", "Leitura atrasada", "boletim do Power BI do mês fechado ainda não lido", "📥",
         ("leitura", "leituras", "atrasada", "atrasadas", "boletim", "boletins", "power bi")),
    Tipo("meta", "Abaixo da meta", "indicador abaixo da meta do mês (na igreja: abaixo da meta do distrito)", "🎯",
         ("meta", "metas")),
    Tipo("queda", "Queda no mês", f"pontuação do 7Mount ou indicador que caiu {QUEDA_MINIMA:.0f}+ pontos "
         "percentuais em relação ao mês anterior", "📉", ("queda", "quedas", "caiu", "caida")),
    Tipo("chamada_es", "Chamada da ES não lançada", "comunhão, missão ou presença na ES em 0% numa igreja com "
         "frequentes", "📋", ("chamada", "escola sabatina", "es", "zerado", "zerada")),
    Tipo("dizimo", "Frequentes sem dízimo regular", "frequentes no ACMS que ainda não aparecem como engajados "
         "(4+ dízimos em 12 meses) no Power BI", "💛", ("dizimo", "dizimos", "dizimistas", "fidelidade")),
)
POR_CODIGO = {t.codigo: t for t in TIPOS}
CHAVE = "alerta:"


# ---------------- ligar e desligar ----------------

def ligados(s: Session) -> set[str]:
    desligados = {p.chave.removeprefix(CHAVE) for p in s.scalars(
        select(Preferencia).where(Preferencia.chave.like(f"{CHAVE}%"), Preferencia.valor == "desligado"))}
    return {t.codigo for t in TIPOS} - desligados


def identificar(texto: str) -> list[str]:
    """Tipos citados na frase ("queda", "metas e quedas"); "todos" = todos."""
    t = f" {normalizar(texto)} "
    if " todos " in t or " todas " in t:
        return [x.codigo for x in TIPOS]
    return [x.codigo for x in TIPOS if any(f" {normalizar(p)} " in t for p in x.palavras)]


def mudar(s: Session, codigos: list[str], ligar: bool) -> None:
    for c in codigos:
        chave = CHAVE + c
        pref = s.scalar(select(Preferencia).where(Preferencia.chave == chave))
        if pref is None:
            s.add(Preferencia(chave=chave, valor="ligado" if ligar else "desligado", origem="pastor"))
        else:
            pref.valor = "ligado" if ligar else "desligado"
    s.commit()


# ---------------- cálculo ----------------

def _rotulo(boletim: str, periodo: str) -> str:
    return f"{ROTULOS[boletim]} {mes_extenso(periodo)}"


def _linhas(s: Session, boletim: str, periodo: str) -> list[IndicadorValor]:
    return list(s.scalars(select(IndicadorValor).filter_by(boletim=boletim, periodo=periodo, fonte="oficial")))


def _ultimos(s: Session) -> dict[str, str]:
    return {b: p for b in CATALOGO if (p := leituras.ultimo_periodo(s, b))}


def _nomes() -> dict[str, str]:
    return {i.codigo: i.nome for b in CATALOGO.values() for i in b}


def _chave_escopo(v: IndicadorValor) -> int | None:
    return v.igreja_id if v.escopo == "igreja" else None


def _sem_repetir(linhas: list[tuple[str, IndicadorValor]]) -> list[tuple[str, IndicadorValor]]:
    """Mesmo indicador nos dois boletins (dizimistas, ofertantes, batismos): fica só o mais atualizado."""
    melhor: dict[tuple, tuple[str, IndicadorValor]] = {}
    fora = []
    for b, v in linhas:
        if v.indicador in MESMA_DEFINICAO:
            k = (_chave_escopo(v), v.indicador)
            atual = melhor.get(k)
            if atual is None or (v.periodo, v.coletado_em) > (atual[1].periodo, atual[1].coletado_em):
                melhor[k] = (b, v)
        else:
            fora.append((b, v))
    return fora + list(melhor.values())


def _metas(s: Session, ultimos: dict[str, str], igrejas: dict[int, str]) -> list[dict]:
    nomes, out = _nomes(), []
    por_igreja: dict[int, list[str]] = {}
    linhas = _sem_repetir([(b, v) for b, p in ultimos.items() for v in _linhas(s, b, p)
                           if v.indicador != "geral" and v.valor is not None])
    metas = {(b, v.indicador): v.meta for b, p in ultimos.items() for v in _linhas(s, b, p)
             if v.escopo == "distrito" and v.meta is not None}
    for b, v in sorted(linhas, key=lambda x: (x[0], x[1].indicador)):
        # mesmo indicador nos dois boletins: vale a meta de qualquer um deles
        meta = metas.get((b, v.indicador)) or next((m for (_, cod), m in metas.items()
                                                    if cod == v.indicador and cod in MESMA_DEFINICAO), None)
        if meta is None or v.valor >= meta:
            continue
        item = f"{nomes.get(v.indicador, v.indicador)} {_pct(v.valor)} (meta {_pct(meta)})"
        if v.escopo == "distrito" or v.igreja_id in igrejas:
            por_igreja.setdefault(_chave_escopo(v), {}).setdefault(_rotulo(b, v.periodo), []).append(item)
    # uma linha por igreja (e uma do distrito), agrupada por boletim; na igreja, a meta é a do distrito
    for i, grupos in sorted(por_igreja.items(), key=lambda x: "" if x[0] is None else igrejas[x[0]]):
        texto = " · ".join(f"{rot}: {', '.join(itens)}" for rot, itens in grupos.items())
        out.append(_alerta("meta", i, texto if i is None else "pela meta do distrito, " + texto, igrejas))
    return out


def _quedas(s: Session, ultimos: dict[str, str], igrejas: dict[int, str]) -> list[dict]:
    nomes, out = _nomes(), []
    for b, p in ultimos.items():
        antes = {(_chave_escopo(v), v.indicador): v for v in _linhas(s, b, leituras._anterior(p))}
        por_escopo: dict[int | None, list[str]] = {}
        for v in _linhas(s, b, p):
            if v.escopo == "igreja" and v.igreja_id not in igrejas:
                continue
            k = _chave_escopo(v)
            if v.indicador == "geral":
                if v.variacao_mes is not None and v.variacao_mes < 0:
                    por_escopo.setdefault(k, []).insert(0, f"{ROTULOS[b]} caiu {-v.variacao_mes} pontos no mês"
                                                          + (f" ({v.pontos} pts)" if v.pontos is not None else ""))
                continue
            a = antes.get((k, v.indicador))
            if a is not None and a.valor is not None and v.valor is not None and a.valor - v.valor >= QUEDA_MINIMA:
                por_escopo.setdefault(k, []).append(f"{nomes.get(v.indicador, v.indicador)} de {_pct(a.valor)} "
                                                    f"para {_pct(v.valor)}")
        for k, itens in sorted(por_escopo.items(), key=lambda x: "" if x[0] is None else igrejas[x[0]]):
            out.append(_alerta("queda", k, f"{'; '.join(itens)} - {mes_extenso(p)}", igrejas))
    return out


def _por_igreja(s: Session, ultimos: dict[str, str], igrejas: dict[int, str]) -> list[dict]:
    """Chamada da ES não lançada e frequentes sem dízimo regular (cruzamento ACMS x Power BI)."""
    out = []
    zeradas_bim: dict[int, list[str]] = {}
    if "bim" in ultimos:
        for v in _linhas(s, "bim", ultimos["bim"]):
            if v.escopo == "igreja" and v.indicador in ("presenca_es", "participacao_es") and v.valor == 0:
                zeradas_bim.setdefault(v.igreja_id, []).append(_nomes().get(v.indicador, v.indicador))
    for ig in s.scalars(select(Igreja).where(Igreja.id.in_(igrejas)).order_by(Igreja.nome)):
        cruz = painel._cruzamentos(s, ig.id, painel._oficiais(s, "c1s1", ig))
        freq = sum(1 for m in painel._membros(s, ig.id) if m.classificacao.startswith("1."))
        zeradas = [("Comunhão" if c["indicador"] == "comunhao" else "Missão") for c in cruz
                   if c["tipo"] == "chamada_es_nao_lancada"]
        zeradas += zeradas_bim.get(ig.id, []) if freq else []
        if zeradas:
            out.append(_alerta("chamada_es", ig.id, f"{', '.join(zeradas)} em 0% com {freq} frequentes - "
                                                    "provável chamada da Escola Sabatina não lançada", igrejas))
        for c in cruz:
            if c["tipo"] == "frequentes_sem_engajar":
                out.append(_alerta("dizimo", ig.id, f"{c['falta']} dos {c['frequentes']} frequentes ainda não "
                                                    f"dizimaram 4 vezes em 12 meses ({c['engajados']} engajados "
                                                    "no Power BI)", igrejas))
    return out


def _leituras(s: Session, hoje: date) -> list[dict]:
    return [_alerta("leitura", None, f"{b.nome} de {lembrete.mes_fechado(hoje)} ainda não foi lido (costuma sair "
                                     f"por volta do dia {b.dia}). Quando quiser, lemos juntos.",
                       curto=f"{ROTULOS[b.codigo]} de {lembrete.mes_fechado(hoje)} não lido")
            for b in lembrete.BOLETINS if hoje.day >= b.dia + ATRASO_LEITURA and not lembrete.ja_lido(s, b, hoje)]


def _automacoes(s: Session, agora: datetime) -> list[dict]:
    out = []
    for a in automacoes.dados_painel(s, agora)["automacoes"]:
        if not a["ativa"]:
            out.append(_alerta("automacao", None, f"{a['nome']} está pausada"
                                                  + (f" ({a['motivo_pausa']})" if a["motivo_pausa"] else "")
                                                  + f". Para voltar: *retomar automação {a['comando']}*",
                               curto=f"{a['nome']} pausada (*retomar automação {a['comando']}*)"))
        elif a["ultima"] and a["ultima"]["status"] == "falha":  # falhou e ainda não deu certo depois
            out.append(_alerta("automacao", None, f"{a['nome']} falhou"
                                                  + (f" {a['falhas_hoje']} vez(es) hoje" if a["falhas_hoje"] else
                                                     " na última execução")
                                                  + f". Para tentar de novo: *reexecutar {a['comando']}*",
                               curto=f"{a['nome']} falhou (*reexecutar {a['comando']}*)"))
    return out


def _pct(v: float) -> str:
    return f"{v:.1f}".rstrip("0").rstrip(".").replace(".", ",") + "%"


def _alerta(tipo: str, igreja_id: int | None, texto: str, igrejas: dict[int, str] | None = None,
            curto: str | None = None) -> dict:
    """texto = o alerta completo (app); curto = o rótulo de uma linha (WhatsApp): de quem é o alerta."""
    t = POR_CODIGO[tipo]
    onde = "sistema" if tipo in ("automacao", "leitura") else ("distrito" if igreja_id is None else "igreja")
    igreja = (igrejas or {}).get(igreja_id) if igreja_id is not None else None
    return {"tipo": tipo, "nome": t.nome, "icone": t.icone, "escopo": onde, "igreja_id": igreja_id,
            "igreja": igreja, "texto": texto, "curto": curto or igreja or "distrito"}


def dados_alertas(s: Session, agora: datetime | None = None, igreja: Igreja | None = None) -> dict:
    """Os alertas ligados, só dados (WhatsApp, resumo da manhã e aplicativo). Com igreja: só os dela."""
    agora = agora or datetime.now(FUSO)
    lig = ligados(s)
    todas = {i.id: i.nome for i in s.scalars(select(Igreja))}
    igrejas = {igreja.id: igreja.nome} if igreja else todas
    ultimos = _ultimos(s)
    lista: list[dict] = []
    if igreja is None:
        if "automacao" in lig:
            lista += _automacoes(s, agora)
        if "leitura" in lig:
            lista += _leituras(s, agora.date())
    if "meta" in lig:
        lista += _metas(s, ultimos, igrejas)
    if "queda" in lig:
        lista += _quedas(s, ultimos, igrejas)
    if lig & {"chamada_es", "dizimo"}:
        lista += [a for a in _por_igreja(s, ultimos, igrejas) if a["tipo"] in lig]
    if igreja is not None:
        lista = [a for a in lista if a["igreja_id"] == igreja.id]
    ordem = {t.codigo: n for n, t in enumerate(TIPOS)}
    lista.sort(key=lambda a: (ordem[a["tipo"]], a["escopo"] != "distrito", a["igreja"] or ""))
    return {"agora": agora.isoformat(), "igreja": {"id": igreja.id, "nome": igreja.nome} if igreja else None,
            "alertas": lista,
            "tipos": [{"codigo": t.codigo, "nome": t.nome, "descricao": t.descricao, "icone": t.icone,
                       "ligado": t.codigo in lig} for t in TIPOS],
            "periodos": {b: p for b, p in ultimos.items()}}
