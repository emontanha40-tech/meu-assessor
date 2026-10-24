"""Criptografia simétrica para segredos guardados no banco (tokens OAuth etc.)."""
from cryptography.fernet import Fernet

from assessor.config import get_settings


def _fernet() -> Fernet:
    chave = get_settings().secret_key
    if not chave:
        raise RuntimeError("SECRET_KEY não configurada no .env")
    return Fernet(chave.encode())


def cifrar(texto: str) -> str:
    return _fernet().encrypt(texto.encode()).decode()


def decifrar(token: str) -> str:
    return _fernet().decrypt(token.encode()).decode()
