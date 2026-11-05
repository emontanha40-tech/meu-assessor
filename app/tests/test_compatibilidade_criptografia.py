"""Compatibilidade de dados cifrados na atualização de ambiente, sem qualquer dado real."""
import base64

from assessor.config import get_settings
from assessor.seguranca import decifrar


def test_le_token_ficticio_gerado_com_cryptography_44(monkeypatch):
    # Vetor sintético gerado em cryptography 44.0.0. A chave determinística é pública e só serve a este teste.
    token = ("gAAAAABlU_EAm9nrwYx45knYbYByWksB2_HPDqW7Nuuag5YCNL70FZjm8Om3GVytNmCesTBT0pV4uJ9FyfB5VWDM_"
             "doD9ZkC5ieV095qkm8TjeDpLZ6o0Qg=")
    monkeypatch.setenv("SECRET_KEY", base64.urlsafe_b64encode(bytes(range(32))).decode())
    get_settings.cache_clear()
    try:
        assert decifrar(token) == "CONTEUDO_FICTICIO_LEGADO"
    finally:
        get_settings.cache_clear()
