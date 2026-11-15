"""Saúde ASGI do rollback corrigido, com banco em memória e clientes locais."""
from fastapi.testclient import TestClient

from assessor import main
from assessor.config import get_settings
from tests.test_api import chave, fabrica  # noqa: F401


def test_rollback_saude_sem_rota_unificada(fabrica, monkeypatch):
    monkeypatch.setenv('MODO_DEMO', 'true')
    monkeypatch.setenv('OPENAI_API_KEY', '')
    monkeypatch.setenv('ANTHROPIC_API_KEY', '')
    get_settings.cache_clear()
    monkeypatch.setitem(main.app.dependency_overrides, main.obter_sessao_factory, lambda: fabrica)
    with TestClient(main.app) as http:
        assert http.get('/health').json()['status'] == 'ok'
        assert http.post('/api/v1/assistente', json={'pergunta':'ajuda'}).status_code == 404
        assert main.obter_ia() is None
    get_settings.cache_clear()
