"""Cérebro com motores trocáveis (regra do pastor, 15/11/2026): ChatGPT preferencial, IA local para o simples, Claude
como alternativa — sempre com teto. Tudo com respostas simuladas: nada é cobrado e nada sai do computador."""
from datetime import datetime
from decimal import Decimal

import httpx
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from assessor.agentes.base import FUSO, Contexto
from assessor.config import get_settings
from assessor.db import Base
from assessor.ia import cerebro, custos, ferramentas
from assessor.models import Igreja, Membro, UsoIA

AGORA = datetime(2026, 11, 15, 9, 0, tzinfo=FUSO)


@pytest.fixture
def s(monkeypatch, tmp_path):
    get_settings.cache_clear()
    monkeypatch.setenv("DADOS_DIR", str(tmp_path))
    monkeypatch.setenv("TETO_IA_USD_MES", "20")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    monkeypatch.setenv("OPENAI_API_KEY", "chave-de-teste")
    monkeypatch.setenv("CEREBRO_MOTORES", "openai,local,claude")
    monkeypatch.setenv("TETO_OPENAI_USD_MES", "10")
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine, expire_on_commit=False)() as sessao:
        ig = Igreja(nome="Sertaneja")
        sessao.add(ig)
        sessao.flush()
        sessao.add(Membro(nome="Ana Teste", igreja_id=ig.id, e_membro=True, classificacao="1. Frequente"))
        sessao.commit()
        yield sessao
    cerebro.post_compat = None
    get_settings.cache_clear()


class Resposta:
    def __init__(self, corpo, status=200):
        self.corpo, self.status_code = corpo, status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise httpx.HTTPStatusError("falha simulada", request=httpx.Request("POST", "http://x"), response=None)

    def json(self):
        return self.corpo


def chat(conteudo="", chamadas=None, entrada=1000, cache=0, saida=100):
    msg = {"role": "assistant", "content": conteudo}
    if chamadas:
        msg["tool_calls"] = chamadas
    return Resposta({"choices": [{"message": msg}], "usage": {"prompt_tokens": entrada, "completion_tokens": saida,
                                                              "prompt_tokens_details": {"cached_tokens": cache}}})


def roteiro(respostas, pedidos):
    fila = list(respostas)

    def post(url, headers=None, json=None, timeout=None):
        pedidos.append({"url": url, "headers": headers, "json": json})
        r = fila.pop(0)
        if isinstance(r, Exception):
            raise r
        return r
    return post


def test_padrao_continua_o_claude_de_hoje(monkeypatch, s):
    monkeypatch.delenv("CEREBRO_MOTORES")
    get_settings.cache_clear()
    assert get_settings().cerebro_motores == "claude"  # sem configurar, nada muda em produção
    assert get_settings().teto_openai_usd_mes == 10  # (definido pelo teste; o padrão de fábrica é 0 = desligado)


def test_chatgpt_nao_liga_sem_teto(monkeypatch, s):
    monkeypatch.setenv("TETO_OPENAI_USD_MES", "0")
    get_settings.cache_clear()
    assert "openai" not in cerebro.motores_disponiveis(get_settings(), Contexto(s=s, agora=AGORA), "oi")


def test_chatgpt_para_no_teto_e_passa_ao_proximo(s):
    s.add(UsoIA(quando=AGORA, modelo="gpt-6.1-sol", operacao="cerebro", tokens_entrada=1, tokens_saida=1,
                segundos_audio=0, custo_usd=Decimal("10.5")))
    s.commit()
    prontos = cerebro.motores_disponiveis(get_settings(), Contexto(s=s, agora=AGORA), "quantos membros?")
    assert prontos == ["local"]  # sem Claude (sem chave); ChatGPT parou no teto


def test_modelo_sem_preco_nao_liga(monkeypatch, s):
    monkeypatch.setenv("CEREBRO_OPENAI_MODELO", "gpt-desconhecido")
    get_settings.cache_clear()
    assert "openai" not in cerebro.motores_disponiveis(get_settings(), Contexto(s=s, agora=AGORA), "oi")


def test_local_so_para_perguntas_simples(s):
    cfg = get_settings()
    ctx = Contexto(s=s, agora=AGORA)
    assert "local" in cerebro.motores_disponiveis(cfg, ctx, "quantos membros tem Sertaneja?")
    assert "local" not in cerebro.motores_disponiveis(cfg, ctx, "monte meu plano de evangelismo de 2027")
    assert "local" not in cerebro.motores_disponiveis(cfg, ctx, "oi", papel="planejamento")


def test_chatgpt_usa_as_mesmas_ferramentas_e_registra_o_custo(s):
    nome = ferramentas.definicoes(False)[0]["name"]
    pedidos = []
    cerebro.post_compat = roteiro([
        chat(chamadas=[{"id": "c1", "type": "function", "function": {"name": nome, "arguments": "{}"}}],
             entrada=5000, cache=4000),
        chat("Resposta final com os *dados*.", entrada=6000, cache=5000, saida=200)], pedidos)
    r = cerebro.responder("quantos membros?", Contexto(s=s, agora=AGORA))
    assert r is not None and "Resposta final" in r.resposta
    assert pedidos[0]["url"] == "https://api.openai.com/v1/chat/completions"
    assert pedidos[0]["json"]["model"] == "gpt-6.1-sol"
    nomes = {t["function"]["name"] for t in pedidos[0]["json"]["tools"]}
    assert nome in nomes and "web_search" not in nomes and "acao" not in nomes  # sem ações quando legado=None
    assert any(m["role"] == "tool" and m["tool_call_id"] == "c1" for m in pedidos[1]["json"]["messages"])
    uso = s.scalar(select(UsoIA).where(UsoIA.operacao == "cerebro"))
    # 2000 entrada sem cache × $2 + 9000 cache × $0,10 + 300 saída × $10, por 1M
    esperado = (Decimal(2) * 2000 + Decimal("0.10") * 9000 + Decimal(10) * 300) / 1_000_000
    assert uso.modelo == "gpt-6.1-sol" and uso.custo_usd == esperado
    assert custos.gasto_do_mes(s, AGORA, "gpt-") == pytest.approx(float(esperado))


def test_chatgpt_falha_e_a_ia_local_responde_sem_custo(s):
    pedidos = []
    cerebro.post_compat = roteiro([httpx.ConnectError("sem rede"),
                                   chat("<think>raciocínio interno</think>São 1 membro em Sertaneja.")], pedidos)
    r = cerebro.responder("quantos membros?", Contexto(s=s, agora=AGORA))
    assert r.resposta == "São 1 membro em Sertaneja."  # o <think> nunca vai ao pastor
    assert pedidos[1]["url"].endswith(":11434/v1/chat/completions") and pedidos[1]["headers"] == {}
    uso = s.scalar(select(UsoIA).where(UsoIA.modelo.like("local:%")))
    assert uso.custo_usd == 0


def test_nenhum_motor_devolve_none_para_o_caminho_antigo(monkeypatch, s):
    monkeypatch.setenv("CEREBRO_MOTORES", "openai")
    get_settings.cache_clear()
    cerebro.post_compat = roteiro([Resposta({}, 500)], [])
    assert cerebro.responder("quantos membros?", Contexto(s=s, agora=AGORA)) is None


def test_argumentos_invalidos_da_ia_nao_derrubam(s):
    nome = ferramentas.definicoes(False)[0]["name"]
    cerebro.post_compat = roteiro([
        chat(chamadas=[{"id": "c1", "type": "function", "function": {"name": nome, "arguments": "{quebrado"}}]),
        chat("Pronto.")], [])
    assert cerebro.responder("quantos membros?", Contexto(s=s, agora=AGORA)).resposta == "Pronto."
