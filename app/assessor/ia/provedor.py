"""Provedores de IA. Trocar de provedor = nova classe com a mesma interface."""
import json
from typing import Protocol

import httpx


class ProvedorIA(Protocol):
    def json_chat(self, sistema: str, usuario: str) -> dict: ...

    def transcrever(self, audio: bytes, nome: str = "audio.ogg") -> str: ...


class OpenAIProvedor:
    URL = "https://api.openai.com/v1"

    def __init__(self, api_key: str, modelo: str):
        self.modelo = modelo
        self._headers = {"Authorization": f"Bearer {api_key}"}

    def json_chat(self, sistema: str, usuario: str) -> dict:
        r = httpx.post(f"{self.URL}/chat/completions", headers=self._headers, timeout=60, json={
            "model": self.modelo,
            "temperature": 0.2,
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
