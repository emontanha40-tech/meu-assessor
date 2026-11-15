"""IA no app (15/11/2026): áudio pelo Whisper, comandos em dois passos e orçamento da IA. Tudo simulado."""
import base64


import pytest
from sqlalchemy import select

from assessor import main
from assessor.agentes import coordenador
from assessor.agentes.base import Resultado
from assessor.api import rotas
from assessor.config import get_settings
from assessor.models import LogAuditoria
from tests.test_api import chave, cliente, entrar, fabrica, segredo  # noqa: F401 — fixtures reaproveitadas


class IAFalsa:
    def __init__(self):
        self.audios = []

    def transcrever(self, audio, nome="audio.ogg"):
        self.audios.append((len(audio), nome))
        return "quantos membros tem Sertaneja?"


@pytest.fixture
def logado(cliente, segredo, monkeypatch):  # noqa: F811
    assert entrar(cliente, segredo).status_code == 200
    rotas._COMANDOS.clear()
    return cliente


def test_rotas_novas_exigem_login(cliente, segredo):  # noqa: F811
    assert cliente.post("/api/v1/transcrever", json={"audio": "", "formato": "webm"}).status_code == 401
    assert cliente.post("/api/v1/comando", json={"texto": "marcar culto"}).status_code == 401
    assert cliente.get("/api/v1/ia/orcamento").status_code == 401


def test_transcrever_usa_o_whisper_e_nao_guarda_o_audio(logado, monkeypatch):
    ia = IAFalsa()
    monkeypatch.setattr(main, "obter_ia", lambda: ia)
    audio = base64.b64encode(b"\x00" * 4000).decode()
    r = logado.post("/api/v1/transcrever", json={"audio": audio, "formato": "mp4"})
    assert r.status_code == 200 and r.json() == {"texto": "quantos membros tem Sertaneja?"}
    assert ia.audios == [(4000, "audio.mp4")]
    assert logado.post("/api/v1/transcrever", json={"audio": audio, "formato": "exe"}).status_code == 422
    assert logado.post("/api/v1/transcrever", json={"audio": "@@@", "formato": "webm"}).status_code == 422
    grande = base64.b64encode(b"\x00" * (rotas.MAX_AUDIO_BYTES + 1)).decode()
    assert logado.post("/api/v1/transcrever", json={"audio": grande, "formato": "webm"}).status_code == 413


def test_transcrever_sem_ia_avisa(logado, monkeypatch):
    monkeypatch.setattr(main, "obter_ia", lambda: None)
    audio = base64.b64encode(b"\x00" * 4000).decode()
    assert logado.post("/api/v1/transcrever", json={"audio": audio, "formato": "webm"}).status_code == 503


def test_comando_nada_executa_antes_de_confirmar(logado, monkeypatch, fabrica):  # noqa: F811
    feitos = []
    monkeypatch.setattr(coordenador, "coordenar", lambda texto, ia, ctx, somente_leitura=False: (
        feitos.append((texto, somente_leitura, ctx.canal)) or Resultado("registro", "Anotei: gasto de 30.")))
    r = logado.post("/api/v1/comando", json={"texto": "gastei 30 de gasolina"})
    assert r.status_code == 200 and feitos == []  # 1º passo: só mostra o que será feito
    token = r.json()["token"]
    assert logado.post("/api/v1/comando/confirmar", json={"token": "errado"}).status_code == 409
    # o token errado invalida o pedido: precisa propor de novo
    token = logado.post("/api/v1/comando", json={"texto": "gastei 30 de gasolina"}).json()["token"]
    r = logado.post("/api/v1/comando/confirmar", json={"token": token, "resposta": "sim"})
    assert r.status_code == 200 and r.json()["feito"] is True and "Anotei" in r.json()["resposta"]
    assert feitos == [("gastei 30 de gasolina", False, None)]  # sem canal: o app nunca envia WhatsApp
    assert logado.post("/api/v1/comando/confirmar", json={"token": token}).status_code == 409  # uso único
    with fabrica() as s:
        assert s.scalar(select(LogAuditoria).where(LogAuditoria.acao == "app.comando")).canal == "app"


def test_comando_cancelado_nao_faz_nada(logado, monkeypatch):
    feitos = []
    monkeypatch.setattr(coordenador, "coordenar", lambda *a, **k: feitos.append(a) or Resultado("x", "feito"))
    token = logado.post("/api/v1/comando", json={"texto": "marcar culto sábado"}).json()["token"]
    r = logado.post("/api/v1/comando/confirmar", json={"token": token, "resposta": "nao"})
    assert r.json() == {"resposta": "Beleza, não fiz nada.", "feito": False, "precisa_confirmar": False}
    assert feitos == []


def test_acao_com_confirmacao_propria_pede_o_segundo_confirmar(logado, monkeypatch, fabrica):  # noqa: F811
    from assessor import confirmacoes

    def coordenar_falso(texto, ia, ctx, somente_leitura=False):
        confirmacoes.criar(ctx.s, "agenda", {"titulo": "Culto"}, ctx.agora)
        return Resultado("agenda", "Marcar *Culto* sábado 19h? Responda sim ou não.")
    monkeypatch.setattr(coordenador, "coordenar", coordenar_falso)
    resolvidos = []
    monkeypatch.setattr(coordenador, "_resolver_confirmacao",
                        lambda pend, resp, ctx: resolvidos.append(resp) or Resultado("confirmacao", "Marcado."))
    token = logado.post("/api/v1/comando", json={"texto": "marcar culto sábado 19h"}).json()["token"]
    r = logado.post("/api/v1/comando/confirmar", json={"token": token}).json()
    assert r["precisa_confirmar"] is True and r["feito"] is False and resolvidos == []
    r2 = logado.post("/api/v1/comando/confirmar", json={"token": r["token"], "resposta": "sim"}).json()
    assert r2["resposta"] == "Marcado." and resolvidos == ["sim"]


def test_orcamento_mostra_motores_e_tetos_sem_chaves(logado, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-segredo-de-teste")
    monkeypatch.setenv("CEREBRO_MOTORES", "openai,local")
    monkeypatch.setenv("TETO_OPENAI_USD_MES", "0")
    get_settings.cache_clear()
    d = logado.get("/api/v1/ia/orcamento").json()
    assert d["motores_configurados"] == ["openai", "local"]
    assert "openai" not in d["motores_prontos"]  # sem teto, o ChatGPT não liga
    assert d["teto_openai_usd"] == 0 and d["chave_openai"] is True
    assert "sk-segredo" not in str(d)
