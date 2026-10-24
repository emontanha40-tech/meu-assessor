"""Automações agendadas (AU-001: resumo diário)."""
import logging

from apscheduler.schedulers.background import BackgroundScheduler

from assessor.agentes import agenda
from assessor.agentes.base import FUSO, Contexto
from assessor.config import get_settings

log = logging.getLogger("assessor")


def enviar_resumo_diario(sessao_factory, canal, agenda_factory) -> str:
    from assessor.processamento import enviar  # evita import circular

    cfg = get_settings()
    with sessao_factory() as s:
        api = agenda_factory(s)
        if api is None or not cfg.grupo_id:
            return "pulado:agenda_desconectada"
        texto = agenda.texto_resumo_dia(Contexto(s=s, agenda=api))
        enviar(s, canal, cfg.grupo_id, texto)
    return "enviado"


def iniciar(sessao_factory, canal_factory, agenda_factory) -> BackgroundScheduler:
    hh, mm = get_settings().resumo_diario_hora.split(":")
    sched = BackgroundScheduler(timezone=FUSO)

    def job():
        try:
            log.info("resumo diário: %s", enviar_resumo_diario(sessao_factory, canal_factory(), agenda_factory))
        except Exception:  # noqa: BLE001
            log.exception("resumo diário falhou")

    # misfire_grace_time: se o PC estava dormindo no horário, ainda envia até 2h depois
    sched.add_job(job, "cron", hour=int(hh), minute=int(mm), id="resumo_diario", misfire_grace_time=7200,
                  coalesce=True)
    sched.start()
    log.info("agendador iniciado: resumo diário às %s:%s", hh, mm)
    return sched
