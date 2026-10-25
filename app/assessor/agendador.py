"""Automações agendadas da manhã:
- AU-001 resumo diário (agenda de hoje + fechamento de ontem);
- aniversariantes do dia, com a felicitação pronta — só PROPOSTA; o envio depende do pastor;
- lembrete mensal dos boletins do Power BI, no dia em que costumam atualizar.

O PC pode estar em suspensão no horário. Por isso, em vez de um disparo único, uma checagem
a cada poucos minutos faz cada tarefa assim que possível — uma única vez por dia e só até
LIMITE_HORA (depois disso já não faz sentido um "bom dia").
"""
import logging
from datetime import datetime, time

from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy import select
from sqlalchemy.orm import Session

from assessor.agentes import resumo
from assessor.agentes.base import FUSO, Contexto
from assessor.config import get_settings
from assessor.models import Preferencia
from assessor.pastoral import aniversarios

log = logging.getLogger("assessor")

CHAVE_ULTIMO = "resumo_diario_enviado_em"
CHAVE_ANIVERSARIOS = "aniversarios_propostos_em"
LIMITE_HORA = time(14, 0)
INTERVALO_MIN = 5


def _horario() -> time:
    hh, mm = get_settings().resumo_diario_hora.split(":")
    return time(int(hh), int(mm))


def _ja_feito_hoje(s: Session, chave: str, agora: datetime) -> bool:
    pref = s.scalar(select(Preferencia).where(Preferencia.chave == chave))
    return pref is not None and pref.valor == agora.date().isoformat()


def _marcar_feito(s: Session, chave: str, agora: datetime) -> None:
    pref = s.scalar(select(Preferencia).where(Preferencia.chave == chave))
    if pref is None:
        pref = Preferencia(chave=chave, valor="", origem="sistema")
        s.add(pref)
    pref.valor = agora.date().isoformat()  # marca mesmo sem conteúdo: não tenta de novo o dia todo
    s.commit()


def enviar_resumo_diario(sessao_factory, canal, agenda_factory, agora: datetime | None = None) -> str:
    from assessor.processamento import enviar  # evita import circular

    cfg = get_settings()
    agora = agora or datetime.now(FUSO)
    if not cfg.grupo_id:
        return "pulado:sem_grupo"
    if not (_horario() <= agora.time() < LIMITE_HORA):
        return "pulado:fora_do_horario"
    with sessao_factory() as s:
        if _ja_feito_hoje(s, CHAVE_ULTIMO, agora):
            return "pulado:ja_enviado"
        texto = resumo.texto_resumo(Contexto(s=s, agenda=agenda_factory(s), agora=agora))
        if texto is not None:
            enviar(s, canal, cfg.grupo_id, texto)
        _marcar_feito(s, CHAVE_ULTIMO, agora)
    return "enviado" if texto is not None else "pulado:nada_a_resumir"


CHAVE_PAUSAS = "pausas_automaticas_em"


def atualizar_pausas(sessao_factory, agenda_factory, agora: datetime | None = None) -> str:
    """Uma vez por dia: a rotina se adapta ao itinerário e aos calendários (pausas automáticas)."""
    from assessor.agenda import pausas  # import tardio: evita ciclo

    agora = agora or datetime.now(FUSO)
    with sessao_factory() as s:
        if _ja_feito_hoje(s, CHAVE_PAUSAS, agora):
            return "pulado:ja_atualizado"
        api = agenda_factory(s)
        if api is None:
            return "pulado:agenda_desconectada"
        novas = pausas.atualizar_automaticas(Contexto(s=s, agenda=api, agora=agora))
        _marcar_feito(s, CHAVE_PAUSAS, agora)
    return f"atualizado:{len(novas)}"


def propor_aniversarios(sessao_factory, canal, agora: datetime | None = None) -> str:
    """Manda ao GRUPO a lista do dia com as felicitações prontas. Não envia nada aos aniversariantes."""
    from assessor.processamento import enviar  # evita import circular

    cfg = get_settings()
    agora = agora or datetime.now(FUSO)
    if not cfg.grupo_id:
        return "pulado:sem_grupo"
    if not (_horario() <= agora.time() < LIMITE_HORA):
        return "pulado:fora_do_horario"
    with sessao_factory() as s:
        if _ja_feito_hoje(s, CHAVE_ANIVERSARIOS, agora):
            return "pulado:ja_proposto"
        texto = aniversarios.propor(s, agora.date(), canal)
        if texto is not None:
            enviar(s, canal, cfg.grupo_id, texto)
        _marcar_feito(s, CHAVE_ANIVERSARIOS, agora)
    return "proposto" if texto is not None else "pulado:ninguem_hoje"


def lembrar_indicadores(sessao_factory, canal, agora: datetime | None = None) -> str:
    """No dia em que cada boletim do Power BI costuma atualizar, avisa no grupo o que é preciso para a leitura."""
    from assessor.indicadores import lembrete
    from assessor.processamento import enviar  # evita import circular

    cfg = get_settings()
    agora = agora or datetime.now(FUSO)
    if not cfg.grupo_id:
        return "pulado:sem_grupo"
    if not (_horario() <= agora.time() < LIMITE_HORA):
        return "pulado:fora_do_horario"
    with sessao_factory() as s:
        boletins = lembrete.pendentes(s, agora.date())
        for b, repeticao in boletins:
            enviar(s, canal, cfg.grupo_id, lembrete.texto(b, agora.date(), repeticao))
            lembrete.marcar(s, b, agora.date())
    return "lembrado:" + ",".join(b.codigo + ("+" if r else "") for b, r in boletins) if boletins \
        else "pulado:ja_lembrado"


def iniciar(sessao_factory, canal_factory, agenda_factory) -> BackgroundScheduler:
    sched = BackgroundScheduler(timezone=FUSO)

    def job():
        # pausas primeiro: o resumo da manhã já sai com a rotina adaptada ao itinerário
        for nome, tarefa in (("pausas da rotina", lambda: atualizar_pausas(sessao_factory, agenda_factory)),
                             ("resumo diário", lambda: enviar_resumo_diario(sessao_factory, canal_factory(),
                                                                            agenda_factory)),
                             ("aniversários", lambda: propor_aniversarios(sessao_factory, canal_factory())),
                             ("indicadores", lambda: lembrar_indicadores(sessao_factory, canal_factory()))):
            try:
                r = tarefa()
                if not r.startswith("pulado:fora") and not r.startswith("pulado:ja"):
                    log.info("%s: %s", nome, r)
            except Exception:  # noqa: BLE001 — uma tarefa com erro não impede a outra
                log.exception("%s falhou", nome)

    sched.add_job(job, "interval", minutes=INTERVALO_MIN, id="manha", coalesce=True, max_instances=1,
                  next_run_time=datetime.now(FUSO))
    sched.start()
    log.info("agendador iniciado: resumo e aniversários a partir das %s (até %s)", get_settings().resumo_diario_hora,
             LIMITE_HORA.strftime("%H:%M"))
    return sched
