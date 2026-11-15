"""Conversa recente de cada SESSÃO do app/Voice com o Meu Assessor unificado (fase 1).

O WhatsApp usa as mensagens do grupo como histórico; os outros canais usam esta memória curta, que:
 - fica SÓ em memória (nada vai ao banco nem ao log) e é separada por sessão autenticada (`SessaoApp.id`);
 - guarda no máximo as últimas trocas e vence sozinha;
 - nunca guarda dado restrito (🔒): no lugar dele fica a marca "[dado restrito]";
 - é apagada no logout e não passa de uma sessão para outra (um novo login começa do zero).
"""
from __future__ import annotations

import threading
import time

MAX_TROCAS = 6
VALIDADE_S = 30 * 60
MAX_SESSOES = 200

_lock = threading.Lock()
_conversas: dict[int, dict] = {}


def historico(sessao_id: int, agora: float | None = None) -> list[tuple[str, str]]:
    """(quem, texto) da conversa DESTA sessão, mais antiga primeiro; vazio se venceu."""
    agora = time.monotonic() if agora is None else agora
    with _lock:
        c = _conversas.get(sessao_id)
        if c is None or agora - c["ts"] > VALIDADE_S:
            _conversas.pop(sessao_id, None)
            return []
        return list(c["trocas"])


def anotar(sessao_id: int, pergunta: str, resposta: str, restrito: bool, agora: float | None = None) -> None:
    agora = time.monotonic() if agora is None else agora
    with _lock:
        c = _conversas.setdefault(sessao_id, {"ts": agora, "trocas": []})
        c["ts"] = agora
        # mesmos rótulos e limite do histórico do WhatsApp (processamento.historico_recente): o cérebro lê igual nos dois canais
        c["trocas"] += [("Pastor", pergunta[:300]), ("Assessor", "[dado restrito]" if restrito else resposta.removeprefix("🤖").strip()[:300])]
        del c["trocas"][:-2 * MAX_TROCAS]
        if len(_conversas) > MAX_SESSOES:  # sessões antigas saem primeiro
            for sid in sorted(_conversas, key=lambda k: _conversas[k]["ts"])[:len(_conversas) - MAX_SESSOES]:
                _conversas.pop(sid, None)


def encerrar(sessao_id: int) -> None:
    with _lock:
        _conversas.pop(sessao_id, None)


def limpar() -> None:
    with _lock:
        _conversas.clear()
