from datetime import date, datetime

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from assessor.agenda import pausas
from assessor.agentes.base import FUSO, Contexto
from assessor.agentes.coordenador import coordenar
from assessor.db import Base
from assessor.models import PausaRotina
from tests.test_agenda import AgendaFake

SABADO = datetime(2026, 10, 24, 9, 0, tzinfo=FUSO)


@pytest.fixture
def s():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine, expire_on_commit=False)() as sessao:
        yield sessao


@pytest.fixture
def api():
    a = AgendaFake()
    a.calendarios += [{"id": "rotina", "summary": "Rotina Pastoral Semanal", "accessRole": "owner"},
                      {"id": "anp-digital", "summary": "Calendário ANP - Secretaria", "accessRole": "reader",
                       "selected": True}]
    a.eventos["rotina"] = [
        {"summary": "Desbravadores", "start": {"dateTime": "2026-10-25T09:00:00-03:00"},
         "end": {"dateTime": "2026-10-25T11:00:00-03:00"}},
        {"summary": "Culto", "start": {"dateTime": "2026-11-04T19:00:00-03:00"},
         "end": {"dateTime": "2026-11-04T21:00:00-03:00"}},
    ]
    a.eventos["primary"] = [
        {"summary": "Escola de Evangelismo - Curitiba", "start": {"date": "2026-10-25"}, "end": {"date": "2026-11-01"}},
        {"summary": "Férias Pastorais", "start": {"date": "2026-12-15"}, "end": {"date": "2027-01-04"}},
        {"summary": "Reunião com tesoureiro", "start": {"dateTime": "2026-10-25T14:00:00-03:00"},
         "end": {"dateTime": "2026-10-25T15:00:00-03:00"}},
    ]
    # evento da Associação com "viagem": não é necessariamente do pastor
    a.eventos["anp-digital"] = [{"summary": "Viagem - Escola de Missão", "start": {"date": "2026-10-30"},
                                 "end": {"date": "2026-10-31"}}]
    return a


def ctx(s, api, agora=SABADO):
    return Contexto(s=s, agenda=api, agora=agora)


def test_acha_periodos_fora_so_nos_calendarios_do_pastor(s, api):
    periodos = pausas.periodos_fora(ctx(s, api))
    assert periodos == [(date(2026, 10, 25), date(2026, 10, 31), "Escola de Evangelismo - Curitiba"),
                        (date(2026, 12, 15), date(2027, 1, 3), "Férias Pastorais")]


def test_pausas_automaticas_sem_perguntar_e_refeitas_sem_duplicar(s, api):
    r = coordenar("pausar rotina", None, ctx(s, api)).resposta
    assert "A rotina segue o seu itinerário" in r and "Responde" not in r
    assert "1. 25/10 a 31/10/2026 — Escola de Evangelismo - Curitiba _(do itinerário)_" in r
    coordenar("pausar rotina", None, ctx(s, api))  # refazer não duplica
    assert len(s.scalars(select(PausaRotina)).all()) == 2


def test_pausa_manual_e_preservada_ao_refazer(s, api):
    s.add(PausaRotina(inicio=date(2026, 11, 10), fim=date(2026, 11, 12), motivo="viagem", origem="pastor"))
    s.commit()
    pausas.atualizar_automaticas(ctx(s, api))
    pausas.atualizar_automaticas(ctx(s, api))
    origens = sorted(p.origem for p in s.scalars(select(PausaRotina)))
    assert origens == ["automatica", "automatica", "pastor"]


def test_mesmo_periodo_de_duas_fontes_vira_um_com_o_maior_fim(s, api):
    api.eventos["primary"].append({"summary": "Escola de Evangelismo", "start": {"date": "2026-10-25"},
                                   "end": {"date": "2026-10-31"}})  # outra fonte, terminando um dia antes
    api.eventos["primary"].append({"summary": "Reunião de Pastores - Maringá", "start": {"date": "2026-11-29"},
                                   "end": {"date": "2026-11-29"}})  # fim igual ao início no Google
    periodos = pausas.periodos_fora(ctx(s, api))
    assert (date(2026, 10, 25), date(2026, 10, 31), "Escola de Evangelismo") in periodos \
        or (date(2026, 10, 25), date(2026, 10, 31), "Escola de Evangelismo - Curitiba") in periodos
    assert len([p for p in periodos if p[0] == date(2026, 10, 25)]) == 1
    assert (date(2026, 11, 29), date(2026, 11, 29), "Reunião de Pastores - Maringá") in periodos


def test_culto_da_rotina_ganha_a_igreja_do_itinerario(s, api):
    from assessor.models import AgendaFonte, Documento, EventoAnp
    doc = Documento(nome="itin.pdf", sha256="x", caminho="/tmp/x")
    s.add(doc)
    s.flush()
    fonte = AgendaFonte(documento_id=doc.id, versao=1, tipo="itinerario", status="processada")
    s.add(fonte)
    s.flush()
    s.add(EventoAnp(fonte_id=fonte.id, chave="culto em sertaneja", titulo="Culto em Sertaneja",
                    data_inicio=date(2026, 11, 4), local="Sertaneja", pagina=3, status="ja_no_google"))
    s.commit()
    api.eventos["primary"].append({"summary": "Sertaneja", "start": {"date": "2026-11-04"},
                                   "end": {"date": "2026-11-05"}})
    ia = type("IA", (), {"json_chat": lambda self, sist, u: (
        {"intencao": "agenda"} if "Coordenador" in sist else
        {"acao": "consultar", "inicio": "2026-11-04", "fim": "2026-11-04"})})()
    r = coordenar("o que tenho dia 4?", ia, ctx(s, api)).resposta
    assert "19:00–21:00 Culto em Sertaneja" in r
    assert "Dia todo Sertaneja" not in r  # a linha repetida do dia some


def test_rotina_some_nos_dias_pausados_e_o_resto_fica(s, api):
    s.add(PausaRotina(inicio=date(2026, 10, 25), fim=date(2026, 10, 31), motivo="Escola de Evangelismo - Curitiba"))
    s.commit()
    ia_agenda = type("IA", (), {"json_chat": lambda self, sist, u: (
        {"intencao": "agenda"} if "Coordenador" in sist else
        {"acao": "consultar", "inicio": "2026-10-25", "fim": "2026-10-25"})})()
    r = coordenar("o que tenho amanhã?", ia_agenda, ctx(s, api)).resposta
    assert "🏖️ Rotina pausada: Escola de Evangelismo - Curitiba" in r
    assert "Desbravadores" not in r
    assert "Reunião com tesoureiro" in r  # o que não é rotina continua


def test_resumo_do_dia_pausado(s, api):
    s.add(PausaRotina(inicio=date(2026, 10, 25), fim=date(2026, 10, 31), motivo="Escola de Evangelismo"))
    s.commit()
    r = coordenar("resumo", None, ctx(s, api, datetime(2026, 10, 25, 7, tzinfo=FUSO))).resposta
    assert "🏖️ Rotina pausada: Escola de Evangelismo" in r and "Desbravadores" not in r


def test_pausar_por_frase_listar_e_tirar(s, api):
    ia = type("IA", (), {"json_chat": lambda self, sist, u: {
        "intencao": "comando", "comando": "pausar_rotina", "inicio": "2026-11-10", "fim": "2026-11-12",
        "motivo": "viagem a Maringá"}})()
    r = coordenar("pausa a rotina de 10 a 12/11, viagem a Maringá", ia, ctx(s, api)).resposta
    assert r == "Pronto! Rotina pausada 10/11 a 12/11/2026 (viagem a Maringá). 🏖️"
    lista = coordenar("pausas da rotina", None, ctx(s, api)).resposta
    assert "1. 10/11 a 12/11/2026 — viagem a Maringá" in lista
    ia2 = type("IA", (), {"json_chat": lambda self, sist, u: {"intencao": "comando", "comando": "retomar_rotina",
                                                              "numeros": [1]}})()
    assert "Tirei 1 pausa" in coordenar("tira a pausa 1", ia2, ctx(s, api)).resposta
    assert s.scalars(select(PausaRotina)).all() == []


def test_estado_atual_leva_pausas_e_calendario(s, api):
    from assessor.agentes import comandos
    s.add(PausaRotina(inicio=date(2026, 12, 15), fim=date(2027, 1, 3), motivo="Férias"))
    s.commit()
    estado = comandos.estado_atual(ctx(s, api))
    assert "Pausas da rotina: 1=15/12–03/01 Férias" in estado
    assert "sábado 24/10/2026 = 2026-10-24 (HOJE)" in estado
