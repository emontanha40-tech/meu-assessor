"""Comando `python -m assessor.indicadores.leituras`: prévia por padrão, gravação só com --gravar e envio só depois
de gravar com sucesso (--gravar --enviar).

Tudo sintético: banco SQLite em arquivo temporário (conexões separadas, então "gravado" é gravado de verdade e
"desfeito" é desfeito de verdade), canal e envio falsos. Nada acessa banco real, WhatsApp, rede ou dados pessoais.
"""
import json

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker

from assessor import db as banco
from assessor import main as aplicacao
from assessor import processamento
from assessor.db import Base
from assessor.indicadores import leituras
from assessor.models import IndicadorValor

LEITURA = {
    "periodo": "2026-10", "boletim": "bim", "origem": "Power BI BIM, leitura sintética",
    "distrito": {"geral": {"pontos": 686, "monte": "Monte Teste", "nivel": 4},
                 "indicadores": {"comunhao": {"valor": 42, "pessoas": 122, "pontos": 562},
                                 "dizimistas": {"valor": 48, "pessoas": 137, "pontos": 955}}},
    "igrejas": [{"nome": "Igreja Inexistente no Cadastro", "geral": {"nivel": 3},
                 "indicadores": {"comunhao": {"valor": 30}}}],
}
TOTAL = 5  # distrito: geral + 2 indicadores (3); igreja: geral + 1 indicador (2)


@pytest.fixture
def ambiente(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'teste.db'}")
    Base.metadata.create_all(engine)
    fabrica = sessionmaker(bind=engine, expire_on_commit=False)
    monkeypatch.setattr(banco, "SessionLocal", fabrica)
    envios = []

    def enviar_falso(s, canal, grupo, texto):
        with fabrica() as outra:  # outra conexão: prova que a gravação JÁ estava no banco quando o envio começou
            envios.append({"texto": texto, "linhas_no_banco": outra.scalar(select(func.count()).select_from(IndicadorValor))})

    monkeypatch.setattr(processamento, "enviar", enviar_falso)
    monkeypatch.setattr(aplicacao, "obter_canal", lambda: object())
    return type("Ambiente", (), {"fabrica": fabrica, "envios": envios, "pasta": tmp_path})


def _arquivo(ambiente, leitura=LEITURA, nome="leitura.json"):
    caminho = ambiente.pasta / nome
    caminho.write_text(json.dumps(leitura), encoding="utf-8")
    return str(caminho)


def _linhas(ambiente) -> int:
    with ambiente.fabrica() as s:
        return s.scalar(select(func.count()).select_from(IndicadorValor))


def _valor(ambiente, indicador="comunhao"):
    with ambiente.fabrica() as s:
        return s.scalar(select(IndicadorValor.valor).filter_by(indicador=indicador, escopo="distrito"))


# ---------------- prévia (padrão) ----------------

def test_sem_opcoes_e_so_previa_nao_grava_e_nao_envia(ambiente, capsys, monkeypatch):
    def proibido():
        raise AssertionError("a prévia não pode nem montar o canal do WhatsApp")
    monkeypatch.setattr(aplicacao, "obter_canal", proibido)
    assert leituras.main([_arquivo(ambiente)]) == 0
    saida = capsys.readouterr().out
    assert "PRÉVIA — nada foi gravado nem enviado" in saida and f"{TOTAL} números seriam gravados" in saida
    assert "comunh" in saida.lower()                             # o resumo do boletim aparece na prévia
    assert "rode de novo com --gravar" in saida
    assert _linhas(ambiente) == 0 and ambiente.envios == []
    with ambiente.fabrica() as s:
        assert leituras.ultimo_periodo(s, "bim") is None          # o lembrete continuaria pedindo a leitura


def test_previa_nao_altera_o_que_ja_estava_gravado(ambiente, capsys):
    with ambiente.fabrica() as s:
        leituras.gravar(s, {**LEITURA, "distrito": {"indicadores": {"comunhao": {"valor": 10, "pontos": 100}}},
                            "igrejas": []})
    antes = _linhas(ambiente)
    assert leituras.main([_arquivo(ambiente)]) == 0
    saida = capsys.readouterr().out
    assert "substitui 1 números já gravados" in saida
    assert _linhas(ambiente) == antes and _valor(ambiente) == 10   # nada mudou no banco
    assert ambiente.envios == []


def test_previa_avisa_igreja_sem_par_no_cadastro(ambiente, capsys):
    leituras.main([_arquivo(ambiente)])
    assert "Igreja Inexistente no Cadastro" in capsys.readouterr().out


# ---------------- gravação autorizada ----------------

def test_gravar_persiste_e_nao_envia(ambiente, capsys):
    assert leituras.main([_arquivo(ambiente), "--gravar"]) == 0
    saida = capsys.readouterr().out
    assert f"{TOTAL} números gravados" in saida and "PRÉVIA" not in saida
    assert _linhas(ambiente) == TOTAL and _valor(ambiente) == 42
    assert ambiente.envios == []
    with ambiente.fabrica() as s:
        assert leituras.ultimo_periodo(s, "bim") == "2026-10"


def test_gravar_de_novo_substitui_e_nao_duplica(ambiente, capsys):
    arquivo = _arquivo(ambiente)
    leituras.main([arquivo, "--gravar"])
    assert "nenhum número deste mês estava gravado" in capsys.readouterr().out
    novo = {**LEITURA, "distrito": {"indicadores": {"comunhao": {"valor": 50, "pontos": 600}}}, "igrejas": []}
    leituras.main([_arquivo(ambiente, novo, "novo.json"), "--gravar"])
    assert f"substitui {TOTAL} números já gravados" in capsys.readouterr().out
    assert _valor(ambiente) == 50 and _linhas(ambiente) == TOTAL   # linha trocada, nenhuma duplicada


# ---------------- envio condicionado ----------------

def test_enviar_sem_gravar_e_recusado(ambiente, capsys):
    assert leituras.main([_arquivo(ambiente), "--enviar"]) == 2
    saida = capsys.readouterr().out
    assert "--enviar só vale junto com --gravar" in saida and "Nada foi gravado nem enviado" in saida
    assert _linhas(ambiente) == 0 and ambiente.envios == []


def test_gravar_e_enviar_envia_depois_de_gravar(ambiente, capsys):
    assert leituras.main([_arquivo(ambiente), "--gravar", "--enviar"]) == 0
    assert "(enviado ao grupo)" in capsys.readouterr().out
    assert len(ambiente.envios) == 1
    assert ambiente.envios[0]["linhas_no_banco"] == TOTAL        # já estava gravado quando o envio começou
    with ambiente.fabrica() as s:
        assert ambiente.envios[0]["texto"] == leituras.resumo(s, "2026-10", "bim")   # envia o resumo gravado


# ---------------- falhas ----------------

def test_falha_na_gravacao_desfaz_tudo_e_nao_envia(ambiente, capsys):
    ruim = {**LEITURA, "distrito": {"geral": {"pontos": 1},
                                    "indicadores": {"comunhao": {"valor": 1}, "indicador_que_nao_existe": {"valor": 2}}}}
    assert leituras.main([_arquivo(ambiente, ruim), "--gravar", "--enviar"]) == 1
    saida = capsys.readouterr().out
    assert "Nada foi gravado nem enviado" in saida and "indicador desconhecido" in saida
    assert _linhas(ambiente) == 0 and ambiente.envios == []      # nem a linha válida anterior ficou


def test_falha_no_envio_mantem_o_gravado_e_avisa(ambiente, capsys, monkeypatch):
    def quebrar(s, canal, grupo, texto):
        raise RuntimeError("WhatsApp fora do ar")
    monkeypatch.setattr(processamento, "enviar", quebrar)
    assert leituras.main([_arquivo(ambiente), "--gravar", "--enviar"]) == 3
    saida = capsys.readouterr().out
    assert "Gravado, mas o envio ao grupo falhou" in saida and "WhatsApp fora do ar" in saida
    assert _linhas(ambiente) == TOTAL                             # a gravação não é desfeita


def test_arquivo_invalido_ou_uso_errado_nao_faz_nada(ambiente, capsys):
    arquivo = _arquivo(ambiente)
    assert leituras.main([arquivo, "--grava"]) == 2                  # erro de digitação não vira prévia silenciosa
    assert leituras.main([arquivo, arquivo]) == 2
    assert leituras.main([]) == 2
    assert leituras.main([str(ambiente.pasta / "nao-existe.json")]) == 1
    (ambiente.pasta / "quebrado.json").write_text("{não é json", encoding="utf-8")
    assert leituras.main([str(ambiente.pasta / "quebrado.json"), "--gravar"]) == 1
    semchave = _arquivo(ambiente, {"boletim": "bim"}, "semchave.json")
    assert leituras.main([semchave, "--gravar", "--enviar"]) == 1
    capsys.readouterr()
    assert _linhas(ambiente) == 0 and ambiente.envios == []


# ---------------- compatibilidade dos consumidores ----------------

def test_funcao_gravar_continua_gravando_como_antes(ambiente):
    """Os módulos e testes que chamam leituras.gravar() dependem do commit interno: não pode mudar."""
    with ambiente.fabrica() as s:
        assert leituras.gravar(s, LEITURA) == TOTAL
    assert _linhas(ambiente) == TOTAL                              # visível a outra conexão: houve commit
