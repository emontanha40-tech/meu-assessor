"""Meu Secretário (especialista no Manual): melhor IA disponível, só o Manual, páginas conferidas."""
import json
from types import SimpleNamespace as NS

import pytest

from assessor.config import get_settings
from assessor.conhecimento import manual, secretario
from assessor.ia import cerebro

TRECHOS = [
    {"pagina": 82, "capitulo": "Capítulo 9 — Organizações e oficiais da igreja local",
     "texto": "Período do mandato. O mandato dos oficiais da igreja será de um ano, exceto quando a igreja votar "
              "eleições a cada dois anos."},
    {"pagina": 42, "capitulo": "Capítulo 5 — Como organizar, unir e dissolver igrejas e grupos",
     "texto": "Como não há ordenação nos grupos, diáconos e diaconisas não são eleitos."},
]


@pytest.fixture
def indice(tmp_path, monkeypatch):
    get_settings.cache_clear()
    monkeypatch.setenv("DADOS_DIR", str(tmp_path))
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    (tmp_path / "conhecimento").mkdir()
    (tmp_path / "conhecimento" / manual.ARQUIVO_INDICE).write_text(
        "".join(json.dumps(t, ensure_ascii=False) + "\n" for t in TRECHOS), encoding="utf-8")
    manual._carregar.cache_clear()
    yield
    manual._carregar.cache_clear()
    cerebro.fabrica_cliente = None
    get_settings.cache_clear()


class OpenAIFalsa:
    def __init__(self, resposta):
        self.resposta, self.buscas = resposta, []

    def json_chat(self, sistema, usuario):  # reformula a pergunta nos termos do Manual
        self.buscas.append(usuario)
        return {"buscas": ["mandato dos oficiais"]}

    def json_chat_preciso(self, sistema, usuario):
        assert "SOMENTE com base nos trechos" in sistema and "[p. 82" in usuario
        return {"resposta": self.resposta}


def test_paginas_citadas_e_conferencia():
    assert secretario._paginas_citadas("um ano (p. 82); grupos (p. 42) e (pp. 124-125)") == [42, 82, 124, 125]
    assert secretario.conferir("um ano (p. 82) e (p. 999)", TRECHOS) == ["999"]


def test_responde_com_o_modelo_preciso_citando_a_pagina(indice):
    ia = OpenAIFalsa("O mandato do ancião é de *um ano*, ou dois se a igreja votar (p. 82).")
    d = secretario.responder("por quantos anos o ancião é eleito?", ia)
    assert d["motor"] == "openai" and d["paginas"] == [82] and not d["aviso"]
    assert d["trechos"][0]["pagina"] == 82 and "exceto quando" in d["trechos"][0]["pagina_completa"]
    texto = secretario.texto_whatsapp(d)
    assert texto.startswith("📘 *Meu Secretário*\nO mandato") and texto.endswith("_Fonte: Manual da Igreja 2025, p. 82._")


def test_pagina_inventada_gera_aviso(indice):
    d = secretario.responder("mandato do ancião", OpenAIFalsa("Um ano (p. 82); ver também (p. 300)."))
    assert "300" in d["aviso"] and "Confira" in d["aviso"]


def test_usa_o_claude_quando_ha_chave_e_ele_pode_buscar_de_novo(indice, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "chave-de-teste")
    get_settings.cache_clear()
    pedidos = []
    respostas = [NS(content=[NS(type="tool_use", name="buscar_no_manual", input={"consulta": "grupo diaconisas"},
                                id="b1")], stop_reason="tool_use", usage=NS(input_tokens=10, output_tokens=5)),
                 NS(content=[NS(type="text", text="Em grupo, diaconisas não são eleitas (p. 42).")],
                    stop_reason="end_turn", usage=NS(input_tokens=10, output_tokens=5))]

    def criar(**kw):
        pedidos.append(kw)
        return respostas.pop(0)

    cerebro.fabrica_cliente = lambda chave: NS(beta=NS(messages=NS(create=criar)))
    d = secretario.responder("o mandato dos oficiais", None)
    assert d["motor"] == "claude-opus-5-5" and d["paginas"] == [42] and not d["aviso"]
    assert pedidos[0]["output_config"] == {"effort": "high"} and pedidos[0]["fallbacks"] == "default"
    assert "diáconos e diaconisas não são eleitos" in pedidos[1]["messages"][-1]["content"][0]["content"]


def test_claude_falhou_cai_para_a_openai(indice, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "chave-de-teste")
    get_settings.cache_clear()

    def quebra(**kw):
        raise RuntimeError("fora do ar")

    cerebro.fabrica_cliente = lambda chave: NS(beta=NS(messages=NS(create=quebra)))
    d = secretario.responder("mandato", OpenAIFalsa("Um ano (p. 82)."))
    assert d["motor"] == "openai" and d["paginas"] == [82]


def test_sem_manual_avisa(tmp_path, monkeypatch):
    get_settings.cache_clear()
    monkeypatch.setenv("DADOS_DIR", str(tmp_path))
    assert "ainda não foi preparado" in secretario.responder("qualquer coisa")["resposta"]
    get_settings.cache_clear()
