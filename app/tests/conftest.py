"""Proteção de todos os testes: nunca usar a chave real do Claude que está no .env.

Sem isto, com a ANTHROPIC_API_KEY preenchida, testes antigos chamariam o Claude de verdade (lento e com custo).
Quem precisa do cérebro coloca uma "chave-de-teste" e um cliente falso no próprio teste.
"""
import pytest

from assessor.config import get_settings


@pytest.fixture(autouse=True)
def sem_chave_real_do_claude(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()
