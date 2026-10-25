"""Regras da agenda: leitura de eventos, conflitos, calendários do assessor e rotina recorrente."""
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from assessor.agenda import agenda_whatsapp
from assessor.agenda.rotina_padrao import CALENDARIOS, DIAS, NOMES_ANTIGOS, itens_padrao
from assessor.comum import normalizar
from assessor.google.calendar import AgendaAPI
from assessor.models import Calendario, RotinaItem

FUSO = ZoneInfo("America/Sao_Paulo")
RRULE_DIAS = ["MO", "TU", "WE", "TH", "FR", "SA", "SU"]


@dataclass
class Evento:
    titulo: str
    inicio: datetime
    fim: datetime
    dia_inteiro: bool
    calendario: str
    ocupado: bool = True


def _evento(item: dict, calendario: str) -> Evento | None:
    if item.get("status") == "cancelled":
        return None
    st, en = item.get("start") or {}, item.get("end") or {}
    titulo = item.get("summary") or "(sem título)"
    ocupado = item.get("transparency") != "transparent"
    if "date" in st:
        ini = datetime.combine(date.fromisoformat(st["date"]), time(0), FUSO)
        fim = datetime.combine(date.fromisoformat(en.get("date", st["date"])), time(0), FUSO)
        return Evento(titulo, ini, fim, True, calendario, ocupado)
    if "dateTime" not in st:
        return None
    ini = _com_fuso(st["dateTime"], st.get("timeZone"))
    fim = _com_fuso(en.get("dateTime", st["dateTime"]), en.get("timeZone") or st.get("timeZone"))
    return Evento(titulo, ini, fim, False, calendario, ocupado)


def _com_fuso(valor: str, fuso: str | None) -> datetime:
    """Horário do Google com fuso; se vier sem (horário local + timeZone à parte), usa o fuso informado."""
    dt = datetime.fromisoformat(valor)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=ZoneInfo(fuso) if fuso else FUSO)
    return dt.astimezone(FUSO)


def _calendario_visivel(cal: dict) -> bool:
    return bool(cal.get("selected") or cal.get("primary") or cal.get("accessRole") in ("owner", "writer"))


# Categoria → pedaços do nome do calendário (sem acento, minúsculo). Pega os calendários do assessor e os que
# o pastor já tinha (ex.: "Calendário ANP - Secretaria", "Rotina de Trabalho Pastoral").
CATEGORIAS: dict[str, tuple[str, ...]] = {
    "associacao": ("secretaria",),  # agenda anual da ANP e da secretaria ("Calendário ANP - Secretaria")
    "eventos": ("eventos anp", "agenda oficial"),  # atividades anuais da Associação e do distrito (PDF anual)
    "anp": ("anp",),  # as duas acima juntas
    "itinerario": ("itinerario",),  # atendimentos nas igrejas locais
    "rotina": ("rotina",),  # rotina semanal, pessoal e particular
    "visitas": ("visita",),
    "estudos": ("estudo",),
    "reunioes": ("reuni", "comiss"),
    "pessoal": ("pessoal", "familia"),
    "distritais": ("distrit",),
}
_PALAVRAS_VAZIAS = {"de", "da", "do", "das", "dos", "e", "a", "o", "em", "no", "na", "com", "para", "pra"}


def _norm(t: str) -> str:
    return normalizar(t)


def da_categoria(nome_calendario: str, categoria: str | None) -> bool:
    return categoria is None or any(p in _norm(nome_calendario) for p in CATEGORIAS.get(categoria, ()))


def titulos_parecidos(a: str, b: str) -> bool:
    """'Culto' × 'Culto de quarta', 'Escola Sabatina' × 'ESCOLA SABATINA - 9h' → parecidos."""
    na, nb = _norm(a), _norm(b)
    if not na or not nb:
        return False
    ca, cb = na.replace(" ", ""), nb.replace(" ", "")  # "Celebra Teen" × "Celebrateen"
    if na in nb or nb in na or ca in cb or cb in ca:
        return True
    pa = {p for p in na.split() if p not in _PALAVRAS_VAZIAS}
    pb = {p for p in nb.split() if p not in _PALAVRAS_VAZIAS}
    return bool(pa and pb) and len(pa & pb) / min(len(pa), len(pb)) >= 0.6


_GENERICAS = {"culto", "cultos", "reuniao", "reunioes", "comissao", "comissoes", "programacao", "programa", "evento",
              "eventos", "igreja", "iasd", "santa", "sao", "dia", "todo"}


def palavras_distintivas(t: str) -> set[str]:
    """Palavras que identificam um compromisso ('Culto em Sertaneja' → {'sertaneja'})."""
    return {p for p in _norm(t).split() if p not in _PALAVRAS_VAZIAS and p not in _GENERICAS and len(p) > 2}


def mesmo_compromisso(titulo: str, local: str, outro_titulo: str) -> bool:
    """Para cruzar um evento lido (PDF) com um do Google no mesmo dia, sem confundir um 'Culto' genérico da rotina
    com 'Culto em Sertaneja'. Se o evento tem palavras próprias (igreja, 'Nomeações', 'Ceia'…), o outro precisa ter
    pelo menos uma delas."""
    proprias = palavras_distintivas(titulo) or palavras_distintivas(local)
    if proprias:
        outro = _norm(outro_titulo)
        return bool(proprias & set(outro.split())) or any(len(p) >= 4 and p in outro.replace(" ", "")
                                                            for p in proprias)
    return titulos_parecidos(titulo, outro_titulo)


def eventos_periodo(api: AgendaAPI, inicio: datetime, fim: datetime, categoria: str | None = None) -> list[Evento]:
    """Eventos dos calendários visíveis (ou só de uma categoria). O mesmo compromisso presente em vários
    calendários — mesmo horário e título parecido — aparece uma vez só."""
    todos: list[Evento] = []
    for cal in api.listar_calendarios():
        nome = cal.get("summaryOverride") or cal.get("summary", "")
        if not _calendario_visivel(cal) or not da_categoria(nome, categoria):
            continue
        for item in api.listar_eventos(cal["id"], inicio, fim):
            if (e := _evento(item, nome)) is not None:
                todos.append(e)
    # compara só eventos do mesmo horário (rápido mesmo com um ano inteiro de agenda)
    por_horario: dict[tuple, list[Evento]] = {}
    unicos: list[Evento] = []
    for e in sorted(todos, key=lambda e: (e.inicio, e.fim, e.titulo)):
        mesmos = por_horario.setdefault((e.inicio, e.fim, e.dia_inteiro), [])
        if not any(titulos_parecidos(u.titulo, e.titulo) for u in mesmos):
            mesmos.append(e)
            unicos.append(e)
    return unicos


def conflitos(eventos: list[Evento]) -> list[tuple[Evento, Evento]]:
    """Pares de compromissos com horário que se sobrepõem (dia inteiro e 'livre' não contam)."""
    com_hora = [e for e in eventos if not e.dia_inteiro and e.ocupado]
    pares = []
    for i, a in enumerate(com_hora):
        for b in com_hora[i + 1:]:
            if b.inicio >= a.fim:
                break
            if a.inicio < b.fim:
                pares.append((a, b))
    return pares


def _hora(dt: datetime) -> str:
    return dt.strftime("%H:%M")


def nome_dia(d: date) -> str:
    return f"{DIAS[d.weekday()].capitalize()}, {d:%d/%m}"


def _evento_dados(e: Evento) -> dict:
    return {"titulo": e.titulo, "inicio": e.inicio.isoformat(), "fim": e.fim.isoformat(),
            "dia_inteiro": e.dia_inteiro, "calendario": e.calendario, "ocupado": e.ocupado}


def dados_por_dia(eventos: list[Evento], inicio: date, fim: date, avisos: dict[date, str] | None = None) -> dict:
    """Agenda por dia, só dados: eventos de cada dia, rotina pausada (férias, viagem…) e conflitos de horário."""
    avisos = avisos or {}
    dias = []
    d = inicio
    while d <= fim:
        do_dia = [e for e in eventos if e.inicio.date() <= d < (e.fim.date() if e.dia_inteiro else d + timedelta(1))
                  and (e.dia_inteiro or e.inicio.date() == d)]
        dias.append({"data": d.isoformat(), "pausa": avisos.get(d), "eventos": [_evento_dados(e) for e in do_dia]})
        d += timedelta(1)
    pares = [(a, b) for a, b in conflitos(eventos) if inicio <= a.inicio.date() <= fim]
    return {"inicio": inicio.isoformat(), "fim": fim.isoformat(), "dias": dias,
            "conflitos": [{"a": a.titulo, "b": b.titulo, "dia_semana": a.inicio.weekday(),
                           "inicio": max(a.inicio, b.inicio).isoformat(), "fim": min(a.fim, b.fim).isoformat()}
                          for a, b in pares]}


def formatar(eventos: list[Evento], inicio: date, fim: date, avisos: dict[date, str] | None = None) -> str:
    """Agenda por dia no texto do grupo. `avisos`: dias com a rotina pausada (férias, viagem…) → motivo."""
    return agenda_whatsapp.dias(dados_por_dia(eventos, inicio, fim, avisos))


def garantir_calendarios(s: Session, api: AgendaAPI) -> dict[str, str]:
    """Cria só os calendários que faltam (reexecutar não duplica) e renomeia os do assessor que mudaram de nome.
    Devolve chave → ID do Google."""
    lista = api.listar_calendarios()
    por_nome = {c.get("summary"): c["id"] for c in lista}
    nome_por_id = {c["id"]: c.get("summary") for c in lista}
    resultado = {}
    for chave, nome in CALENDARIOS.items():
        reg = s.scalar(select(Calendario).where(Calendario.chave == chave))
        gid = (por_nome.get(nome) or (reg.google_id if reg and reg.google_id in nome_por_id else "")
               or next((por_nome[a] for a in NOMES_ANTIGOS.get(chave, ()) if a in por_nome), ""))
        if not gid:
            gid = api.criar_calendario(nome, FUSO.key)["id"]
        elif nome_por_id.get(gid) != nome and hasattr(api, "renomear_calendario"):
            api.renomear_calendario(gid, nome)  # só calendários criados pelo assessor chegam aqui
        if reg is None:
            reg = Calendario(chave=chave, nome=nome)
            s.add(reg)
        reg.google_id, reg.nome = gid, nome
        resultado[chave] = gid
    s.commit()
    return resultado


def garantir_rotina(s: Session) -> None:
    if s.scalar(select(RotinaItem.id).limit(1)) is None:
        s.add_all(RotinaItem(**i) for i in itens_padrao())
        s.commit()


def rotina_pendente(s: Session) -> list[RotinaItem]:
    return list(s.scalars(select(RotinaItem).where(RotinaItem.ativo, ~RotinaItem.condicional,
                                                   RotinaItem.google_event_id == "")
                          .order_by(RotinaItem.dia_semana, RotinaItem.inicio)))


def corpo_rotina(item: RotinaItem, hoje: date) -> dict:
    d = hoje + timedelta((item.dia_semana - hoje.weekday()) % 7)
    descricao = "Rotina semanal (Meu Assessor)."
    if item.horario_estimado:
        descricao += " Horário estimado — ajuste se precisar."
    if item.observacao:
        descricao += f" {item.observacao}."
    if item.inicio is None:
        inicio, fim = {"date": d.isoformat()}, {"date": (d + timedelta(1)).isoformat()}
    else:
        inicio = {"dateTime": datetime.combine(d, item.inicio).isoformat(), "timeZone": FUSO.key}
        fim = {"dateTime": datetime.combine(d, item.fim or item.inicio).isoformat(), "timeZone": FUSO.key}
    return {"summary": item.atividade, "description": descricao, "start": inicio, "end": fim,
            "recurrence": [f"RRULE:FREQ=WEEKLY;BYDAY={RRULE_DIAS[item.dia_semana]}"],
            "extendedProperties": {"private": {"origem": "meu-assessor", "rotina_id": str(item.id)}}}


def criar_rotina(s: Session, api: AgendaAPI, ids: dict[str, str], hoje: date) -> int:
    """Cria os eventos recorrentes que ainda não existem. Grava um a um: se cair no meio, retoma sem duplicar."""
    n = 0
    for item in rotina_pendente(s):
        ev = api.criar_evento(ids[item.calendario_chave], corpo_rotina(item, hoje))
        item.google_event_id = ev["id"]
        s.commit()
        n += 1
    return n


def descrever_rotina(s: Session) -> str:
    itens = list(s.scalars(select(RotinaItem).where(RotinaItem.ativo)
                           .order_by(RotinaItem.dia_semana, RotinaItem.inicio)))
    linhas, dia_atual = [], None
    for i in itens:
        if i.dia_semana != dia_atual:
            dia_atual = i.dia_semana
            linhas.append(f"*{DIAS[i.dia_semana].capitalize()}*")
        quando = "dia todo" if i.inicio is None else f"{i.inicio:%H:%M}–{i.fim:%H:%M}" if i.fim else f"{i.inicio:%H:%M}"
        marcas = (" _(horário estimado)_" if i.horario_estimado else "") + (" _(não vou fixar: só quando tiver)_"
                                                                          if i.condicional else "")
        linhas.append(f"• {quando} {i.atividade}{marcas}")
    return "\n".join(linhas)
