"""Proteção de todos os testes: nunca usar a chave real do Claude que está no .env.

Sem isto, com a ANTHROPIC_API_KEY preenchida, testes antigos chamariam o Claude de verdade (lento e com custo).
Quem precisa do cérebro coloca uma "chave-de-teste" e um cliente falso no próprio teste.
"""
import pytest

from assessor.config import get_settings


@pytest.fixture(autouse=True)
def sem_chave_real_do_claude(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    monkeypatch.setenv("OPENAI_API_KEY", "")
    # Regressões funcionais usam ativação EXPLÍCITA com clientes fictícios.
    # O roteiro protegido bloqueia rede e usa SQLite em memória. O padrão real
    # permanece homologação fechada e é testado na suíte tests/lightsail.
    monkeypatch.setenv("MODO_OPERACIONAL", "producao")
    for flag in ("AGENDADOR_HABILITADO", "WHATSAPP_HABILITADO", "OAUTH_HABILITADO",
                 "IA_HABILITADA", "INTEGRACOES_EXTERNAS_HABILITADAS",
                 "ROTINAS_AUTOMATICAS_HABILITADAS"):
        monkeypatch.setenv(flag, "true")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()
