"""Somente dados sintéticos. Provas adicionais sobre a composição montada."""
from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from assessor import main
from assessor.api import rotas, acesso
from assessor.agentes import coordenador
from assessor.agentes.base import Contexto, FUSO
from assessor.config import get_settings
from assessor.models import SessaoApp, UsuarioApp
from assessor.processamento import status_sistema
from tests.test_api import chave, fabrica, cliente, segredo, entrar  # noqa: F401


@pytest.mark.parametrize('pergunta', ['ajuda', 'status'])
@pytest.mark.parametrize('canal', ['voz', 'app'])
def test_equivalencia_local_whatsapp_voice(cliente, segredo, fabrica, monkeypatch, pergunta, canal):
    momento = datetime.now(FUSO)
    monkeypatch.setattr(rotas, 'agora', lambda: momento)
    assert entrar(cliente, segredo).status_code == 200
    r = cliente.post('/api/v1/assistente', json={'pergunta':pergunta, 'canal':canal})
    assert r.status_code == 200
    with fabrica() as s:
        ctx = Contexto(s=s, agora=momento, status=status_sistema(s, None, False), permitir_restritas=True)
        zap = coordenador.coordenar(pergunta, None, ctx)
    assert r.json()['resposta'] == zap.resposta
    assert r.json()['somente_leitura'] is True


def test_cliente_nao_eleva_contexto(cliente, segredo, fabrica, monkeypatch):
    assert entrar(cliente, segredo).status_code == 200
    with fabrica() as s:
        se = s.scalar(select(SessaoApp))
        se.confirmado_em -= timedelta(minutes=11)
        s.commit()
    original = coordenador.coordenar
    visto = []
    def conferir(pergunta, ia, ctx, **kwargs):
        assert kwargs == {'somente_leitura': True}
        assert ctx.permitir_restritas is False
        assert ctx.planilha is None and ctx.canal is None and ctx.enviar_arquivo is None
        visto.append(True)
        return original(pergunta, ia, ctx, **kwargs)
    monkeypatch.setattr(coordenador, 'coordenar', conferir)
    r = cliente.post('/api/v1/assistente', json={'pergunta':'ajuda', 'somente_leitura':False,
        'permitir_restritas':True, 'usuario_id':999, 'permissoes':['alterar_usuario']})
    assert r.status_code == 200 and visto == [True]
    assert r.json()['restrito_liberado'] is False
    with fabrica() as s:
        s.scalar(select(UsuarioApp)).ativo = False
        s.commit()
    assert cliente.post('/api/v1/assistente', json={'pergunta':'ajuda'}).status_code == 401


def test_startup_saude_sem_ia_automatica(fabrica, monkeypatch):
    eventos = []
    class AgendadorFalso:
        def shutdown(self, wait=False):eventos.append('encerrado')
    def iniciar(*args, **kwargs):
        eventos.append('iniciado')
        return AgendadorFalso()
    monkeypatch.setenv('MODO_DEMO', 'false')
    monkeypatch.setenv('OPENAI_API_KEY', '')
    monkeypatch.setenv('ANTHROPIC_API_KEY', '')
    get_settings.cache_clear()
    monkeypatch.setattr(main.agendador, 'iniciar', iniciar)
    monkeypatch.setattr(main, 'OpenAIProvedor', lambda *a, **k: pytest.fail('IA paga não deve ser criada'))
    monkeypatch.setitem(main.app.dependency_overrides, main.obter_sessao_factory, lambda: fabrica)
    with TestClient(main.app) as http:
        assert http.get('/health').json()['status'] == 'ok'
        assert main.obter_ia() is None
        assert http.post('/api/v1/assistente', json={'pergunta':'ajuda'}).status_code == 401
    assert eventos == ['iniciado', 'encerrado']
    get_settings.cache_clear()
