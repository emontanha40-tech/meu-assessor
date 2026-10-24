"""Provedores de IA. Trocar de provedor = nova classe com a mesma interface."""
import base64
import json
from typing import Protocol

import httpx


class ProvedorIA(Protocol):
    def json_chat(self, sistema: str, usuario: str) -> dict: ...

    def json_chat_imagens(self, sistema: str, texto: str, imagens_jpeg: list[bytes]) -> dict: ...

    def transcrever(self, audio: bytes, nome: str = "audio.ogg") -> str: ...


class OpenAIProvedor:
    URL = "https://api.openai.com/v1"

    def __init__(self, api_key: str, modelo: str, modelo_documentos: str = "gpt-4o"):
        self.modelo = modelo
        self.modelo_documentos = modelo_documentos
        self._headers = {"Authorization": f"Bearer {api_key}"}

    def json_chat_imagens(self, sistema: str, texto: str, imagens_jpeg: list[bytes]) -> dict:
        conteudo = [{"type": "text", "text": texto}] + [
            {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(img).decode(),
                                                "detail": "high"}}
            for img in imagens_jpeg]
        r = httpx.post(f"{self.URL}/chat/completions", headers=self._headers, timeout=180, json={
            "model": self.modelo_documentos,
            "temperature": 0,
            "response_format": {"type": "json_object"},
            "messages": [{"role": "system", "content": sistema}, {"role": "user", "content": conteudo}],
        })
        r.raise_for_status()
        return json.loads(r.json()["choices"][0]["message"]["content"])

    def json_chat(self, sistema: str, usuario: str) -> dict:
        r = httpx.post(f"{self.URL}/chat/completions", headers=self._headers, timeout=60, json={
            "model": self.modelo,
            "temperature": 0,  # classificar e extrair do mesmo jeito sempre; a mesma frase dá o mesmo resultado
            "response_format": {"type": "json_object"},
            "messages": [{"role": "system", "content": sistema}, {"role": "user", "content": usuario}],
        })
        r.raise_for_status()
        return json.loads(r.json()["choices"][0]["message"]["content"])

    def transcrever(self, audio: bytes, nome: str = "audio.ogg") -> str:
        r = httpx.post(f"{self.URL}/audio/transcriptions", headers=self._headers, timeout=120,
                       files={"file": (nome, audio, "audio/ogg")},
                       data={"model": "whisper-1", "language": "pt"})
        r.raise_for_status()
        return r.json().get("text", "").strip()
