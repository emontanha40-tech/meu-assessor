"""Itinerário: só o período pedido, por semana e por dia, o lugar uma vez só (pedido do pastor, 27/10/2026)."""
from datetime import date, datetime, time

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from assessor.agentes import itinerario
from assessor.agentes.base import FUSO, Contexto
from assessor.agentes.coordenador import coordenar
from assessor.db import Base
from assessor.models import AgendaFonte, Documento, EventoAnp

AGORA = datetime(2026, 10, 27, 9, 0, tzinfo=FUSO)  # terça-feira
HOJE = AGORA.date()


@pytest.mark.parametrize("frase,esperado", [
    ("itinerário de novembro", (date(2026, 11, 1), date(2026, 11, 30), "novembro/2026")),
    ("roteiro de janeiro", (date(2027, 1, 1), date(2027, 1, 31), "janeiro/2027")),  # mês que já passou: ano que vem
    ("itinerário de dezembro de 2026", (date(2026, 12, 1), date(2026, 12, 31), "dezembro/2026")),
    ("itinerário deste mês", (date(2026, 10, 1), date(2026, 10, 31), "outubro/2026")),
    ("itinerário do mês que vem", (date(2026, 11, 1), date(2026, 11, 30), "novembro/2026")),
    ("itinerário da semana que vem", (date(2026, 11, 1), date(2026, 11, 7), "semana que vem")),
    ("itinerário desta semana", (HOJE, date(2026, 10, 31), "esta semana")),
])
def test_entende_o_periodo(frase, esperado):
    assert itinerario.periodo_do_texto(frase, HOJE) == esperado


def test_sem_periodo_nao_inventa():
    assert itinerario.periodo_do_texto("meu itinerário", HOJE) is None


@pytest.fixture
def s():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine, expire_on_commit=False)() as sessao:
        doc = Documento(nome="itinerario.pdf", mimetype="application/pdf", sha256="x" * 64, caminho="x", origem="teste")
        sessao.add(doc)
        sessao.flush()
        fonte = AgendaFonte(tipo="itinerario", documento_id=doc.id, versao=1, paginas=1, status="processada")
        sessao.add(fonte)
        sessao.flush()
        ev = [("Escola de Evangelismo", date(2026, 10, 25), date(2026, 10, 31), None, "Curitiba"),
              ("Culto em Santa Mariana", date(2026, 11, 1), None, None, "Santa Mariana"),
              ("Culto em Central", date(2026, 11, 7), None, None, "Central"),
              ("Comissão", date(2026, 11, 7), None, time(16), "Central"),
              ("Culto em Sertaneja", date(2026, 11, 14), None, None, "Sertaneja"),
              ("Reunião de Pastores", date(2026, 11, 29), None, None, "Maringá"),
              ("Culto em Uraí", date(2026, 12, 5), None, None, "Uraí")]
        for n, (tit, ini, fim, hora, local) in enumerate(ev):
            sessao.add(EventoAnp(fonte_id=fonte.id, chave=f"k{n}", titulo=tit, data_inicio=ini, data_fim=fim,
                                 hora_inicio=hora, local=local, pagina=1, confianca="alta", status="sincronizado"))
        sessao.commit()
        yield sessao


class SemIA:
    def json_chat(self, *a):
        raise AssertionError("o itinerário é respondido sem a IA")


def test_novembro_por_semana_e_dia_sem_repetir_o_lugar(s):
    r = coordenar("Meu itinerário de novembro", SemIA(), Contexto(s=s, agora=AGORA)).resposta
    assert r.startswith("🗓️ *Itinerário — novembro/2026*")
    assert "*1ª semana · 01/11 a 07/11*\n• dom 01 · *Santa Mariana*: Culto\n• sáb 07 · *Central*: Culto, 16:00 Comissão" in r
    assert "*5ª semana · 29/11 a 30/11*\n• dom 29 · *Maringá*: Reunião de Pastores" in r
    assert "@" not in r and "Culto em" not in r
    assert "Uraí" not in r and "Curitiba" not in r  # dezembro e outubro ficam de fora


def test_sem_periodo_mostra_30_dias_e_evento_longo_numa_linha(s):
    r = coordenar("meu itinerário", SemIA(), Contexto(s=s, agora=AGORA)).resposta
    assert r.startswith("🗓️ *Itinerário — próximos 30 dias*")
    assert "• 25/10 a 31/10 · *Curitiba*: Escola de Evangelismo" in r


def test_audio_com_meu_assessor_e_semana_que_vem(s):
    r = coordenar("Meu assessor, me mostra o roteiro da semana que vem", SemIA(), Contexto(s=s, agora=AGORA)).resposta
    assert r.startswith("🗓️ *Itinerário — semana que vem*") and "Sertaneja" not in r


@pytest.mark.parametrize("frase", ["marca culto no itinerário dia 3", "o itinerário em pdf chegou?"])
def test_nao_pega_pedidos_de_mudanca(s, frase):
    assert itinerario.responder(frase, Contexto(s=s, agora=AGORA)) is None
