"""Comparação entre versões do PDF da ANP.

Regra do comando mestre: um evento que some na versão nova NÃO é cancelado —
apenas aparece na lista de "não encontrados" para o usuário decidir.
"""
from dataclasses import dataclass, field

from assessor.models import EventoAnp

CAMPOS = ("data_inicio", "data_fim", "hora_inicio", "hora_fim", "local")


@dataclass
class Comparacao:
    novos: list[EventoAnp] = field(default_factory=list)
    alterados: list[tuple[EventoAnp, EventoAnp, list[str]]] = field(default_factory=list)  # (novo, anterior, campos)
    iguais: list[EventoAnp] = field(default_factory=list)
    ausentes: list[EventoAnp] = field(default_factory=list)


def comparar(novos: list[EventoAnp], anteriores: list[EventoAnp]) -> Comparacao:
    """Casa eventos pelo título normalizado; entre homônimos, prefere a mesma data, depois a mais próxima."""
    res = Comparacao()
    livres = list(anteriores)
    for ev in novos:
        candidatos = [a for a in livres if a.chave == ev.chave]
        if not candidatos:
            ev.mudanca = "novo"
            res.novos.append(ev)
            continue
        par = min(candidatos, key=lambda a: abs((a.data_inicio - ev.data_inicio).days))
        livres.remove(par)
        ev.anterior_id = par.id
        diferencas = [c for c in CAMPOS if getattr(ev, c) != getattr(par, c)]
        if diferencas:
            ev.mudanca = "alterado"
            res.alterados.append((ev, par, diferencas))
        else:
            ev.mudanca = "igual"
            res.iguais.append(ev)
    res.ausentes = livres
    return res
