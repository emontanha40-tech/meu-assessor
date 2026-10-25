import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from assessor import main
from assessor.config import Settings
from assessor.db import Base

EVENTO = {"event": "connection.update", "data": {}}  # evento que o assessor ignora: o teste é só a porta


def cliente_com(token: str):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    fabrica = sessionmaker(bind=engine, expire_on_commit=False)
    main.app.dependency_overrides.update({
        main.obter_sessao_factory: lambda: fabrica,
        main.get_settings: lambda: Settings(webhook_token=token, grupo_id="grupo@g.us"),
        main.obter_canal: lambda: None,
        main.obter_ia: lambda: None,
        main.obter_agenda_factory: lambda: None,
        main.obter_planilha_factory: lambda: None,
    })
    return TestClient(main.app)


@pytest.fixture(autouse=True)
def processados(monkeypatch):
    """Troca o processamento por um registro: o teste vê se a mensagem passou da porta, sem IA nem WhatsApp."""
    lista = []
    monkeypatch.setattr(main, "_processar", lambda corpo, *a: lista.append(corpo))
    yield lista
    main.app.dependency_overrides.clear()


def test_sem_codigo_recusa(processados):
    r = cliente_com("segredo-123").post("/webhook/evolution", json=EVENTO)
    assert r.status_code == 401 and processados == []


def test_codigo_errado_recusa(processados):
    r = cliente_com("segredo-123").post("/webhook/evolution", json=EVENTO, headers={"X-Assessor-Token": "outro"})
    assert r.status_code == 401 and processados == []


def test_codigo_certo_aceita(processados):
    r = cliente_com("segredo-123").post("/webhook/evolution", json=EVENTO,
                                        headers={"X-Assessor-Token": "segredo-123"})
    assert r.status_code == 200 and r.json() == {"ok": True} and processados == [EVENTO]


def test_sem_codigo_configurado_fica_fechado(processados):
    r = cliente_com("").post("/webhook/evolution", json=EVENTO, headers={"X-Assessor-Token": ""})
    assert r.status_code == 401 and processados == []
