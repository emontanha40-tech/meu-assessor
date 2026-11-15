"""Automações agendadas da manhã:
- pausas da rotina conforme o itinerário;
- resumo diário (agenda de hoje + fechamento de ontem);
- aniversariantes do dia, com a felicitação pronta — só PROPOSTA; o envio depende do pastor;
- lembrete mensal dos boletins do Power BI, no dia em que costumam atualizar;
- conferência da cópia diária do banco.

Cada uma passa pelo controle operacional (assessor/automacoes.py): registro de cada execução, até 3 tentativas
por dia em caso de falha, pausa e reexecução a pedido do pastor ("forcar" ignora horário e "já feito hoje").

O PC pode estar em suspensão no horário. Por isso, em vez de um disparo único, uma checagem
a cada poucos minutos faz cada tarefa assim que possível — uma única vez por dia e só até
LIMITE_HORA (depois disso já não faz sentido um "bom dia").
"""

from assessor.politica_operacional import Efeito, exigir_efeito
import logging
from collections.abc import Callable
from datetime import datetime, time
from pathlib import Path

from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy import select
from sqlalchemy.orm import Session

from assessor import automacoes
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


def enviar_resumo_diario(sessao_factory, canal, agenda_factory, agora: datetime | None = None,
                         forcar: bool = False) -> str:
    exigir_efeito(Efeito.ROTINA)
    from assessor.processamento import enviar  # evita import circular

    cfg = get_settings()
    agora = agora or datetime.now(FUSO)
    if not cfg.grupo_id:
        return "pulado:sem_grupo"
    if not forcar and not (_horario() <= agora.time() < LIMITE_HORA):
        return "pulado:fora_do_horario"
    with sessao_factory() as s:
        if not forcar and _ja_feito_hoje(s, CHAVE_ULTIMO, agora):
            return "pulado:ja_enviado"
        texto = resumo.texto_resumo(Contexto(s=s, agenda=agenda_factory(s), agora=agora))
        if texto is not None:
            enviar(s, canal, cfg.grupo_id, texto)
        _marcar_feito(s, CHAVE_ULTIMO, agora)
    return "enviado" if texto is not None else "pulado:nada_a_resumir"


CHAVE_PAUSAS = "pausas_automaticas_em"


def atualizar_pausas(sessao_factory, agenda_factory, agora: datetime | None = None, forcar: bool = False) -> str:
    """Uma vez por dia: a rotina se adapta ao itinerário e aos calendários (pausas automáticas)."""
    exigir_efeito(Efeito.ROTINA)
    from assessor.agenda import pausas  # import tardio: evita ciclo

    agora = agora or datetime.now(FUSO)
    with sessao_factory() as s:
        if not forcar and _ja_feito_hoje(s, CHAVE_PAUSAS, agora):
            return "pulado:ja_atualizado"
        api = agenda_factory(s)
        if api is None:
            return "pulado:agenda_desconectada"
        novas = pausas.atualizar_automaticas(Contexto(s=s, agenda=api, agora=agora))
        _marcar_feito(s, CHAVE_PAUSAS, agora)
    return f"atualizado:{len(novas)}"


def propor_aniversarios(sessao_factory, canal, agora: datetime | None = None, forcar: bool = False) -> str:
    """Manda ao GRUPO a lista do dia com as felicitações prontas. Não envia nada aos aniversariantes."""
    exigir_efeito(Efeito.ROTINA)
    from assessor.processamento import enviar  # evita import circular

    cfg = get_settings()
    agora = agora or datetime.now(FUSO)
    if not cfg.grupo_id:
        return "pulado:sem_grupo"
    if not forcar and not (_horario() <= agora.time() < LIMITE_HORA):
        return "pulado:fora_do_horario"
    with sessao_factory() as s:
        if not forcar and _ja_feito_hoje(s, CHAVE_ANIVERSARIOS, agora):
            return "pulado:ja_proposto"
        texto = aniversarios.propor(s, agora.date(), canal)
        if texto is not None:
            enviar(s, canal, cfg.grupo_id, texto)
        _marcar_feito(s, CHAVE_ANIVERSARIOS, agora)
    return "proposto" if texto is not None else "pulado:ninguem_hoje"


def lembrar_indicadores(sessao_factory, canal, agora: datetime | None = None, forcar: bool = False) -> str:
    """No dia em que cada boletim do Power BI costuma atualizar, avisa no grupo o que é preciso para a leitura."""
    exigir_efeito(Efeito.ROTINA)
    from assessor.indicadores import lembrete
    from assessor.processamento import enviar  # evita import circular

    cfg = get_settings()
    agora = agora or datetime.now(FUSO)
    if not cfg.grupo_id:
        return "pulado:sem_grupo"
    if not forcar and not (_horario() <= agora.time() < LIMITE_HORA):
        return "pulado:fora_do_horario"
    with sessao_factory() as s:
        boletins = lembrete.pendentes(s, agora.date())
        for b, repeticao in boletins:
            enviar(s, canal, cfg.grupo_id, lembrete.texto(b, agora.date(), repeticao))
            lembrete.marcar(s, b, agora.date())
    return "lembrado:" + ",".join(b.codigo + ("+" if r else "") for b, r in boletins) if boletins \
        else "pulado:ja_lembrado"


CHAVE_COPIA = "copia_banco_conferida_em"


def conferir_copia_banco(sessao_factory, agora: datetime | None = None, forcar: bool = False,
                         pasta: str | None = None) -> str:
    """Confere presença de cópia local; NÃO comprova restauração ou backup externo."""
    exigir_efeito(Efeito.ROTINA)
    agora = agora or datetime.now(FUSO)
    if not forcar and not (_horario() <= agora.time() < LIMITE_HORA):
        return "pulado:fora_do_horario"
    with sessao_factory() as s:
        if not forcar and _ja_feito_hoje(s, CHAVE_COPIA, agora):
            return "pulado:ja_conferida"
        pasta_copias = Path(pasta or Path(get_settings().dados_dir) / "backups")
        for conjunto in pasta_copias.glob("conjunto.*"):
            if conjunto.is_symlink() or not conjunto.is_dir():
                continue
            marcador = conjunto / "CONCLUIDO"
            if marcador.is_symlink() or not marcador.is_file():
                continue
            if datetime.fromtimestamp(marcador.stat().st_mtime, FUSO).date() != agora.date():
                continue
            if marcador.read_text() != "assessor evolution n8n\n":
                continue
            dumps = [conjunto / f"{nome}.dump" for nome in ("assessor", "evolution", "n8n")]
            if not all(not f.is_symlink() and f.is_file() and f.stat().st_size > 0 for f in dumps):
                continue
            _marcar_feito(s, CHAVE_COPIA, agora)
            return "conferida:cópia local presente; restauração não verificada"
        # Compatibilidade de leitura: não excluir nem converter cópias antigas.
        arquivo = pasta_copias / f"assessor-{agora.date().isoformat()}.sql.gz"
        if not arquivo.is_file() or arquivo.stat().st_size < 1000:
            raise RuntimeError(f"cópia de hoje não encontrada ({arquivo.name}); confira: docker compose logs backup")
        _marcar_feito(s, CHAVE_COPIA, agora)
    return f"conferida:{arquivo.stat().st_size // 1024} KB"


def tarefas(sessao_factory, canal_factory, agenda_factory) -> dict[str, Callable[[bool], str]]:
    """O que cada automação executa. A ordem conta: as pausas vêm antes do resumo (que sai com a rotina adaptada)."""
    return {
        "pausas_rotina": lambda forcar=False: atualizar_pausas(sessao_factory, agenda_factory, forcar=forcar),
        "resumo_diario": lambda forcar=False: enviar_resumo_diario(sessao_factory, canal_factory(), agenda_factory,
                                                                   forcar=forcar),
        "aniversarios": lambda forcar=False: propor_aniversarios(sessao_factory, canal_factory(), forcar=forcar),
        "lembrete_indicadores": lambda forcar=False: lembrar_indicadores(sessao_factory, canal_factory(),
                                                                         forcar=forcar),
        "copia_banco": lambda forcar=False: conferir_copia_banco(sessao_factory, forcar=forcar),
    }


def rodar_manha(sessao_factory, lista: dict[str, Callable[[bool], str]], avisar=None) -> dict[str, str]:
    """Uma checagem do agendador: cada automação pelo controle operacional; uma com erro não impede as outras."""
    exigir_efeito(Efeito.ROTINA)
    resultados = {}
    for codigo, tarefa in lista.items():
        r = automacoes.executar(sessao_factory, codigo, tarefa, avisar=avisar)
        resultados[codigo] = r
        if r.startswith("falha:"):
            log.error("%s falhou: %s", codigo, r)
        elif not r.startswith("pulado:"):
            log.info("%s: %s", codigo, r)
    return resultados


def iniciar(sessao_factory, canal_factory, agenda_factory) -> BackgroundScheduler:
    exigir_efeito(Efeito.AGENDADOR)
    from assessor.processamento import enviar  # evita import circular

    sched = BackgroundScheduler(timezone=FUSO)
    lista = tarefas(sessao_factory, canal_factory, agenda_factory)

    def avisar(texto: str) -> None:
        if get_settings().grupo_id:
            with sessao_factory() as s:
                enviar(s, canal_factory(), get_settings().grupo_id, texto)

    automacoes.registrar(sessao_factory, lista, avisar)

    def job():
        rodar_manha(sessao_factory, lista, avisar)

    sched.add_job(job, "interval", minutes=INTERVALO_MIN, id="manha", coalesce=True, max_instances=1,
                  next_run_time=datetime.now(FUSO))
    sched.start()
    log.info("agendador iniciado: resumo e aniversários a partir das %s (até %s)", get_settings().resumo_diario_hora,
             LIMITE_HORA.strftime("%H:%M"))
    return sched
