"""OAuth 2.0 da Microsoft 365 da igreja (cliente público, redirect em loopback, PKCE, sem segredo).

Escopos mínimos: Mail.Read (ler os e-mails das assinaturas do Power BI), User.Read (identificar a conta) e
offline_access (renovar sem pedir login de novo). Quem decide se o usuário pode autorizar é a organização:
se ela exigir aprovação do administrador, a própria tela da Microsoft oferece o pedido.
"""

from assessor.politica_operacional import Efeito, exigir_efeito
import base64
import json
from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from assessor.config import get_settings
from assessor.models import CredencialMicrosoft
from assessor.seguranca import cifrar, decifrar

ESCOPOS = ["offline_access", "User.Read", "Mail.Read"]
BASE = "https://login.microsoftonline.com/organizations/oauth2/v2.0"
AUTH_URL = f"{BASE}/authorize"
TOKEN_URL = f"{BASE}/token"


def url_autorizacao(state: str, challenge: str) -> str:
    exigir_efeito(Efeito.OAUTH)
    cfg = get_settings()
    return AUTH_URL + "?" + urlencode({
        "client_id": cfg.microsoft_client_id,
        "redirect_uri": cfg.microsoft_redirect_uri,
        "response_type": "code",
        "response_mode": "query",
        "scope": " ".join(ESCOPOS),
        "prompt": "select_account",
        "state": state,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
    })


def trocar_codigo(codigo: str, verifier: str) -> dict:
    exigir_efeito(Efeito.OAUTH)
    cfg = get_settings()
    r = httpx.post(TOKEN_URL, timeout=30, data={
        "client_id": cfg.microsoft_client_id, "code": codigo, "redirect_uri": cfg.microsoft_redirect_uri,
        "grant_type": "authorization_code", "code_verifier": verifier, "scope": " ".join(ESCOPOS),
    })
    r.raise_for_status()
    return r.json()


def _email_do_id_token(id_token: str) -> str:
    try:
        payload = id_token.split(".")[1]
        payload += "=" * (-len(payload) % 4)
        dados = json.loads(base64.urlsafe_b64decode(payload))
        return dados.get("preferred_username") or dados.get("email", "")
    except (IndexError, ValueError):
        return ""


def salvar_tokens(s: Session, tokens: dict) -> CredencialMicrosoft:
    exigir_efeito(Efeito.OAUTH)
    cred = s.scalar(select(CredencialMicrosoft)) or CredencialMicrosoft()
    if tokens.get("refresh_token"):
        cred.refresh_token_enc = cifrar(tokens["refresh_token"])
    cred.access_token_enc = cifrar(tokens["access_token"])
    cred.expira_em = datetime.now(UTC) + timedelta(seconds=int(tokens.get("expires_in", 3600)) - 60)
    cred.escopos = tokens.get("scope", "")
    if tokens.get("id_token"):
        cred.conta_email = _email_do_id_token(tokens["id_token"]) or cred.conta_email
    s.add(cred)
    s.commit()
    return cred


def conectado(s: Session) -> bool:
    cred = s.scalar(select(CredencialMicrosoft))
    return bool(cred and cred.refresh_token_enc)


def access_token(s: Session) -> str:
    """Devolve um access token válido, renovando com o refresh token quando preciso."""
    exigir_efeito(Efeito.OAUTH)
    cred = s.scalar(select(CredencialMicrosoft))
    if not cred or not cred.refresh_token_enc:
        raise RuntimeError("Microsoft 365 não conectado")
    expira = cred.expira_em if cred.expira_em.tzinfo else cred.expira_em.replace(tzinfo=UTC)
    if expira > datetime.now(UTC):
        return decifrar(cred.access_token_enc)
    cfg = get_settings()
    r = httpx.post(TOKEN_URL, timeout=30, data={
        "client_id": cfg.microsoft_client_id, "grant_type": "refresh_token", "scope": " ".join(ESCOPOS),
        "refresh_token": decifrar(cred.refresh_token_enc),
    })
    r.raise_for_status()
    return decifrar(salvar_tokens(s, r.json()).access_token_enc)
