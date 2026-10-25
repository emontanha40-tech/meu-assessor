"""Catálogo dos indicadores oficiais lidos do Power BI (ver docs/indicadores).

C1S1 (Boletim Estratégico): piso e teto da fórmula do 7Mount, como o próprio relatório publica —
pontos = 1000 × (valor − piso) ÷ (teto − piso), limitado entre 0 e 1000.
BIM (Integrados na Missão): os pontos aparecem no relatório, mas a faixa não é publicada.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Indicador:
    codigo: str
    nome: str
    piso: float | None = None
    teto: float | None = None


BOLETINS = {"c1s1": "Boletim Estratégico (C1S1)", "bim": "Boletim Integrados na Missão"}

CATALOGO: dict[str, tuple[Indicador, ...]] = {
    "c1s1": (
        Indicador("b_quant", "Batismos (quantidade)", 3, 10),
        Indicador("b_quali", "Batismos (qualidade)", 20, 50),
        Indicador("engajados", "Membros engajados", 20, 60),
        Indicador("lideres", "Líderes engajados", 60, 95),
        Indicador("novas_geracoes", "Novas gerações engajadas", 10, 50),
        Indicador("dizimistas", "Dizimistas mês", 20, 50),
        Indicador("ofertantes", "Ofertantes mês", 10, 40),
        Indicador("comunhao", "Comunhão", 50, 80),
        Indicador("missao", "Missão", 40, 70),
        Indicador("estudos", "Estudos bíblicos", 10, 50),
        Indicador("batizando", "Batizando", 10, 30),
        Indicador("ensinando", "Ensinando", 15, 50),
    ),
    "bim": (
        Indicador("comunhao", "Comunhão diária"),
        Indicador("dizimistas", "Dizimistas mês"),
        Indicador("ofertantes", "Ofertantes mês"),
        Indicador("instrutores", "Instrutores bíblicos"),
        Indicador("b_quali", "Batismos (qualidade)"),
        Indicador("b_quant", "Batismos (quantidade)"),
        Indicador("presenca_es", "Presença na ES"),
        Indicador("participacao_es", "Participação na ES"),
    ),
}


ROTULOS = {"c1s1": "C1S1", "bim": "Integrados"}

# Mesmo indicador nos dois boletins (conferido em set/2026: diferença só de data da foto). Na visão unificada
# aparece uma vez, com o número do boletim mais atualizado.
MESMA_DEFINICAO = frozenset({"dizimistas", "ofertantes", "b_quant"})

# Mesmo nome, conta diferente: aparecem os dois números, cada um com a sua base.
DEFINICOES = {"comunhao": {"c1s1": "de quem responde a chamada", "bim": "diária, dos batizados"}}


def indicador(boletim: str, codigo: str) -> Indicador | None:
    return next((i for i in CATALOGO.get(boletim, ()) if i.codigo == codigo), None)


def pontos(valor: float, ind: Indicador) -> int | None:
    """Pontos pela fórmula oficial (só onde piso e teto são conhecidos)."""
    if ind.piso is None or ind.teto is None:
        return None
    return round(max(0.0, min(1.0, (valor - ind.piso) / (ind.teto - ind.piso))) * 1000)
