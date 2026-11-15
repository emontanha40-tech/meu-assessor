"""Fase 2 do Pastor One: telas servidas em /app, modo demonstração isolado e dados fictícios só no banco demo."""
import random
from datetime import date

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from assessor import agendador, main
from assessor.config import get_settings
from assessor.db import Base
from assessor.demo import semear
from assessor.indicadores import painel
from assessor.models import Igreja, IndicadorValor, Membro, UsuarioApp


@pytest.fixture(autouse=True)
def chave(monkeypatch):
    get_settings.cache_clear()
    monkeypatch.setenv("SECRET_KEY", Fernet.generate_key().decode())
    yield
    get_settings.cache_clear()


@pytest.fixture
def s():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine, expire_on_commit=False)() as sessao:
        yield sessao


# ---------------- telas ----------------

def test_telas_servidas_com_cabecalhos_de_seguranca():
    c = TestClient(main.app)
    r = c.get("/app/")
    assert r.status_code == 200 and "Pastor One" in r.text and 'id="form-login"' in r.text
    assert "default-src 'self'" in r.headers["content-security-policy"]
    assert r.headers["x-frame-options"] == "DENY"
    for arquivo in ("app.js", "graficos.js", "estilo.css", "manifest.webmanifest", "sw.js", "icone.svg"):
        assert c.get(f"/app/{arquivo}").status_code == 200, arquivo
    assert c.get("/api/v1/eu").headers["cache-control"] == "no-store"  # dado não fica no navegador


def test_menu_da_especificacao_e_itens_restritos_escondidos():
    html = TestClient(main.app).get("/app/").text
    for item in ("Painel", "Igrejas", "Membros", "Aniversários", "Visitas", "Agenda", "Sair"):
        assert f">{item}<" in html, item
    assert 'data-tela="financas" data-restrito hidden' in html and 'data-tela="fidelidade" data-restrito hidden' in html


def test_service_worker_nao_guarda_dados():
    sw = TestClient(main.app).get("/app/sw.js").text
    assert 'url.pathname.startsWith("/api/")' in sw  # a API passa direto, sem cache


# ---------------- modo demonstração ----------------

def test_demo_nao_liga_agendador_nem_aceita_whatsapp(monkeypatch):
    monkeypatch.setenv("MODO_OPERACIONAL", "homologacao")
    for flag in ("AGENDADOR_HABILITADO", "WHATSAPP_HABILITADO", "OAUTH_HABILITADO",
                 "IA_HABILITADA", "INTEGRACOES_EXTERNAS_HABILITADAS",
                 "ROTINAS_AUTOMATICAS_HABILITADAS"):
        monkeypatch.setenv(flag, "false")
    monkeypatch.setenv("MODO_DEMO", "true")
    monkeypatch.setenv("WEBHOOK_TOKEN", "segredo")
    get_settings.cache_clear()

    def nao_pode(*a, **k):
        raise AssertionError("o agendador não pode ligar na demonstração")
    monkeypatch.setattr(agendador, "iniciar", nao_pode)
    with TestClient(main.app) as c:  # roda o início da aplicação
        r = c.post("/webhook/evolution", json={"event": "x"}, headers={"X-Assessor-Token": "segredo"})
    assert r.status_code == 503


def test_gerador_recusa_banco_que_nao_e_demo():
    with pytest.raises(semear.NaoEDemo):
        semear.conferir_banco_demo("assessor", modo_demo=True)
    with pytest.raises(semear.NaoEDemo):
        semear.conferir_banco_demo("pastorone_demo", modo_demo=False)
    semear.conferir_banco_demo("pastorone_demo", modo_demo=True)  # este pode


def test_dados_ficticios_completos_e_so_uma_vez(s, tmp_path):
    hoje = date(2026, 10, 25)
    resumo = semear.semear(s, hoje, random.Random(1))
    assert resumo == {"igrejas": 5, "membros": 180, "meses_de_indicadores": 6, "agendas": 62}
    from assessor.planejamento import consulta
    plano = consulta.dados_consulta(s, "itinerario", 2026, hoje)
    assert len(plano["eventos"]) == 53
    sem_atendimento = [i["igreja"] for i in plano["por_igreja"] if not i["atendimentos"]]
    assert sem_atendimento == ["Exemplo Boa Vista"]  # de propósito, para a tela mostrar o "nenhum"
    assert len(consulta.dados_consulta(s, "anp", 2026, hoje)["eventos"]) == 6
    assert semear.semear_agendas(s, hoje) == 0  # não repete
    assert all(i.nome.startswith("Exemplo ") for i in s.scalars(select(Igreja)))
    assert s.scalar(select(func.count()).select_from(Membro)) == 180
    assert s.scalar(select(func.count(func.distinct(IndicadorValor.periodo)))) == 6
    d = painel.dados_distrito(s, hoje)
    assert d["c1s1_geral"]["pontos"] and len(d["igrejas"]) == 5
    hist = painel.dados_historico(s, "dizimistas", None)
    assert [len(x["pontos"]) for x in hist["series"]] == [6, 6]
    with pytest.raises(semear.NaoEDemo):  # não semeia duas vezes
        semear.semear(s, hoje)
    arquivo = semear.criar_acesso_de_teste(s, tmp_path)
    assert "usuario=teste" in arquivo.read_text(encoding="utf-8")
    assert s.scalar(select(UsuarioApp).where(UsuarioApp.nome == "teste")).ativo
