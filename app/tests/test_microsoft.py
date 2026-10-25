import base64
import json
from urllib.parse import parse_qs, urlparse

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from assessor import main
from assessor.config import get_settings
from assessor.db import Base
from assessor.microsoft import oauth as ms_oauth
from assessor.models import CredencialMicrosoft


@pytest.fixture(autouse=True)
def chave(monkeypatch):
    get_settings.cache_clear()
    monkeypatch.setenv("SECRET_KEY", Fernet.generate_key().decode())
    yield
    get_settings.cache_clear()


@pytest.fixture
def fabrica():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, expire_on_commit=False)


@pytest.fixture
def cliente(fabrica):
    main.app.dependency_overrides[main.obter_sessao_factory] = lambda: fabrica
    yield TestClient(main.app)
    main.app.dependency_overrides.clear()


def id_token(email):
    corpo = base64.urlsafe_b64encode(json.dumps({"preferred_username": email}).encode()).decode().rstrip("=")
    return f"x.{corpo}.y"


def test_url_pede_so_leitura_de_email_com_pkce():
    q = parse_qs(urlparse(ms_oauth.url_autorizacao("st", "ch")).query)
    assert q["scope"] == ["offline_access User.Read Mail.Read"]
    assert q["code_challenge_method"] == ["S256"] and q["state"] == ["st"]
    assert q["redirect_uri"] == ["http://127.0.0.1:8000/microsoft/retorno"]
    assert "client_secret" not in q


def test_tokens_ficam_cifrados(fabrica):
    with fabrica() as s:
        # token longo: um texto curto ("RT") pode aparecer por acaso dentro do texto cifrado
        ms_oauth.salvar_tokens(s, {"access_token": "AT", "refresh_token": "token-de-renovacao-secreto",
                                   "expires_in": 3600, "scope": "Mail.Read", "id_token": id_token("pastor@igreja.org")})
        cred = s.scalar(select(CredencialMicrosoft))
        assert cred.conta_email == "pastor@igreja.org" and "token-de-renovacao" not in cred.refresh_token_enc
        assert ms_oauth.conectado(s) and ms_oauth.access_token(s) == "AT"


def test_retorno_com_exigencia_de_admin_explica_proximo_passo(cliente):
    r = cliente.get("/microsoft/retorno", params={"error": "access_denied",
                                                  "error_description": "AADSTS90094: admin approval required"})
    assert "Precisa de aprovação da TI" in r.text


def test_retorno_com_state_errado_nao_conecta(cliente, fabrica):
    cliente.get("/microsoft/conectar", follow_redirects=False)
    r = cliente.get("/microsoft/retorno", params={"code": "c", "state": "outro"})
    assert "Link expirado" in r.text
    with fabrica() as s:
        assert not ms_oauth.conectado(s)
