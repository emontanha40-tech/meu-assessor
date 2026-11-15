"""Cliente mínimo da Google Calendar API v3 (REST)."""

from assessor.politica_operacional import Efeito, exigir_efeito
from collections.abc import Callable
from datetime import datetime
from typing import Protocol
from urllib.parse import quote

import httpx

BASE = "https://www.googleapis.com/calendar/v3"


class AgendaAPI(Protocol):
    def listar_calendarios(self) -> list[dict]: ...

    def criar_calendario(self, nome: str, fuso: str) -> dict: ...

    def listar_eventos(self, calendario_id: str, inicio: datetime, fim: datetime) -> list[dict]: ...

    def criar_evento(self, calendario_id: str, corpo: dict) -> dict: ...

    def atualizar_evento(self, calendario_id: str, evento_id: str, corpo: dict) -> dict: ...


class GoogleCalendar:
    def __init__(self, token: Callable[[], str]):
        self._token = token

    def _req(self, metodo: str, caminho: str, **kw) -> dict:
        exigir_efeito(Efeito.INTEGRACAO)
        r = httpx.request(metodo, BASE + caminho, headers={"Authorization": f"Bearer {self._token()}"},
                          timeout=30, **kw)
        r.raise_for_status()
        return r.json() if r.content else {}

    def listar_calendarios(self) -> list[dict]:
        itens, pagina = [], None
        while True:
            d = self._req("GET", "/users/me/calendarList", params={"pageToken": pagina} if pagina else None)
            itens += d.get("items", [])
            pagina = d.get("nextPageToken")
            if not pagina:
                return itens

    def criar_calendario(self, nome: str, fuso: str) -> dict:
        return self._req("POST", "/calendars", json={"summary": nome, "timeZone": fuso})

    def renomear_calendario(self, calendario_id: str, nome: str) -> dict:
        return self._req("PATCH", f"/calendars/{_quote(calendario_id)}", json={"summary": nome})

    def listar_eventos(self, calendario_id: str, inicio: datetime, fim: datetime) -> list[dict]:
        itens, pagina = [], None
        while True:
            params = {"timeMin": inicio.isoformat(), "timeMax": fim.isoformat(), "singleEvents": "true",
                      "orderBy": "startTime", "maxResults": 250}
            if pagina:
                params["pageToken"] = pagina
            d = self._req("GET", f"/calendars/{_quote(calendario_id)}/events", params=params)
            itens += d.get("items", [])
            pagina = d.get("nextPageToken")
            if not pagina:
                return itens

    def criar_evento(self, calendario_id: str, corpo: dict) -> dict:
        return self._req("POST", f"/calendars/{_quote(calendario_id)}/events", json=corpo)

    def atualizar_evento(self, calendario_id: str, evento_id: str, corpo: dict) -> dict:
        return self._req("PATCH", f"/calendars/{_quote(calendario_id)}/events/{_quote(evento_id)}", json=corpo)


def _quote(cid: str) -> str:
    return quote(cid, safe="")
