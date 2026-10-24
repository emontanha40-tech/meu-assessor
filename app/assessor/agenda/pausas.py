"""Pausas da rotina semanal: férias, viagens e eventos fora.

Os períodos fora são descobertos nos calendários do pastor e no itinerário (não na agenda da Associação,
que traz eventos de que ele não necessariamente participa). O pastor confirma; durante a pausa a rotina some
das respostas do assessor e dá lugar a um aviso. O Google não é alterado.
"""
from dataclasses import replace
from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from assessor.agenda import servico
from assessor.agentes.base import FUSO, Contexto, Resultado
from assessor.models import AgendaFonte, EventoAnp, PausaRotina

PALAVRAS_FORA = ("ferias", "viagem", "escola de evangelismo", "concilio", "retiro", "licenca", "recesso",
                 "congresso", "reuniao de pastores")
DIAS_A_FRENTE = 120


def _e_fora(titulo: str) -> bool:
    t = servico._norm(titulo)
    return any(p in t for p in PALAVRAS_FORA)


def pausas(s: Session, inicio: date | None = None, fim: date | None = None) -> list[PausaRotina]:
    q = select(PausaRotina).order_by(PausaRotina.inicio)
    if inicio is not None:
        q = q.where(PausaRotina.fim >= inicio)
    if fim is not None:
        q = q.where(PausaRotina.inicio <= fim)
    return list(s.scalars(q))


def pausa_no_dia(lista: list[PausaRotina], d: date) -> PausaRotina | None:
    return next((p for p in lista if p.inicio <= d <= p.fim), None)


def aplicar(eventos: list[servico.Evento], lista: list[PausaRotina]) -> tuple[list[servico.Evento], dict[date, str]]:
    """Tira os eventos da rotina nos dias pausados e devolve o aviso de cada dia."""
    if not lista:
        return eventos, {}
    avisos: dict[date, str] = {}
    saida = []
    for e in eventos:
        p = pausa_no_dia(lista, e.inicio.date())
        if p is not None and servico.da_categoria(e.calendario, "rotina"):
            avisos[e.inicio.date()] = p.motivo or "pausa"
            continue
        saida.append(e)
    return saida, avisos


def igrejas_do_itinerario(s: Session, inicio: date, fim: date) -> dict[date, EventoAnp]:
    """Dia → atendimento do itinerário naquele dia (ex.: 'Culto em Sertaneja'), só os sem horário (a igreja do dia)."""
    fonte = s.scalar(select(AgendaFonte).where(AgendaFonte.tipo == "itinerario", AgendaFonte.status == "processada")
                     .order_by(AgendaFonte.versao.desc()))
    if fonte is None:
        return {}
    dias: dict[date, EventoAnp] = {}
    for e in s.scalars(select(EventoAnp).where(EventoAnp.fonte_id == fonte.id, EventoAnp.status != "ignorado",
                                               EventoAnp.hora_inicio.is_(None), EventoAnp.data_inicio >= inicio,
                                               EventoAnp.data_inicio <= fim)):
        t = servico._norm(e.titulo)
        if (t.startswith("culto") or "santa ceia" in t) and e.data_fim is None:
            dias[e.data_inicio] = e
    return dias


def adaptar(s: Session, eventos: list[servico.Evento], inicio: date, fim: date
            ) -> tuple[list[servico.Evento], dict[date, str]]:
    """A rotina se adapta ao itinerário: some nos dias pausados e o 'Culto' da rotina ganha a igreja do dia."""
    eventos, avisos = aplicar(eventos, pausas(s, inicio, fim))
    igrejas = igrejas_do_itinerario(s, inicio, fim)
    if not igrejas:
        return eventos, avisos
    saida: list[servico.Evento] = []
    adaptados: set[date] = set()
    for e in eventos:
        it = igrejas.get(e.inicio.date())
        if (it is not None and not e.dia_inteiro and servico.da_categoria(e.calendario, "rotina")
                and servico._norm(e.titulo).startswith("culto")):
            saida.append(replace(e, titulo=it.titulo))  # "Culto" → "Culto em Sertaneja", no horário da rotina
            adaptados.add(e.inicio.date())
        else:
            saida.append(e)
    # a linha "Sertaneja" (dia todo) do mesmo dia vira redundante quando o culto já mostra a igreja
    return [e for e in saida if not (e.dia_inteiro and e.inicio.date() in adaptados and servico.mesmo_compromisso(
        igrejas[e.inicio.date()].titulo, igrejas[e.inicio.date()].local, e.titulo))], avisos


def periodos_fora(ctx: Contexto) -> list[tuple[date, date, str]]:
    """Períodos fora ainda sem pausa: eventos de dia inteiro com férias/viagem/escola/concílio/retiro…"""
    hoje = ctx.agora.date()
    achados: list[tuple[date, date, str]] = []
    if ctx.agenda is not None:
        ini = datetime.combine(hoje, datetime.min.time(), FUSO)
        for e in servico.eventos_periodo(ctx.agenda, ini, ini + timedelta(days=DIAS_A_FRENTE)):
            if (e.dia_inteiro and _e_fora(e.titulo) and not servico.da_categoria(e.calendario, "associacao")
                    and not servico.da_categoria(e.calendario, "eventos")):
                ultimo = max((e.fim - timedelta(1)).date(), e.inicio.date())  # evento sem fim certo = 1 dia
                achados.append((e.inicio.date(), ultimo, e.titulo.strip()))
    fonte = ctx.s.scalar(select(AgendaFonte).where(AgendaFonte.tipo == "itinerario", AgendaFonte.status == "processada")
                         .order_by(AgendaFonte.versao.desc()))
    if fonte is not None:
        for e in ctx.s.scalars(select(EventoAnp).where(EventoAnp.fonte_id == fonte.id, EventoAnp.status != "ignorado",
                                                       EventoAnp.hora_inicio.is_(None))):
            if _e_fora(e.titulo) and (e.data_fim or e.data_inicio) >= hoje:
                achados.append((e.data_inicio, e.data_fim or e.data_inicio,
                                e.titulo + (f" ({e.local})" if e.local else "")))
    # o mesmo período pode vir de duas fontes com datas um pouco diferentes: junta e fica com o maior
    juntos: list[list] = []
    for ini, fim, motivo in sorted(achados):
        if juntos and ini <= juntos[-1][1] + timedelta(1):
            juntos[-1][1] = max(juntos[-1][1], fim)
        else:
            juntos.append([ini, fim, motivo])
    manuais = [p for p in pausas(ctx.s, hoje) if p.origem != "automatica"]
    return [(max(ini, hoje), fim, motivo[:160]) for ini, fim, motivo in juntos
            if fim >= hoje and not any(p.inicio <= ini and fim <= p.fim for p in manuais)]


def atualizar_automaticas(ctx: Contexto) -> list[PausaRotina]:
    """A rotina se adapta ao itinerário: refaz as pausas automáticas (daqui pra frente) a partir dos períodos fora.
    Pausas pedidas pelo pastor não são tocadas."""
    hoje = ctx.agora.date()
    for p in ctx.s.scalars(select(PausaRotina).where(PausaRotina.origem == "automatica", PausaRotina.fim >= hoje)):
        ctx.s.delete(p)
    ctx.s.flush()
    novas = [PausaRotina(inicio=i, fim=f, motivo=m, origem="automatica") for i, f, m in periodos_fora(ctx)]
    ctx.s.add_all(novas)
    ctx.s.commit()
    return novas


def _quando(ini: date, fim: date) -> str:
    return f"{ini:%d/%m}" + (f" a {fim:%d/%m/%Y}" if fim != ini else "")


def adaptar_agora(ctx: Contexto) -> Resultado:
    """Refaz na hora as pausas automáticas a partir do itinerário e mostra como a rotina ficou."""
    if ctx.agenda is not None:
        atualizar_automaticas(ctx)
    return Resultado("rotina", "A rotina segue o seu itinerário: nos dias fora ela sai sozinha e o culto mostra a "
                               "igreja do dia.\n\n" + listar(ctx), "agenda")


def exec_pausar(ctx: Contexto, payload: dict) -> str:
    """Confirmações antigas (antes das pausas automáticas)."""
    criadas = [PausaRotina(inicio=date.fromisoformat(i), fim=date.fromisoformat(f), motivo=m, origem="sugerida")
               for i, f, m in payload["periodos"]]
    ctx.s.add_all(criadas)
    ctx.s.commit()
    return f"Pronto! Rotina pausada em {len(criadas)} período(s). 🏖️ Manda *pausas da rotina* pra ver."


EXECUTORES = {"pausar_rotina": exec_pausar}


def pausar(ctx: Contexto, inicio: date, fim: date, motivo: str) -> str:
    if fim < inicio:
        inicio, fim = fim, inicio
    ctx.s.add(PausaRotina(inicio=inicio, fim=fim, motivo=motivo.strip()[:160] or "pausa", origem="pastor"))
    ctx.s.commit()
    return f"Pronto! Rotina pausada {_quando(inicio, fim)}" + (f" ({motivo.strip()})" if motivo.strip() else "") + ". 🏖️"


def listar(ctx: Contexto) -> str:
    lista = pausas(ctx.s, ctx.agora.date())
    if not lista:
        return ("Nenhuma pausa da rotina daqui pra frente (não achei férias, viagens nem eventos fora). "
                "Se quiser, fala: \"pausa a rotina de 10 a 12/11, viagem a Maringá\".")
    linhas = ["*Pausas da rotina:*"]
    linhas += [f"{n}. {_quando(p.inicio, p.fim)} — {p.motivo}" + (" _(do itinerário)_" if p.origem == "automatica"
                                                                  else "")
               for n, p in enumerate(lista, start=1)]
    linhas.append("\nPra tirar uma: \"tira a pausa 2\". As do itinerário voltam se continuarem no itinerário.")
    return "\n".join(linhas)


def remover(ctx: Contexto, numeros: list[int]) -> str:
    lista = pausas(ctx.s, ctx.agora.date())
    alvo = [lista[n - 1] for n in numeros if 1 <= n <= len(lista)]
    if not alvo:
        return "Não achei essa pausa. Manda *pausas da rotina* pra ver os números."
    for p in alvo:
        ctx.s.delete(p)
    ctx.s.commit()
    return f"Tirei {len(alvo)} pausa(s). A rotina volta a valer nesses dias."
