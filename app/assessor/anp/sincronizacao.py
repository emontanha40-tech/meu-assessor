"""Envio dos eventos validados ao calendário 'ANP — Agenda Oficial'. Nunca apaga nada no Google."""
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from assessor.agentes.base import FUSO
from assessor.google.calendar import AgendaAPI
from assessor.models import AgendaFonte, Documento, EventoAnp


ORIGEM_TEXTO = {"anp": "Agenda oficial ANP", "itinerario": "Meu itinerário"}


def corpo_evento(ev: EventoAnp, fonte: AgendaFonte, nome_pdf: str) -> dict:
    origem = ORIGEM_TEXTO.get(fonte.tipo, "Agenda")
    descricao = [f"{origem} — {nome_pdf or 'PDF'} (versão {fonte.versao}, página {ev.pagina})."]
    if ev.departamento:
        descricao.append(f"Departamento: {ev.departamento}.")
    if ev.hora_inicio and not ev.hora_fim:
        descricao.append("Horário de término não informado no documento.")
    if ev.duvida:
        descricao.append(f"Observação da leitura: {ev.duvida}")
    corpo = {"summary": ev.titulo, "description": "\n".join(descricao),
             "extendedProperties": {"private": {"origem": fonte.tipo, "chave": ev.chave}}}
    if ev.local:
        corpo["location"] = ev.local
    ultimo_dia = ev.data_fim or ev.data_inicio
    if ev.hora_inicio:
        ini = datetime.combine(ev.data_inicio, ev.hora_inicio)
        # sem horário de término no PDF: evento de duração zero (não inventamos a duração)
        fim = datetime.combine(ultimo_dia, ev.hora_fim or ev.hora_inicio)
        if fim < ini:
            fim = ini
        corpo["start"] = {"dateTime": ini.isoformat(), "timeZone": FUSO.key}
        corpo["end"] = {"dateTime": fim.isoformat(), "timeZone": FUSO.key}
    else:
        corpo["start"] = {"date": ev.data_inicio.isoformat()}
        corpo["end"] = {"date": (ultimo_dia + timedelta(1)).isoformat()}
    return corpo


def sincronizar(s: Session, api: AgendaAPI, calendario_id: str, eventos: list[EventoAnp]) -> dict[str, int]:
    """Cria os novos, atualiza os alterados (no mesmo evento do Google) e só marca os iguais."""
    cont = {"criados": 0, "atualizados": 0, "sem_mudanca": 0}
    cache_fontes: dict[int, tuple[AgendaFonte, str]] = {}
    for ev in eventos:
        if ev.status != "validado":
            continue
        if ev.fonte_id not in cache_fontes:
            fonte = s.get(AgendaFonte, ev.fonte_id)
            cache_fontes[ev.fonte_id] = (fonte, s.get(Documento, fonte.documento_id).nome)
        fonte, nome = cache_fontes[ev.fonte_id]

        if not ev.google_event_id and ev.anterior_id:
            anterior = s.get(EventoAnp, ev.anterior_id)
            if anterior and anterior.google_event_id:
                ev.google_event_id = anterior.google_event_id

        if ev.google_event_id and ev.mudanca == "igual":
            cont["sem_mudanca"] += 1
        elif ev.google_event_id:
            api.atualizar_evento(calendario_id, ev.google_event_id, corpo_evento(ev, fonte, nome))
            cont["atualizados"] += 1
        else:
            ev.google_event_id = api.criar_evento(calendario_id, corpo_evento(ev, fonte, nome))["id"]
            cont["criados"] += 1
        ev.status = "sincronizado"
        s.commit()  # um a um: se cair no meio, a próxima rodada continua sem duplicar
    return cont


def ultima_fonte(s: Session, exceto_id: int | None = None, tipo: str = "anp") -> AgendaFonte | None:
    q = (select(AgendaFonte).where(AgendaFonte.status == "processada", AgendaFonte.tipo == tipo)
         .order_by(AgendaFonte.versao.desc()))
    if exceto_id is not None:
        q = q.where(AgendaFonte.id != exceto_id)
    return s.scalar(q)
