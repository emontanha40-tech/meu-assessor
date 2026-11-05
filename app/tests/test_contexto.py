from datetime import datetime

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from assessor.agentes.base import FUSO, Contexto, calendario_referencia, com_historico
from assessor.agentes.coordenador import coordenar
from assessor.db import Base
from assessor.models import Mensagem
from assessor.processamento import historico_recente
from tests.test_agenda import AgendaFake

SABADO = datetime(2026, 10, 24, 0, 39, tzinfo=FUSO)


@pytest.fixture
def s():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine, expire_on_commit=False)() as sessao:
        yield sessao


def test_calendario_de_referencia_tem_dia_da_semana_certo():
    cal = calendario_referencia(SABADO)
    assert "sexta 23/10/2026 = 2026-10-23 (ontem)" in cal
    assert "sábado 24/10/2026 = 2026-10-24 (HOJE)" in cal
    assert "domingo 25/10/2026 = 2026-10-25 (amanhã)" in cal
    assert "quinta 29/10/2026 = 2026-10-29" in cal


def test_historico_recente_em_ordem_sem_prefixo_do_robo(s):
    for i, (d, t) in enumerate([("entrada", "e hoje pela manhã?"), ("saida", "🤖 *Quinta, 22/10*"),
                                ("entrada", "me refiro a hoje")], start=1):
        s.add(Mensagem(wa_id=f"m{i}", direcao=d, texto=t))
    s.commit()
    assert historico_recente(s, antes_de_id=3) == [("Pastor", "e hoje pela manhã?"), ("Assessor", "*Quinta, 22/10*")]


def test_com_historico_monta_contexto():
    ctx = Contexto(historico=[("Pastor", "o que tenho amanhã?"), ("Assessor", "Domingo: culto")])
    texto = com_historico(ctx, "e hoje?")
    assert texto.startswith("Conversa recente") and "Pastor: o que tenho amanhã?" in texto
    assert texto.endswith("Mensagem atual do pastor: e hoje?")
    assert com_historico(Contexto(), "oi") == "oi"


class IAGravadora:
    def __init__(self, *respostas):
        self.respostas = list(respostas)
        self.recebido: list[tuple[str, str]] = []

    def json_chat(self, sistema, usuario):
        self.recebido.append((sistema, usuario))
        return self.respostas.pop(0)


def test_agenda_recebe_calendario_e_conversa(s):
    ia = IAGravadora({"intencao": "agenda"}, {"acao": "consultar", "inicio": "2026-10-24", "fim": "2026-10-24"})
    ctx = Contexto(s=s, agenda=AgendaFake(), agora=SABADO,
                   historico=[("Pastor", "e hoje pela manhã, sábado?"), ("Assessor", "*Quinta, 22/10*")])
    r = coordenar("me refiro a hoje", ia, ctx)
    sistema_coord, usuario_coord = ia.recebido[0]
    assert "Mensagem atual do pastor: me refiro a hoje" in usuario_coord
    assert "continuação da conversa" in sistema_coord
    sistema_agenda, usuario_agenda = ia.recebido[1]
    assert "sábado 24/10/2026 = 2026-10-24 (HOJE)" in sistema_agenda
    assert "Pastor: e hoje pela manhã, sábado?" in usuario_agenda
    assert "*Sábado, 24/10*" in r.resposta


def test_prompt_lista_o_que_nao_faz():
    from assessor.agentes.coordenador import SISTEMA
    assert "AINDA NÃO faz: enviar outras mensagens" in SISTEMA
    assert "SÓ quando o pastor manda" in SISTEMA
    assert "MARCAR/AGENDAR uma visita" in SISTEMA


def test_historico_antigo_composto_nao_expoe_trecho_restrito(s):
    s.add(Mensagem(wa_id="composta", direcao="saida", texto="🤖 Resumo comum\n\n🔒 SEGREDO_FICTICIO"))
    s.commit()
    assert historico_recente(s, 999) == [("Assessor", "[dado restrito]")]
