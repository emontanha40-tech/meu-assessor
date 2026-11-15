"""OAuth 2.0 do Google (cliente "App para computador", redirect em loopback, PKCE).

Escopos: calendar (calendários do assessor e eventos), spreadsheets (linha na planilha
"Meu Assessor" a cada registro) e email (identificar a conta conectada).
"""

from assessor.politica_operacional import Efeito, exigir_efeito
import base64
import hashlib
import json
import secrets
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.parse import urlencode

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from assessor.config import get_settings
from assessor.models import CredencialGoogle
from assessor.seguranca import cifrar, decifrar

ESCOPO_PLANILHAS = "https://www.googleapis.com/auth/spreadsheets"
ESCOPOS = ["openid", "email", "https://www.googleapis.com/auth/calendar", ESCOPO_PLANILHAS]
AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"


def cliente() -> tuple[str, str]:
    exigir_efeito(Efeito.OAUTH)
    caminho = Path(get_settings().google_client_file)
    if not caminho.exists():
        raise FileNotFoundError(f"Credencial OAuth não encontrada em {caminho}")
    dados = json.loads(caminho.read_text(encoding="utf-8"))
    c = dados.get("installed") or dados.get("web") or {}
    return c["client_id"], c["client_secret"]


def novo_pkce() -> tuple[str, str]:
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    return verifier, challenge


def url_autorizacao(state: str, challenge: str) -> str:
    exigir_efeito(Efeito.OAUTH)
    client_id, _ = cliente()
    return AUTH_URL + "?" + urlencode({
        "client_id": client_id,
        "redirect_uri": get_settings().google_redirect_uri,
        "response_type": "code",
        "scope": " ".join(ESCOPOS),
        "access_type": "offline",
        "prompt": "consent",  # garante refresh_token
        "state": state,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
    })


def trocar_codigo(codigo: str, verifier: str) -> dict:
    exigir_efeito(Efeito.OAUTH)
    client_id, client_secret = cliente()
    r = httpx.post(TOKEN_URL, timeout=30, data={
        "code": codigo, "client_id": client_id, "client_secret": client_secret,
        "redirect_uri": get_settings().google_redirect_uri, "grant_type": "authorization_code",
        "code_verifier": verifier,
    })
    r.raise_for_status()
    return r.json()


def _email_do_id_token(id_token: str) -> str:
    try:
        payload = id_token.split(".")[1]
        payload += "=" * (-len(payload) % 4)
        return json.loads(base64.urlsafe_b64decode(payload)).get("email", "")
    except (IndexError, ValueError):
        return ""


def salvar_tokens(s: Session, tokens: dict) -> CredencialGoogle:
    exigir_efeito(Efeito.OAUTH)
    cred = s.scalar(select(CredencialGoogle)) or CredencialGoogle()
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
    cred = s.scalar(select(CredencialGoogle))
    return bool(cred and cred.refresh_token_enc)


def tem_escopo(s: Session, escopo: str) -> bool:
    cred = s.scalar(select(CredencialGoogle))
    return bool(cred and escopo in (cred.escopos or "").split())


def access_token(s: Session) -> str:
    """Devolve um access token válido, renovando com o refresh token quando preciso."""
    exigir_efeito(Efeito.OAUTH)
    cred = s.scalar(select(CredencialGoogle))
    if not cred or not cred.refresh_token_enc:
        raise RuntimeError("Google não conectado")
    expira = cred.expira_em if cred.expira_em.tzinfo else cred.expira_em.replace(tzinfo=UTC)
    if expira > datetime.now(UTC):
        return decifrar(cred.access_token_enc)
    client_id, client_secret = cliente()
    r = httpx.post(TOKEN_URL, timeout=30, data={
        "client_id": client_id, "client_secret": client_secret,
        "refresh_token": decifrar(cred.refresh_token_enc), "grant_type": "refresh_token",
    })
    r.raise_for_status()
    return decifrar(salvar_tokens(s, r.json()).access_token_enc)
