"""Cliente mínimo da Google Sheets API v4 (REST)."""

from assessor.politica_operacional import Efeito, exigir_efeito
from collections.abc import Callable
from typing import Protocol
from urllib.parse import quote

import httpx

BASE = "https://sheets.googleapis.com/v4/spreadsheets"


class PlanilhaAPI(Protocol):
    def ler(self, planilha_id: str, intervalo: str) -> list[list]: ...

    def acrescentar_linha(self, planilha_id: str, valores: list) -> None: ...


class GoogleSheets:
    def __init__(self, token: Callable[[], str]):
        self._token = token

    def _req(self, metodo: str, caminho: str, **kw) -> dict:
        exigir_efeito(Efeito.INTEGRACAO)
        r = httpx.request(metodo, BASE + caminho, headers={"Authorization": f"Bearer {self._token()}"},
                          timeout=30, **kw)
        r.raise_for_status()
        return r.json() if r.content else {}

    def ler(self, planilha_id: str, intervalo: str) -> list[list]:
        return self._req("GET", f"/{planilha_id}/values/{quote(intervalo, safe='')}").get("values", [])

    def escrever(self, planilha_id: str, intervalo: str, linhas: list[list]) -> None:
        self._req("PUT", f"/{planilha_id}/values/{quote(intervalo, safe='')}", params={"valueInputOption": "RAW"},
                  json={"values": linhas})

    def acrescentar_linha(self, planilha_id: str, valores: list) -> None:
        # Intervalo sem nome de aba = primeira aba da planilha.
        self._req("POST", f"/{planilha_id}/values/{quote('A:H', safe='')}:append",
                  params={"valueInputOption": "RAW", "insertDataOption": "INSERT_ROWS"},
                  json={"values": [valores]})
