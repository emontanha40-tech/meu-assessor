"""Isolamento inicial: dois pastores fictícios, sessões reais do modelo e SQLite em memória."""
from dataclasses import FrozenInstanceError
from datetime import datetime, timedelta
from uuid import UUID

from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from assessor import main
from assessor.agentes.base import FUSO
from assessor.api import acesso, rotas
from assessor.autorizacao import AcessoNegado, ContextoAutorizado, Permissao, exigir_tenant, exigir_usuario
from assessor.config import get_settings
from assessor.db import Base
from assessor.models import SessaoApp, UsuarioApp


@pytest.fixture
def pastores(monkeypatch):
    monkeypatch.setenv("SECRET_KEY", Fernet.generate_key().decode())
    get_settings.cache_clear()
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)  # Apenas SQLite em memória; nenhuma migração.
    fabrica = sessionmaker(bind=engine, expire_on_commit=False)
    dados = {}
    with fabrica() as s:
        agora = datetime.now(FUSO)
        for nome in ("pastor_ficticio_a", "pastor_ficticio_b"):
            u, segredo = acesso.criar_usuario(s, nome, "senha-inteiramente-ficticia")
            u.ativo = True
            s.commit()
            codigo = acesso.codigo_totp(segredo, int(agora.timestamp() // acesso.PASSO_TOTP))
            token = acesso.login(s, nome, "senha-inteiramente-ficticia", codigo, agora)
            se = acesso.sessao(s, token, agora)
            dados[nome[-1]] = {"usuario_id": u.id, "sessao_id": se.id, "token": token,
                               "contexto": acesso.contexto_da_sessao(s, se)}
    try:
        yield fabrica, dados
    finally:
        engine.dispose()
        get_settings.cache_clear()


@pytest.fixture
def cliente_autorizacao(pastores):
    fabrica, _ = pastores
    main.app.dependency_overrides[rotas.obter_sessao_factory] = lambda: fabrica
    main.app.dependency_overrides[rotas.obter_agenda_factory] = lambda: (lambda s: None)
    try:
        yield TestClient(main.app)
    finally:
        main.app.dependency_overrides.clear()


@pytest.mark.parametrize("ator,outro", [("a", "b"), ("b", "a")])
def test_pastor_consulta_somente_suas_sessoes(pastores, ator, outro):
    fabrica, dados = pastores
    with fabrica() as s:
        ctx = dados[ator]["contexto"]
        propria = acesso.consultar_sessao_autorizada(s, ctx, dados[ator]["sessao_id"])
        assert propria.usuario_id == dados[ator]["usuario_id"]
        # Também funciona se o objeto alheio já foi carregado no cache ORM.
        s.get(SessaoApp, dados[outro]["sessao_id"])
        assert acesso.consultar_sessao_autorizada(s, ctx, dados[outro]["sessao_id"]) is None
        assert acesso.consultar_sessao_autorizada(s, ctx, 999999) is None


@pytest.mark.parametrize("ator,outro", [("a", "b"), ("b", "a")])
def test_pastor_nao_encerra_sessao_do_outro(pastores, ator, outro):
    fabrica, dados = pastores
    with fabrica() as s:
        assert not acesso.encerrar_sessao_autorizada(s, dados[ator]["contexto"], dados[outro]["sessao_id"])
        assert not s.get(SessaoApp, dados[outro]["sessao_id"]).encerrada
        assert acesso.encerrar_sessao_autorizada(s, dados[ator]["contexto"], dados[ator]["sessao_id"])
    with fabrica() as s:
        assert s.get(SessaoApp, dados[ator]["sessao_id"]).encerrada
        assert not s.get(SessaoApp, dados[outro]["sessao_id"]).encerrada


def test_sem_contexto_nao_consulta_nem_grava(pastores):
    fabrica, dados = pastores
    with fabrica() as s:
        with pytest.raises(AcessoNegado):
            acesso.consultar_sessao_autorizada(s, None, dados["a"]["sessao_id"])
        with pytest.raises(AcessoNegado):
            acesso.encerrar_sessao_autorizada(s, None, dados["a"]["sessao_id"])
        assert not s.get(SessaoApp, dados["a"]["sessao_id"]).encerrada


def test_leitura_nao_concede_escrita(pastores):
    fabrica, dados = pastores
    ctx = ContextoAutorizado(dados["a"]["usuario_id"], frozenset({Permissao.CONSULTAR_USUARIO}))
    with fabrica() as s:
        assert acesso.consultar_sessao_autorizada(s, ctx, dados["a"]["sessao_id"])
        with pytest.raises(AcessoNegado):
            acesso.encerrar_sessao_autorizada(s, ctx, dados["a"]["sessao_id"])


def test_contexto_imutavel_e_sem_referencia_mutavel():
    permissoes = {Permissao.CONSULTAR_USUARIO}
    ctx = ContextoAutorizado(1, permissoes)
    permissoes.add(Permissao.ALTERAR_USUARIO)
    assert Permissao.ALTERAR_USUARIO not in ctx.permissoes
    with pytest.raises(FrozenInstanceError):
        ctx.usuario_id = 2


@pytest.mark.parametrize("usuario_id", [0, -1, True, "1", None])
def test_identidade_invalida_nao_cria_contexto(usuario_id):
    with pytest.raises(ValueError):
        ContextoAutorizado(usuario_id, frozenset())


def test_permissao_e_tenant_precisam_de_tipos_explicitos():
    with pytest.raises(ValueError):
        ContextoAutorizado(1, frozenset({"alterar_usuario"}))
    with pytest.raises(ValueError):
        ContextoAutorizado(1, frozenset(), tenant_id="tenant-forjado")


def test_politica_futura_recusa_outro_tenant_e_contexto_ausente():
    # Exercita somente a política em memória, não RLS ou esquema inexistente.
    a = UUID("00000000-0000-4000-8000-000000000001")
    b = UUID("00000000-0000-4000-8000-000000000002")
    for ator, proprio, alheio in ((1, a, b), (2, b, a)):
        ctx = ContextoAutorizado(ator, frozenset({Permissao.CONSULTAR_TENANT, Permissao.ALTERAR_TENANT}), proprio)
        for permissao in (Permissao.CONSULTAR_TENANT, Permissao.ALTERAR_TENANT):
            exigir_tenant(ctx, proprio, permissao)
            with pytest.raises(AcessoNegado):
                exigir_tenant(ctx, alheio, permissao)
            with pytest.raises(AcessoNegado):
                exigir_tenant(None, proprio, permissao)
        with pytest.raises(AcessoNegado):
            exigir_usuario(ctx, ator, Permissao.CONSULTAR_TENANT)


def test_contexto_da_sessao_nao_inventa_tenant(pastores):
    _, dados = pastores
    ctx = dados["a"]["contexto"]
    assert ctx.tenant_id is None
    with pytest.raises(AcessoNegado):
        exigir_tenant(ctx, UUID("00000000-0000-4000-8000-000000000001"))
    with pytest.raises(AcessoNegado):
        exigir_usuario(ctx, dados["b"]["usuario_id"])


def test_usuario_desativado_perde_sessao_e_reconfirmacao(pastores):
    fabrica, dados = pastores
    with fabrica() as s, fabrica() as outra:
        se = acesso.sessao(s, dados["a"]["token"])
        s.get(UsuarioApp, dados["a"]["usuario_id"])
        u = outra.get(UsuarioApp, dados["a"]["usuario_id"])
        u.ativo = False
        outra.commit()
        assert acesso.sessao(s, dados["a"]["token"]) is None
        assert acesso.contexto_da_sessao(s, se) is None
        assert not acesso.confirmar(s, se, "000000")


def test_sessao_encerrada_ou_expirada_nao_autentica(pastores):
    fabrica, dados = pastores
    with fabrica() as s:
        se = s.get(SessaoApp, dados["a"]["sessao_id"])
        se.encerrada = True
        s.commit()
        assert acesso.contexto_da_sessao(s, se) is None
        assert acesso.sessao(s, dados["a"]["token"]) is None
        assert acesso.sessao(s, dados["b"]["token"], datetime.now(FUSO) + timedelta(hours=13)) is None


@pytest.mark.parametrize("ator", ["a", "b"])
def test_dois_usuarios_nao_liberam_consultas_pastorais_globais(cliente_autorizacao, pastores, ator):
    _, dados = pastores
    for rota in ("/api/v1/igrejas", "/api/v1/distrito", "/api/v1/membros", "/api/v1/fidelidade"):
        r = cliente_autorizacao.get(rota, headers={"Authorization": "Bearer " + dados[ator]["token"],
                                                "X-Usuario-Id": str(dados["b"]["usuario_id"]),
                                                "X-Tenant-Id": "tenant-forjado"})
        assert r.status_code == 403


def test_saida_http_usa_identidade_autenticada_e_ignora_ids_do_cliente(cliente_autorizacao, pastores):
    fabrica, dados = pastores
    r = cliente_autorizacao.post("/api/v1/sair", headers={"Authorization": "Bearer " + dados["a"]["token"]},
                                json={"usuario_id": dados["b"]["usuario_id"], "sessao_id": dados["b"]["sessao_id"]})
    assert r.status_code == 200
    with fabrica() as s:
        assert s.get(SessaoApp, dados["a"]["sessao_id"]).encerrada
        assert not s.get(SessaoApp, dados["b"]["sessao_id"]).encerrada


def test_api_preserva_usuario_unico_e_recusa_desativado(cliente_autorizacao, pastores):
    fabrica, dados = pastores
    with fabrica() as s:
        s.get(UsuarioApp, dados["b"]["usuario_id"]).ativo = False
        s.commit()
    headers = {"Authorization": "Bearer " + dados["a"]["token"], "X-Usuario-Id": str(dados["b"]["usuario_id"])}
    assert cliente_autorizacao.get("/api/v1/eu", headers=headers).json()["usuario"] == "pastor_ficticio_a"
    assert cliente_autorizacao.get("/api/v1/igrejas", headers=headers).status_code == 200
    assert cliente_autorizacao.get("/api/v1/eu", headers={"Authorization": "Bearer " + dados["b"]["token"]}).status_code == 401


def test_dependencia_resolve_contexto_pelo_token(cliente_autorizacao, pastores):
    # Usa a dependência real, sem adicionar rota ao aplicativo de produção.
    from fastapi import Depends, FastAPI
    fabrica, dados = pastores
    app = FastAPI()
    app.dependency_overrides[rotas.obter_sessao_factory] = lambda: fabrica

    @app.get("/contexto")
    def contexto(ctx: ContextoAutorizado = Depends(rotas.contexto_autorizado)):
        return {"usuario_id": ctx.usuario_id, "tenant_id": ctx.tenant_id}

    cliente = TestClient(app)
    assert cliente.get("/contexto").status_code == 401
    for ator, outro in (("a", "b"), ("b", "a")):
        r = cliente.get("/contexto", params={"usuario_id": dados[outro]["usuario_id"]},
                        headers={"Authorization": "Bearer " + dados[ator]["token"], "X-Tenant-Id": "forjado"})
        assert r.json() == {"usuario_id": dados[ator]["usuario_id"], "tenant_id": None}
