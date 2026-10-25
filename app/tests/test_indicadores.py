import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from assessor.agentes.base import Contexto
from assessor.agentes.coordenador import coordenar
from assessor.db import Base
from assessor.indicadores import catalogo, leituras
from assessor.models import Igreja, IndicadorValor

LEITURA = {
    "periodo": "2026-09", "boletim": "c1s1", "origem": "Power BI, atualizado em 09/10/2026",
    "distrito": {
        "geral": {"pontos": 493, "monte": "Monte Nebo", "nivel": 2, "variacao_mes": -19, "variacao_12m": -87},
        "indicadores": {
            "dizimistas": {"valor": 48, "pessoas": 137, "crescimento": 2.7, "pontos": 962},
            "estudos": {"valor": 19, "pessoas": 55, "crescimento": -9.8, "pontos": 243, "meta": 28},
            "comunhao": {"valor": 58, "pontos": 707, "meta": 52},
            "batizando": {"valor": 5.9, "pessoas": 17},
        }},
    "igrejas": [
        {"nome": "Sertaneja", "geral": {"pontos": 509, "monte": "Monte Moriá", "nivel": 3, "variacao_mes": 21},
         "indicadores": {"comunhao": {"valor": 50, "pontos": 313}}},
        {"nome": "Vila Independência", "geral": {"pontos": 600, "monte": "Monte Carmelo", "variacao_mes": -223},
         "indicadores": {"comunhao": {"valor": 0, "pontos": 0}}},
    ],
}


@pytest.fixture
def s():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine, expire_on_commit=False)() as sessao:
        yield sessao


def test_formula_oficial_do_7mount():
    diz = catalogo.indicador("c1s1", "dizimistas")
    assert catalogo.pontos(20, diz) == 0 and catalogo.pontos(35, diz) == 500 and catalogo.pontos(60, diz) == 1000
    assert catalogo.pontos(50, catalogo.indicador("bim", "comunhao")) is None  # BIM não publica a faixa


def test_gravar_de_novo_substitui_sem_duplicar(s):
    assert leituras.gravar(s, LEITURA) == 9  # distrito: geral + 4; igrejas: 2 × (geral + comunhão)
    leituras.gravar(s, {**LEITURA, "distrito": {"indicadores": {"dizimistas": {"valor": 49, "pontos": 990}}},
                        "igrejas": []})
    assert s.scalar(select(func.count()).select_from(IndicadorValor)) == 9
    diz = s.scalar(select(IndicadorValor).filter_by(indicador="dizimistas", escopo="distrito"))
    assert (diz.valor, diz.pontos, diz.pessoas) == (49, 990, 137)  # o que não veio na segunda leitura fica


def test_indicador_fora_do_catalogo_recusa(s):
    with pytest.raises(ValueError):
        leituras.gravar(s, {"periodo": "2026-09", "boletim": "c1s1",
                            "distrito": {"indicadores": {"inventado": {"valor": 1}}}})


def test_resumo_para_o_grupo(s):
    leituras.gravar(s, LEITURA)
    r = leituras.resumo(s, "2026-09", "c1s1")
    assert r.startswith("📊 *Boletim Estratégico (C1S1) — setembro/2026*")
    assert "Distrito: *493 pontos* · Monte Nebo (nível 2) · -19 no mês · -87 em 12 meses" in r
    assert "• Estudos bíblicos: 19% (55) — 243 pts · meta 28% ⚠️" in r
    assert "• Comunhão: 58% — 707 pts · meta 52% ✅" in r
    assert "• Batizando: 5,9% (17) — ≈0 pts (pela fórmula)" in r  # sem pontos no boletim: piso 10%
    assert "Onde há mais pontos a ganhar:* Batizando (≈0), Estudos bíblicos (243), Comunhão (707)" in r
    assert r.index("Vila Independência: 600") < r.index("Sertaneja: 509")
    assert "chamada da ES não lançada): Vila Independência" in r


def test_resumo_compara_com_o_mes_anterior(s):
    leituras.gravar(s, {**LEITURA, "periodo": "2026-08", "igrejas": [],
                        "distrito": {"indicadores": {"dizimistas": {"valor": 46, "pontos": 900}}}})
    leituras.gravar(s, LEITURA)
    assert "Dizimistas mês: 48% (137) — 962 pts (+62)" in leituras.resumo(s, "2026-09", "c1s1")


def test_comando_no_whatsapp(s):
    assert "Ainda não tenho indicadores oficiais" in coordenar("7mount", None, Contexto(s=s)).resposta
    leituras.gravar(s, LEITURA)
    assert "*493 pontos*" in coordenar("meus pontos", None, Contexto(s=s)).resposta
    s.add(Igreja(nome="Sertaneja"))
    s.commit()
    respostas = iter([{"intencao": "indicadores"}, {"acao": "boletim"}])
    ia = type("IA", (), {"json_chat": lambda self, sist, u: next(respostas)})()
    assert "*493 pontos*" in coordenar("como ficou o boletim?", ia, Contexto(s=s)).resposta
