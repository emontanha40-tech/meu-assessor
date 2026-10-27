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
    r = coordenar("manual transferência de membros", None, Contexto()).resposta  # curto: só os trechos, grátis
    assert r.startswith("📘 *Meu Secretário*\nTrechos do Manual sobre *transferência de membros*") and "*p. 63*" in r
    r = coordenar("o que o manual diz sobre transferência de membros", None, Contexto()).resposta  # sem IA
    assert "trechos do Manual mais próximos" in r and "*p. 63*" in r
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


class IAFalsa:
    def __init__(self):
        self.pedidos = []

    def json_chat_preciso(self, sistema, usuario):
        self.pedidos.append(usuario)
        return {"resposta": "Ninguém deve permanecer como líder se não for fiel no dízimo (p. 152).", "paginas": [152]}

    def json_chat(self, *a):
        raise AssertionError("para normas do Manual usa o modelo preciso")


def test_ia_le_os_trechos_e_responde_citando_a_pagina(indice):
    TRECHOS.append({"pagina": 152, "capitulo": "Capítulo 12 — Finanças",
                    "texto": "Os líderes devem dar o exemplo de liderança fiel ao devolverem o dízimo."})
    try:
        import json as _j
        from pathlib import Path
        caminho = Path(get_settings().dados_dir, "conhecimento", manual.ARQUIVO_INDICE)
        caminho.write_text("".join(_j.dumps(t, ensure_ascii=False) + "\n" for t in TRECHOS), encoding="utf-8")
        manual._carregar.cache_clear()
        ia = IAFalsa()
        r = coordenar("O que o manual diz sobre dízimos para quem for escolhido líder?", ia, Contexto()).resposta
        assert r.startswith("📘 *Meu Secretário*\nNinguém deve permanecer como líder")
        assert "_Fonte: Manual da Igreja 2025, p. 152._" in r
        assert "[p. 152 — Capítulo 12 — Finanças]" in ia.pedidos[0]  # a IA recebe os trechos com a página
    finally:
        TRECHOS.pop()


def test_com_o_cerebro_ligado_a_pergunta_livre_vai_para_ele(indice, monkeypatch):
    from assessor.agentes.coordenador import _comando_manual
    monkeypatch.setenv("ANTHROPIC_API_KEY", "chave-de-teste")
    get_settings.cache_clear()
    assert _comando_manual("manual grupo").intencao == "manual"  # "manual <assunto>" curto: trechos, grátis
    assert _comando_manual("bom dia, tudo bem?") is None  # sem "manual" nem "secretário": não é com ele
