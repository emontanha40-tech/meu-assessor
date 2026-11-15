"""Contratos de sessão com dois pastores fictícios e nenhuma integração externa."""
from datetime import datetime, timedelta

import pytest
from sqlalchemy import select

from assessor.agentes.base import FUSO
from assessor.api import acesso, rotas
from assessor.autorizacao import AcessoNegado
from assessor.models import SessaoApp, UsuarioApp
from tests.test_autorizacao import cliente_autorizacao, pastores


@pytest.mark.parametrize("token", ["", "invalido", "a" * 4096, "á🔒", "Bearer falso"])
def test_token_invalido_nao_identifica_usuario(cliente_autorizacao, pastores, token):
    fabrica, dados = pastores
    assert cliente_autorizacao.get("/api/v1/eu", headers={"Authorization": ("Bearer " + token).encode("utf-8")}).status_code == 401
    with fabrica() as s:
        assert len(s.scalars(select(SessaoApp)).all()) == 2
        assert not s.get(SessaoApp, dados["a"]["sessao_id"]).encerrada


@pytest.mark.parametrize("limite", ["ociosa", "maxima"])
def test_sessao_expira_no_instante_limite(pastores, limite):
    fabrica, dados = pastores
    agora = datetime.now(FUSO)
    with fabrica() as s:
        se = s.get(SessaoApp, dados["a"]["sessao_id"])
        se.criada_em = agora - (acesso.SESSAO_MAXIMA if limite == "maxima" else timedelta(hours=1))
        se.ultimo_uso = agora - (acesso.SESSAO_OCIOSA if limite == "ociosa" else timedelta(minutes=1))
        s.commit()
        assert acesso.sessao(s, dados["a"]["token"], agora) is None


@pytest.mark.parametrize("limite", ["ociosa", "maxima"])
def test_sessao_expirada_recusada_por_http(cliente_autorizacao, pastores, monkeypatch, limite):
    fabrica, dados = pastores
    agora = datetime.now(FUSO)
    monkeypatch.setattr(rotas, "agora", lambda: agora)
    with fabrica() as s:
        se = s.get(SessaoApp, dados["a"]["sessao_id"])
        se.criada_em = agora - (acesso.SESSAO_MAXIMA + timedelta(seconds=1) if limite == "maxima" else timedelta(hours=1))
        se.ultimo_uso = agora - (acesso.SESSAO_OCIOSA + timedelta(seconds=1) if limite == "ociosa" else timedelta(minutes=1))
        s.commit()
    headers = {"Authorization": "Bearer " + dados["a"]["token"]}
    assert cliente_autorizacao.get("/api/v1/eu", headers=headers).status_code == 401
    assert cliente_autorizacao.post("/api/v1/confirmar", headers=headers, json={"codigo": "000000"}).status_code == 401


def test_revogar_todas_sessoes_impede_reutilizacao(cliente_autorizacao, pastores):
    from assessor.api import usuario
    fabrica, dados = pastores
    with fabrica() as s:
        usuario.sair_de_tudo(s)
    for ator in ("a", "b"):
        headers = {"Authorization": "Bearer " + dados[ator]["token"]}
        assert cliente_autorizacao.get("/api/v1/eu", headers=headers).status_code == 401
        assert cliente_autorizacao.post("/api/v1/sair", headers=headers).status_code == 401


def test_repetir_saida_nao_encerra_sessao_alheia(cliente_autorizacao, pastores):
    fabrica, dados = pastores
    headers = {"Authorization": "Bearer " + dados["a"]["token"]}
    assert cliente_autorizacao.post("/api/v1/sair", headers=headers).status_code == 200
    assert cliente_autorizacao.post("/api/v1/sair", headers=headers).status_code == 401
    with fabrica() as s:
        assert len(s.scalars(select(SessaoApp)).all()) == 2
        assert not s.get(SessaoApp, dados["b"]["sessao_id"]).encerrada


@pytest.mark.parametrize("contexto", [None, {}, object()])
def test_contexto_ausente_ou_nao_autorizado_recusado(pastores, contexto):
    fabrica, dados = pastores
    with fabrica() as s:
        for operacao in (acesso.consultar_sessao_autorizada, acesso.encerrar_sessao_autorizada):
            with pytest.raises(AcessoNegado):
                operacao(s, contexto, dados["a"]["sessao_id"])
        assert not s.get(SessaoApp, dados["a"]["sessao_id"]).encerrada


def test_sem_token_ids_livres_nao_autenticam(cliente_autorizacao, pastores):
    _, dados = pastores
    assert cliente_autorizacao.get("/api/v1/eu", params={"usuario_id": dados["a"]["usuario_id"]},
                                    headers={"X-Usuario-Id": str(dados["a"]["usuario_id"])}).status_code == 401


def test_usuario_unico_continua_funcionando_apos_recusas(cliente_autorizacao, pastores):
    fabrica, dados = pastores
    assert cliente_autorizacao.get("/api/v1/eu", headers={"Authorization": "Bearer errado"}).status_code == 401
    with fabrica() as s:
        s.get(UsuarioApp, dados["b"]["usuario_id"]).ativo = False
        s.commit()
    headers = {"Authorization": "Bearer " + dados["a"]["token"]}
    assert cliente_autorizacao.get("/api/v1/eu", headers=headers).json()["usuario"] == "pastor_ficticio_a"
    assert cliente_autorizacao.get("/api/v1/distrito", headers=headers).status_code == 200
