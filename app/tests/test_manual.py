"""Manual da Igreja como base de consulta: busca com página e capítulo, comando grátis e ferramenta do cérebro."""
import json

import pytest

from assessor.agentes.base import Contexto
from assessor.agentes.coordenador import coordenar
from assessor.config import get_settings
from assessor.conhecimento import manual
from assessor.ia import ferramentas

TRECHOS = [
    {"pagina": 42, "capitulo": "Capítulo 5 — Como organizar, unir e dissolver igrejas e grupos",
     "texto": "Como não há ordenação nos grupos, diáconos e diaconisas não são eleitos. A congregação vota "
              "assistentes do grupo."},
    {"pagina": 124, "capitulo": "Capítulo 10 — Eleições na igreja",
     "texto": "A comissão de nomeações é escolhida pela igreja e apresenta os nomes dos oficiais."},
    {"pagina": 63, "capitulo": "Capítulo 7 — Membros da igreja",
     "texto": "Carta de transferência: o secretário envia a carta à igreja receptora."},
]


@pytest.fixture
def indice(tmp_path, monkeypatch):
    get_settings.cache_clear()
    monkeypatch.setenv("DADOS_DIR", str(tmp_path))
    pasta = tmp_path / "conhecimento"
    pasta.mkdir()
    with open(pasta / manual.ARQUIVO_INDICE, "w", encoding="utf-8") as f:
        for t in TRECHOS:
            f.write(json.dumps(t, ensure_ascii=False) + "\n")
    manual._carregar.cache_clear()
    yield
    manual._carregar.cache_clear()
    get_settings.cache_clear()


def test_limpeza_corrige_ligadura_e_palavra_quebrada():
    assert manual._limpar('Os o"ciais e, "nalmente, a orga-\nnização') == "Os oficiais e, finalmente, a organização"


def test_busca_acha_o_trecho_certo_com_pagina(indice):
    r = manual.buscar("grupo pode ter diaconisas?", 2)
    assert r[0]["pagina"] == 42 and "Capítulo 5" in r[0]["capitulo"]
    assert manual.buscar("como funciona a comissão de nomeações")[0]["pagina"] == 124
    assert manual.buscar("xyz qwerty") == []


def test_comando_gratis_no_whatsapp(indice):
    r = coordenar("o que o manual diz sobre transferência de membros", None, Contexto()).resposta
    assert r.startswith("📖 *Manual da Igreja (2025)* — transferência de membros") and "*p. 63*" in r
    assert coordenar("manual", None, Contexto()).intencao != "manual"  # sem assunto, não é o comando


def test_ferramenta_do_cerebro(indice):
    r = ferramentas.executar(Contexto(), "manual_da_igreja", {"consulta": "diaconisas em grupo"})
    dados = json.loads(r.para_ia)
    assert not r.erro and dados["trechos"][0]["pagina"] == 42 and "edição 2025" in dados["fonte"]


def test_sem_indice_avisa(tmp_path, monkeypatch):
    get_settings.cache_clear()
    monkeypatch.setenv("DADOS_DIR", str(tmp_path))
    r = ferramentas.executar(Contexto(), "manual_da_igreja", {"consulta": "grupo"})
    assert r.erro and "não foi indexado" in r.para_ia
    get_settings.cache_clear()
