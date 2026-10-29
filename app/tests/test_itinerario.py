from datetime import datetime

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from assessor.agenda import servico
from assessor.agentes import institucional
from assessor.agentes.base import FUSO, Contexto
from assessor.agentes.coordenador import coordenar
from assessor.anp import extracao
from assessor.config import Settings
from assessor.db import Base
from assessor.models import AgendaFonte, Calendario, EventoAnp
from tests.test_anp import AgendaFakeComUpdate, IAExtracao, enviar_pdf, pdf_simples

AGORA = datetime(2026, 10, 27, 10, 0, tzinfo=FUSO)

ITINERARIO = [
    {"titulo": "Semana de Oração em Uraí", "data_inicio": "2026-11-02", "data_fim": "2026-11-07",
     "local": "IASD Uraí", "departamento": "Semana de Oração", "confianca": "alta"},
    {"titulo": "Pregação Culto Jovem", "data_inicio": "2026-11-14", "hora_inicio": "19:30", "hora_fim": "21:00",
     "local": "IASD Central", "confianca": "alta"},
    {"titulo": "Batismo Sertaneja", "data_inicio": "2026-11-21", "hora_inicio": "10:00", "hora_fim": "11:00",
     "confianca": "alta"},
]


@pytest.fixture
def s():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine, expire_on_commit=False)() as sessao:
        yield sessao


@pytest.fixture(autouse=True)
def dados(tmp_path, monkeypatch):
    monkeypatch.setattr(institucional, "get_settings", lambda: Settings(dados_dir=str(tmp_path)))


@pytest.fixture
def api():
    a = AgendaFakeComUpdate()
    # o pastor já tinha a pregação na agenda dele e uma reunião que bate com o batismo
    a.calendarios.append({"id": "rotina-antiga", "summary": "Rotina de Trabalho Pastoral", "accessRole": "owner"})
    a.eventos["primary"] = [
        {"summary": "Pregação - Culto Jovem Central", "start": {"dateTime": "2026-11-14T19:30:00-03:00"},
         "end": {"dateTime": "2026-11-14T21:00:00-03:00"}},
        {"summary": "Reunião de anciãos", "start": {"dateTime": "2026-11-21T10:30:00-03:00"},
         "end": {"dateTime": "2026-11-21T12:00:00-03:00"}},
    ]
    a.eventos["rotina-antiga"] = []
    return a


def ctx(s, api, ia=None):
    return Contexto(s=s, agenda=api, agora=AGORA, ia=ia)


def test_tipo_da_resposta():
    assert institucional.tipo_da_resposta("Itinerário") == "itinerario"
    assert institucional.tipo_da_resposta("é o meu roteiro de viagens") == "itinerario"
    assert institucional.tipo_da_resposta("ANP") == "anp"
    assert institucional.tipo_da_resposta("é da associação") == "anp"
    assert institucional.tipo_da_resposta("sim") is None


def test_prompt_proprio_para_itinerario():
    assert "ITINERÁRIO pessoal" in extracao.PROMPTS["itinerario"]
    assert "Associação Norte Paranaense" not in extracao.PROMPTS["itinerario"]


def test_sim_sozinho_pergunta_o_tipo_sem_gastar_a_confirmacao(s, api):
    enviar_pdf(s, pdf_simples(["ITINERARIO NOV"]), "itinerario.pdf")
    r = coordenar("sim", None, ctx(s, api))
    assert "é o *calendário de eventos*, o *itinerário pastoral* ou um *comprovante*?" in r.resposta
    assert s.scalar(select(AgendaFonte)) is None  # ainda não leu


def test_itinerario_cruza_com_google_nao_duplica_e_avisa_choque(s, api):
    enviar_pdf(s, pdf_simples(["ITINERARIO NOV 2026"]), "itinerario.pdf")
    r = coordenar("itinerário", None, ctx(s, api, IAExtracao(ITINERARIO))).resposta  # resposta, não atalho
    assert "páginas* do seu itinerário pastoral e encontrei *3 eventos*" in r
    assert "✅ 2 novos com leitura confiável" in r and "📅 1 já estão no seu Google" in r
    assert "1 em eu@gmail.com" in r
    assert "⚠️ *Choques de horário" in r and "Batismo Sertaneja × Reunião de anciãos (10:30–12:00)" in r
    assert "calendário *Itinerário Pastoral*" in r
    fonte = s.scalar(select(AgendaFonte))
    assert fonte.tipo == "itinerario"

    r2 = coordenar("sim", None, ctx(s, api)).resposta
    assert "No calendário *Itinerário Pastoral*: 2 criados" in r2
    meu = s.scalar(select(Calendario).where(Calendario.chave == "itinerario")).google_id
    titulos = [c["summary"] for cid, c in api.criados if cid == meu]
    assert sorted(titulos) == ["Batismo Sertaneja", "Semana de Oração em Uraí"]  # pregação não duplicou
    pregacao = s.scalar(select(EventoAnp).where(EventoAnp.titulo == "Pregação Culto Jovem"))
    assert pregacao.status == "ja_no_google"


def test_meu_itinerario_junta_google_e_pdf(s, api):
    enviar_pdf(s, pdf_simples(["ITINERARIO"]), "itinerario.pdf")
    coordenar("itinerário", None, ctx(s, api, IAExtracao(ITINERARIO)))
    coordenar("sim", None, ctx(s, api))
    r = coordenar("meu itinerário", None, ctx(s, api)).resposta
    assert r.startswith("🗓️ *Itinerário — próximos 30 dias*")  # por semana e dia (pedido do pastor, 27/10/2026)
    assert "• 02/11 a 07/11 · *IASD Uraí*: Semana de Oração" in r and "• sáb 21 · 10:00 Batismo Sertaneja" in r
    assert "• sáb 14 · *IASD Central*: 19:30 Pregação Culto Jovem" in r  # já estava no Google, mas é do itinerário
    assert r.count("Pregação") == 1  # e não repete com o evento do Google


def test_repetido_no_proprio_pdf_fica_uma_vez(s, api):
    repetido = ITINERARIO + [dict(ITINERARIO[0], data_inicio="2026-11-03", data_fim="2026-11-07")]
    enviar_pdf(s, pdf_simples(["ITINERARIO"]), "itinerario.pdf")
    r = coordenar("itinerário", None, ctx(s, api, IAExtracao(repetido))).resposta
    assert "encontrei *3 eventos*" in r
    assert s.scalar(select(EventoAnp).where(EventoAnp.status == "ignorado")).duvida.startswith("repetido no PDF")


def test_renomeia_calendario_antigo_sem_criar_outro(s, api):
    from assessor.agenda.servico import garantir_calendarios
    api.calendarios.append({"id": "antigo", "summary": "Meu Itinerário", "accessRole": "owner"})
    renomeados = []
    api.renomear_calendario = lambda cid, nome: renomeados.append((cid, nome))
    ids = garantir_calendarios(s, api)
    assert ids["itinerario"] == "antigo" and ("antigo", "Itinerário Pastoral") in renomeados


def test_mesmo_compromisso_nao_confunde_culto_generico():
    assert not servico.mesmo_compromisso("Culto em Sertaneja", "Sertaneja", "Culto")  # rotina não diz a igreja
    assert servico.mesmo_compromisso("Culto em Sertaneja", "Sertaneja", "Sertaneja")
    assert servico.mesmo_compromisso("Comissão de Nomeações", "Santa Mariana", "Comissão de Nomeações")
    assert not servico.mesmo_compromisso("Comissão após o culto", "Sertaneja", "Culto")
    assert servico.mesmo_compromisso("Comissão", "", "Comissão")  # sem palavra própria: compara o título


def test_mesmo_evento_noutra_data_mantem_as_duas_e_avisa(s, api):
    api.calendarios.append({"id": "anp-digital", "summary": "Calendário ANP - Secretaria", "accessRole": "reader",
                            "selected": True})
    api.eventos["anp-digital"] = [{"summary": "Celebrateen", "start": {"date": "2026-11-22"},
                                   "end": {"date": "2026-11-23"}}]
    pdf = [{"titulo": "Celebra Teen", "data_inicio": "2026-11-15", "confianca": "alta"}]
    enviar_pdf(s, pdf_simples(["EVENTOS 2026"]), "eventos.pdf")
    r = coordenar("calendário de eventos", None, ctx(s, api, IAExtracao(pdf))).resposta
    assert "📌 *Datas diferentes de outro calendário* (mantive as duas" in r
    assert "Celebra Teen: 15/11 no PDF × 22/11 em Calendário ANP - Secretaria" in r
    assert "✅ 1 novos" in r  # a data do PDF entra também; a da secretaria continua lá


def test_titulos_parecidos():
    assert servico.titulos_parecidos("Celebra Teen", "Celebrateen")
    assert servico.titulos_parecidos("Culto", "Culto de quarta")
    assert servico.titulos_parecidos("ESCOLA SABATINA - 9h", "Escola Sabatina")
    assert servico.titulos_parecidos("Pregação Culto Jovem", "Pregação - Culto Jovem Central")
    assert not servico.titulos_parecidos("Culto", "Reunião de anciãos")


def test_mesmo_compromisso_em_duas_rotinas_aparece_uma_vez(api):
    api.calendarios.append({"id": "rotina-nova", "summary": "Rotina Pastoral Semanal", "accessRole": "owner"})
    api.eventos["rotina-antiga"] = [{"summary": "Culto de quarta", "start": {"dateTime": "2026-10-28T19:00:00-03:00"},
                                     "end": {"dateTime": "2026-10-28T21:00:00-03:00"}}]
    api.eventos["rotina-nova"] = [{"summary": "Culto", "start": {"dateTime": "2026-10-28T19:00:00-03:00"},
                                   "end": {"dateTime": "2026-10-28T21:00:00-03:00"}}]
    ini = datetime(2026, 10, 28, tzinfo=FUSO)
    eventos = servico.eventos_periodo(api, ini, ini.replace(day=29))
    assert len([e for e in eventos if "Culto" in e.titulo]) == 1
    assert servico.conflitos(eventos) == []  # não é conflito consigo mesmo


def test_categoria_pela_palavra_da_pergunta():
    from assessor.agentes.agenda import categoria_por_palavra
    assert categoria_por_palavra("Minha rotina de amanhã") == "rotina"
    assert categoria_por_palavra("o que tem da ANP em novembro") == "anp"
    assert categoria_por_palavra("e as visitas da semana?") == "visitas"
    assert categoria_por_palavra("o que tenho amanhã?") is None


def test_categoria_filtra_calendarios(api):
    api.calendarios.append({"id": "anp-digital", "summary": "Calendário ANP - Secretaria", "accessRole": "reader",
                            "selected": True})
    api.eventos["anp-digital"] = [{"summary": "Concílio", "start": {"dateTime": "2026-11-20T08:00:00-03:00"},
                                   "end": {"dateTime": "2026-11-20T12:00:00-03:00"}}]
    ini = datetime(2026, 11, 1, tzinfo=FUSO)
    anp = servico.eventos_periodo(api, ini, ini.replace(day=30), "anp")
    assert [e.titulo for e in anp] == ["Concílio"]
    assert servico.da_categoria("Rotina de Trabalho Pastoral", "rotina")
    assert servico.da_categoria("Meu Itinerário", "itinerario")
    assert not servico.da_categoria("Visitas Pastorais", "rotina")
