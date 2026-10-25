import json
from datetime import datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import create_engine, inspect, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from assessor.agentes.base import FUSO, Contexto
from assessor.agentes.coordenador import coordenar
from assessor.db import Base
from assessor.ia import custos, custos_whatsapp
from assessor.ia.provedor import OpenAIProvedor
from assessor.models import UsoIA

AGORA = datetime(2026, 10, 25, 15, 0, tzinfo=FUSO)


@pytest.fixture
def fabrica():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, expire_on_commit=False)


def test_calculo_pela_tabela_de_precos():
    assert custos.calcular("gpt-4o-mini", 1_000_000, 1_000_000) == Decimal("0.75")
    assert custos.calcular("gpt-4o-mini-2024-07-18", 2000, 500) == Decimal("0.0006")  # versão datada
    assert custos.calcular("gpt-4o", 1000, 1000) == Decimal("0.0125")
    assert custos.calcular("whisper-1", segundos_audio=90) == Decimal("0.009")
    assert custos.calcular("modelo-novo", 1000, 1000) is None


def test_registro_so_numeros_e_nunca_derruba_a_resposta(fabrica):
    custos.registrar(fabrica, "gpt-4o-mini", "texto", 2000, 500, quando=AGORA)
    with fabrica() as s:
        u = s.scalar(select(UsoIA))
    assert (u.modelo, u.operacao, u.tokens_entrada, u.tokens_saida) == ("gpt-4o-mini", "texto", 2000, 500)
    assert float(u.custo_usd) == pytest.approx(0.0006)
    colunas = {c["name"] for c in inspect(fabrica().get_bind()).get_columns("uso_ia")}
    assert not colunas & {"texto", "conteudo", "mensagem", "prompt"}  # o conteúdo nunca é guardado

    def quebrada():
        raise RuntimeError("banco fora do ar")
    custos.registrar(quebrada, "gpt-4o-mini", "texto", 10, 10)  # não levanta erro


def test_resumo_de_hoje_e_do_mes(fabrica):
    custos.registrar(fabrica, "gpt-4o-mini", "texto", 1_000_000, 0, quando=AGORA)            # US$ 0,15
    custos.registrar(fabrica, "gpt-4o", "imagem", 100_000, 10_000, quando=AGORA - timedelta(days=3))  # US$ 0,35
    custos.registrar(fabrica, "whisper-1", "audio", segundos_audio=120, quando=AGORA)        # US$ 0,012
    custos.registrar(fabrica, "modelo-novo", "texto", 10, 10, quando=AGORA)                  # sem preço
    custos.registrar(fabrica, "gpt-4o-mini", "texto", 1_000_000, 0, quando=AGORA - timedelta(days=40))  # outro mês
    with fabrica() as s:
        d = custos.dados_custos(s, AGORA)
    json.dumps(d)  # o aplicativo recebe exatamente isto
    assert d["hoje"]["chamadas"] == 3 and d["hoje"]["custo_usd"] == pytest.approx(0.162)
    assert d["mes"]["chamadas"] == 4 and d["mes"]["custo_usd"] == pytest.approx(0.512)
    assert d["mes"]["minutos_audio"] == 2.0 and d["sem_preco"] == 1
    assert d["por_tipo"][0] == {"operacao": "imagem", "modelo": "gpt-4o", "chamadas": 1, "custo_usd": 0.35}
    texto = custos_whatsapp.painel(d)
    assert "Hoje: *US$ 0,1620* em 3 chamadas" in texto and "Outubro/2026: *US$ 0,5120* em 4 chamadas" in texto
    assert "• leitura de PDF (gpt-4o): US$ 0,3500 · 1" in texto and "modelo sem preço" in texto
    assert "R$" not in texto  # sem cotação no .env, não inventa câmbio
    d["dolar_brl"] = 5.0
    assert "(≈ R$ 0,81)" in custos_whatsapp.painel(d)


def test_comando_no_grupo(fabrica):
    with fabrica() as s:
        assert "Ainda não há uso da IA registrado" in coordenar("custo da IA", None, Contexto(s=s, agora=AGORA)).resposta
    custos.registrar(fabrica, "gpt-4o-mini", "texto", 2000, 500, quando=AGORA)
    with fabrica() as s:
        assert coordenar("Meu assessor, quanto gastei com a IA?", None,
                         Contexto(s=s, agora=AGORA)).resposta.startswith("💲 *Custo da IA*")


class Resposta:
    def __init__(self, corpo):
        self.corpo = corpo

    def raise_for_status(self):
        pass

    def json(self):
        return self.corpo


def test_provedor_informa_o_uso_de_texto_imagem_e_audio(monkeypatch):
    usos = []
    ia = OpenAIProvedor("chave", "gpt-4o-mini", ao_usar=lambda **u: usos.append(u))
    respostas = iter([
        {"model": "gpt-4o-mini-2024-07-18", "usage": {"prompt_tokens": 1200, "completion_tokens": 80},
         "choices": [{"message": {"content": "{\"intencao\": \"conversa\"}"}}]},
        {"model": "gpt-4o", "usage": {"prompt_tokens": 3000, "completion_tokens": 900},
         "choices": [{"message": {"content": "{\"eventos\": []}"}}]},
        {"text": " bom dia ", "duration": 7.5},
    ])
    monkeypatch.setattr("assessor.ia.provedor.httpx.post", lambda *a, **k: Resposta(next(respostas)))
    assert ia.json_chat("sistema", "oi") == {"intencao": "conversa"}
    assert ia.json_chat_imagens("sistema", "página", [b"jpeg"]) == {"eventos": []}
    assert ia.transcrever(b"ogg") == "bom dia"
    assert usos == [
        {"modelo": "gpt-4o-mini-2024-07-18", "operacao": "texto", "tokens_entrada": 1200, "tokens_saida": 80},
        {"modelo": "gpt-4o", "operacao": "imagem", "tokens_entrada": 3000, "tokens_saida": 900},
        {"modelo": "whisper-1", "operacao": "audio", "segundos_audio": 7.5}]
