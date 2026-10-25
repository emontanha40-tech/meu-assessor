from datetime import date, datetime

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from assessor import agendador
from assessor.agentes.base import FUSO
from assessor.config import get_settings
from assessor.db import Base
from assessor.indicadores import leituras, lembrete
from assessor.models import Preferencia


class Canal:
    def __init__(self):
        self.enviadas = []

    def enviar_texto(self, destino, texto):
        self.enviadas.append(texto)
        return f"m{len(self.enviadas)}"


@pytest.fixture(autouse=True)
def grupo(monkeypatch):
    get_settings.cache_clear()
    monkeypatch.setenv("GRUPO_ID", "grupo@g.us")
    yield
    get_settings.cache_clear()


@pytest.fixture
def fabrica():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, expire_on_commit=False)


def quando(d, h=8):
    return datetime(d.year, d.month, d.day, h, 0, tzinfo=FUSO)


def lembrar(fabrica, canal, d, h=8):
    return agendador.lembrar_indicadores(fabrica, canal, quando(d, h))


def test_mes_fechado_vira_o_ano():
    assert lembrete.mes_fechado(date(2026, 11, 9)) == "outubro/2026"
    assert lembrete.mes_fechado(date(2027, 1, 9)) == "dezembro/2026"


def test_avisa_no_dia_e_repete_a_cada_2_dias_ate_ler(fabrica):
    canal = Canal()
    assert lembrar(fabrica, canal, date(2026, 11, 8)) == "pulado:ja_lembrado"
    assert lembrar(fabrica, canal, date(2026, 11, 9)) == "lembrado:c1s1"
    assert "*outubro/2026*" in canal.enviadas[0] and "vamos ler os indicadores" in canal.enviadas[0]
    assert lembrar(fabrica, canal, date(2026, 11, 10)) == "pulado:ja_lembrado"
    assert lembrar(fabrica, canal, date(2026, 11, 11)) == "lembrado:c1s1+"  # não leu: repete
    assert "🔁 *Lembrete: Boletim Estratégico (C1S1)*" in canal.enviadas[1]
    with fabrica() as s:  # a leitura de outubro foi gravada: para de lembrar o C1S1
        leituras.gravar(s, {"periodo": "2026-10", "boletim": "c1s1", "distrito": {"geral": {"pontos": 500}}})
    assert lembrar(fabrica, canal, date(2026, 11, 13)) == "pulado:ja_lembrado"
    assert lembrar(fabrica, canal, date(2026, 11, 16)) == "lembrado:bim"


def test_para_de_insistir_depois_de_12_dias(fabrica):
    canal = Canal()
    lembrar(fabrica, canal, date(2026, 11, 9))
    assert lembrar(fabrica, canal, date(2026, 11, 21)).startswith("lembrado:c1s1+")  # dia 9 + 12
    assert "c1s1" not in lembrar(fabrica, canal, date(2026, 11, 23))  # passou do limite: não insiste mais


def test_pc_desligado_no_dia_avisa_depois_e_fora_do_horario_espera(fabrica):
    canal = Canal()
    assert lembrar(fabrica, canal, date(2026, 11, 20), h=22) == "pulado:fora_do_horario"
    assert lembrar(fabrica, canal, date(2026, 11, 21)) == "lembrado:c1s1,bim"


def test_marca_antiga_so_com_o_mes_nao_repete(fabrica):
    with fabrica() as s:
        s.add(Preferencia(chave="lembrete_indicadores:c1s1", valor="2026-11", origem="sistema"))
        s.commit()
    assert lembrar(fabrica, Canal(), date(2026, 11, 15)) == "pulado:ja_lembrado"
