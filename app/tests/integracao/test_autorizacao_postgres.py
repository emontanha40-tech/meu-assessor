"""Fundação de autorização no PostgreSQL descartável, sem tenants ou migrações reais."""
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from assessor import main
from assessor.api import acesso, rotas
from assessor.autorizacao import AcessoNegado, ContextoAutorizado, Permissao
from assessor.models import SessaoApp, UsuarioApp
from tests.integracao.test_postgres import banco_postgres


@pytest.fixture
def pastores_postgres(banco_postgres):
    s = banco_postgres
    agora = datetime.now(timezone.utc)
    dados = {}
    for letra in ("a", "b"):
        u, segredo = acesso.criar_usuario(s, f"pastor_ficticio_pg_{letra}", "senha-ficticia-do-postgres")
        u.ativo = True
        s.commit()
        codigo = acesso.codigo_totp(segredo, int(agora.timestamp() // acesso.PASSO_TOTP))
        token = acesso.login(s, u.nome, "senha-ficticia-do-postgres", codigo, agora)
        assert token
        se = acesso.sessao(s, token, agora)
        dados[letra] = {"usuario_id": u.id, "sessao_id": se.id, "token": token,
                        "segredo": segredo, "contexto": acesso.contexto_da_sessao(s, se)}
    return s, dados, agora


@pytest.fixture
def cliente_postgres(pastores_postgres):
    s, _, _ = pastores_postgres

    @contextmanager
    def fabrica():
        # Requisições sequenciais com Session própria; a conexão pertence à transação
        # externa descartável da fixture, que reverte inclusive commits da aplicação.
        with Session(bind=s.get_bind(), expire_on_commit=False, join_transaction_mode="create_savepoint") as outra:
            yield outra

    anteriores = main.app.dependency_overrides.copy()
    main.app.dependency_overrides[rotas.obter_sessao_factory] = lambda: fabrica
    main.app.dependency_overrides[rotas.obter_agenda_factory] = lambda: (lambda _: None)
    try:
        yield TestClient(main.app)
    finally:
        main.app.dependency_overrides.clear()
        main.app.dependency_overrides.update(anteriores)


@pytest.mark.parametrize("ator,outro", [("a", "b"), ("b", "a")])
def test_consulta_filtrada_por_usuario_no_postgres(pastores_postgres, ator, outro):
    s, dados, _ = pastores_postgres
    ctx = dados[ator]["contexto"]
    assert acesso.consultar_sessao_autorizada(s, ctx, dados[ator]["sessao_id"]).usuario_id == ctx.usuario_id
    s.get(SessaoApp, dados[outro]["sessao_id"])
    assert acesso.consultar_sessao_autorizada(s, ctx, dados[outro]["sessao_id"]) is None
    assert acesso.consultar_sessao_autorizada(s, ctx, -1) is None


@pytest.mark.parametrize("ator,outro", [("a", "b"), ("b", "a")])
def test_escrita_nao_encerra_sessao_alheia_no_postgres(pastores_postgres, ator, outro):
    s, dados, _ = pastores_postgres
    ctx = dados[ator]["contexto"]
    assert not acesso.encerrar_sessao_autorizada(s, ctx, dados[outro]["sessao_id"])
    assert acesso.encerrar_sessao_autorizada(s, ctx, dados[ator]["sessao_id"])
    s.expire_all()
    assert s.get(SessaoApp, dados[ator]["sessao_id"]).encerrada
    assert not s.get(SessaoApp, dados[outro]["sessao_id"]).encerrada


def test_contexto_ausente_e_permissao_insuficiente_no_postgres(pastores_postgres):
    s, dados, _ = pastores_postgres
    for contexto in (None, ContextoAutorizado(dados["a"]["usuario_id"], frozenset({Permissao.CONSULTAR_USUARIO}))):
        with pytest.raises(AcessoNegado):
            acesso.encerrar_sessao_autorizada(s, contexto, dados["a"]["sessao_id"])
    assert not s.get(SessaoApp, dados["a"]["sessao_id"]).encerrada
    assert dados["a"]["contexto"].tenant_id is None


def test_desativacao_revalidada_no_postgres(pastores_postgres):
    s, dados, _ = pastores_postgres
    se = s.get(SessaoApp, dados["a"]["sessao_id"])
    u = s.get(UsuarioApp, dados["a"]["usuario_id"])
    # SQL evita atualizar o objeto ORM previamente carregado: a autenticação deve
    # reler o estado persistido em vez de confiar no cache da sessão.
    s.execute(UsuarioApp.__table__.update().where(UsuarioApp.id == u.id).values(ativo=False))
    s.commit()
    assert acesso.sessao(s, dados["a"]["token"]) is None
    assert acesso.contexto_da_sessao(s, se) is None
    assert not acesso.confirmar(s, se, "000000")


@pytest.mark.parametrize("ator", ["a", "b"])
def test_api_recusa_consulta_global_com_dois_usuarios_no_postgres(cliente_postgres, pastores_postgres, ator):
    _, dados, _ = pastores_postgres
    for caminho in ("/api/v1/igrejas", "/api/v1/distrito", "/api/v1/fidelidade"):
        r = cliente_postgres.get(caminho, headers={"Authorization": "Bearer " + dados[ator]["token"],
                                                  "X-Usuario-Id": "999999", "X-Tenant-Id": "forjado"})
        assert r.status_code == 403


def test_fluxo_usuario_unico_preservado_no_postgres(cliente_postgres, pastores_postgres, monkeypatch):
    s, dados, agora = pastores_postgres
    s.get(UsuarioApp, dados["b"]["usuario_id"]).ativo = False
    s.commit()
    # Um novo login, cookie, consulta, reconfirmação e saída usam somente dados fictícios.
    instante = agora + timedelta(seconds=acesso.PASSO_TOTP)
    monkeypatch.setattr(rotas, "agora", lambda: instante)
    codigo = acesso.codigo_totp(dados["a"]["segredo"], int(instante.timestamp() // acesso.PASSO_TOTP))
    r = cliente_postgres.post("/api/v1/entrar", json={"usuario": "pastor_ficticio_pg_a",
                                                      "senha": "senha-ficticia-do-postgres", "codigo": codigo})
    assert r.status_code == 200
    assert "httponly" in r.headers["set-cookie"].lower()
    assert cliente_postgres.get("/api/v1/eu").json()["usuario"] == "pastor_ficticio_pg_a"
    assert cliente_postgres.get("/api/v1/igrejas").status_code == 200
    instante += timedelta(seconds=acesso.PASSO_TOTP)
    codigo = acesso.codigo_totp(dados["a"]["segredo"], int(instante.timestamp() // acesso.PASSO_TOTP))
    assert cliente_postgres.post("/api/v1/confirmar", json={"codigo": codigo}).status_code == 200
    assert cliente_postgres.post("/api/v1/sair").status_code == 200
    assert cliente_postgres.get("/api/v1/eu").status_code == 401


def test_saida_http_nao_altera_outro_usuario_no_postgres(cliente_postgres, pastores_postgres):
    s, dados, _ = pastores_postgres
    r = cliente_postgres.post("/api/v1/sair", headers={"Authorization": "Bearer " + dados["a"]["token"]},
                              json={"usuario_id": dados["b"]["usuario_id"], "sessao_id": dados["b"]["sessao_id"]})
    assert r.status_code == 200
    s.expire_all()
    assert s.get(SessaoApp, dados["a"]["sessao_id"]).encerrada
    assert not s.get(SessaoApp, dados["b"]["sessao_id"]).encerrada
