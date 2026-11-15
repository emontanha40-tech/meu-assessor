"""Provedores de IA. Trocar de provedor = nova classe com a mesma interface.

Depois de cada chamada, `ao_usar` recebe só números (modelo, operação, tokens, segundos de áudio) para o
registro de custo (ia/custos.py). O conteúdo das mensagens nunca é repassado.
"""

from assessor.politica_operacional import Efeito, exigir_efeito
import base64
import json
from collections.abc import Callable
from typing import Protocol

import httpx


class ProvedorIA(Protocol):
    def json_chat(self, sistema: str, usuario: str) -> dict: ...

    def json_chat_preciso(self, sistema: str, usuario: str) -> dict:
        """O mesmo, no modelo mais preciso (normas do Manual, documentos). Quem não tiver, usa json_chat."""
        ...

    def json_chat_imagens(self, sistema: str, texto: str, imagens_jpeg: list[bytes]) -> dict: ...

    def transcrever(self, audio: bytes, nome: str = "audio.ogg") -> str: ...


class OpenAIProvedor:
    URL = "https://api.openai.com/v1"

    def __init__(self, api_key: str, modelo: str, modelo_documentos: str = "gpt-4o",
                 ao_usar: Callable[..., None] | None = None):
        self.modelo = modelo
        self.modelo_documentos = modelo_documentos
        self._headers = {"Authorization": f"Bearer {api_key}"}
        self._ao_usar = ao_usar

    def _uso(self, resposta: dict, operacao: str, modelo: str) -> None:
        if self._ao_usar is None:
            return
        u = resposta.get("usage") or {}
        self._ao_usar(modelo=resposta.get("model") or modelo, operacao=operacao,
                      tokens_entrada=int(u.get("prompt_tokens") or 0), tokens_saida=int(u.get("completion_tokens") or 0))

    def json_chat_imagens(self, sistema: str, texto: str, imagens_jpeg: list[bytes]) -> dict:
        exigir_efeito(Efeito.IA)
        conteudo = [{"type": "text", "text": texto}] + [
            {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(img).decode(),
                                                "detail": "high"}}
            for img in imagens_jpeg]
        r = httpx.post(f"{self.URL}/chat/completions", headers=self._headers, timeout=240, json={
            "model": self.modelo_documentos,
            "temperature": 0,
            "max_tokens": 8000,  # páginas de calendário anual têm muitos eventos
            "response_format": {"type": "json_object"},
            "messages": [{"role": "system", "content": sistema}, {"role": "user", "content": conteudo}],
        })
        r.raise_for_status()
        self._uso(r.json(), "imagem", self.modelo_documentos)
        escolha = r.json()["choices"][0]
        conteudo_resposta = escolha["message"].get("content")
        if not conteudo_resposta:  # recusa ou filtro: a página fica de fora, as outras seguem
            return {"_falha": escolha["message"].get("refusal") or escolha.get("finish_reason") or "sem resposta"}
        try:
            return json.loads(conteudo_resposta)
        except json.JSONDecodeError:
            return {"_falha": f"resposta incompleta ({escolha.get('finish_reason')})"}

    def json_chat(self, sistema: str, usuario: str) -> dict:
        exigir_efeito(Efeito.IA)
        r = httpx.post(f"{self.URL}/chat/completions", headers=self._headers, timeout=60, json={
            "model": self.modelo,
            "temperature": 0,  # classificar e extrair do mesmo jeito sempre; a mesma frase dá o mesmo resultado
            "response_format": {"type": "json_object"},
            "messages": [{"role": "system", "content": sistema}, {"role": "user", "content": usuario}],
        })
        r.raise_for_status()
        self._uso(r.json(), "texto", self.modelo)
        return json.loads(r.json()["choices"][0]["message"]["content"])

    def json_chat_preciso(self, sistema: str, usuario: str) -> dict:
        """Modelo dos documentos (mais preciso): respostas sobre normas do Manual, onde o detalhe importa."""
        exigir_efeito(Efeito.IA)
        r = httpx.post(f"{self.URL}/chat/completions", headers=self._headers, timeout=90, json={
            "model": self.modelo_documentos, "temperature": 0, "response_format": {"type": "json_object"},
            "messages": [{"role": "system", "content": sistema}, {"role": "user", "content": usuario}],
        })
        r.raise_for_status()
        self._uso(r.json(), "texto", self.modelo_documentos)
        return json.loads(r.json()["choices"][0]["message"]["content"])

    def transcrever(self, audio: bytes, nome: str = "audio.ogg") -> str:
        exigir_efeito(Efeito.IA)
        r = httpx.post(f"{self.URL}/audio/transcriptions", headers=self._headers, timeout=120,
                       files={"file": (nome, audio, "audio/ogg")},
                       data={"model": "whisper-1", "language": "pt", "response_format": "verbose_json"})
        r.raise_for_status()
        corpo = r.json()  # verbose_json traz a duração do áudio, que é o que a transcrição custa
        if self._ao_usar is not None:
            self._ao_usar(modelo="whisper-1", operacao="audio", segundos_audio=float(corpo.get("duration") or 0))
        return corpo.get("text", "").strip()
