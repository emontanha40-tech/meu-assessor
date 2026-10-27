"""Alertas (etapa G): calculados dos dados que já existem, por igreja, ligáveis pelo grupo e no resumo da manhã."""
from datetime import datetime

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from assessor import alertas, alertas_whatsapp, automacoes
from assessor.agentes import resumo
from assessor.agentes.base import FUSO, Contexto
from assessor.agentes.coordenador import coordenar
from assessor.db import Base
from assessor.indicadores import leituras
from assessor.models import Igreja, Membro

AGORA = datetime(2026, 10, 26, 7, 0, tzinfo=FUSO)


@pytest.fixture
def s():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine, expire_on_commit=False)() as sessao:
        sert, urai = Igreja(nome="Sertaneja"), Igreja(nome="Uraí")
        sessao.add_all([sert, urai])
        sessao.flush()
        for n in range(4):
            sessao.add(Membro(nome=f"Pessoa S{n}", igreja_id=sert.id, classificacao="1. Frequente", e_membro=True))
        for n in range(2):
            sessao.add(Membro(nome=f"Pessoa U{n}", igreja_id=urai.id, classificacao="1. Frequente", e_membro=True))
        sessao.commit()
        leituras.gravar(sessao, {"periodo": "2026-08", "boletim": "c1s1", "origem": "teste",
                                 "distrito": {"indicadores": {"engajados": {"valor": 50}}},
                                 "igrejas": [{"nome": "Sertaneja", "indicadores": {"comunhao": {"valor": 40}}}]})
        leituras.gravar(sessao, {
            "periodo": "2026-09", "boletim": "c1s1", "origem": "teste",
            "distrito": {"geral": {"pontos": 480, "variacao_mes": -20},
                         "indicadores": {"engajados": {"valor": 45, "meta": 56}}},
            "igrejas": [{"nome": "Sertaneja", "geral": {"pontos": 500, "variacao_mes": 10},
                         "indicadores": {"engajados": {"valor": 60, "pessoas": 2}, "comunhao": {"valor": 30}}},
                        {"nome": "Uraí", "indicadores": {"engajados": {"valor": 20, "pessoas": 2},
                                                         "comunhao": {"valor": 0}}}]})
        yield sessao


def por_tipo(d):
    out = {}
    for a in d["alertas"]:
        out.setdefault(a["tipo"], []).append(a)
    return out


def test_cada_tipo_aparece_por_igreja_com_a_fonte(s):
    automacoes.pausar(s, "copia_banco", "teste")
    t = por_tipo(alertas.dados_alertas(s, AGORA))
    assert "pausada" in t["automacao"][0]["texto"] and t["automacao"][0]["escopo"] == "sistema"
    assert [a["texto"] for a in t["leitura"]] == [
        "Boletim Integrados na Missão de setembro/2026 ainda não foi lido (costuma sair por volta do dia 16). "
        "Quando quiser, lemos juntos."]  # o C1S1 de setembro já foi lido
    metas = {a["igreja"]: a["texto"] for a in t["meta"]}
    assert "Membros engajados 45% (meta 56%)" in metas[None]
    assert "Uraí" in metas and "Membros engajados 20% (meta 56%)" in metas["Uraí"] and "Sertaneja" not in metas
    quedas = {a["igreja"]: a["texto"] for a in t["queda"]}
    assert quedas[None].startswith("C1S1 caiu 20 pontos no mês (480 pts)")
    assert "de 40% para 30%" in quedas["Sertaneja"]
    assert [a["igreja"] for a in t["chamada_es"]] == ["Uraí"]
    assert [(a["igreja"], a["texto"][:24]) for a in t["dizimo"]] == [("Sertaneja", "2 dos 4 frequentes ainda")]


def test_alertas_de_uma_igreja_so_trazem_ela(s):
    sert = s.query(Igreja).filter_by(nome="Sertaneja").one()
    d = alertas.dados_alertas(s, AGORA, sert)
    assert d["alertas"] and {a["igreja"] for a in d["alertas"]} == {"Sertaneja"}
    assert not any(a["escopo"] == "sistema" for a in d["alertas"])


def test_falha_que_ja_deu_certo_depois_nao_alerta(s):
    from assessor.models import ExecucaoAutomacao
    s.add_all([ExecucaoAutomacao(codigo="copia_banco", chave="2026-10-26", origem="agendador", status="falha",
                                 inicio=datetime(2026, 10, 26, 6, 40), tentativa=1),
               ExecucaoAutomacao(codigo="copia_banco", chave="2026-10-26", origem="agendador", status="sucesso",
                                 inicio=datetime(2026, 10, 26, 6, 50), tentativa=2)])
    s.commit()
    assert "automacao" not in por_tipo(alertas.dados_alertas(s, AGORA))


class SemIA:
    def json_chat(self, *a):
        raise AssertionError("alertas são respondidos sem a IA")


def test_ligar_e_desligar_pelo_grupo(s):
    ctx = Contexto(s=s, agora=AGORA)
    r = coordenar("desligar alerta de queda", SemIA(), ctx).resposta
    assert r.startswith("🔕 Desliguei o alerta de queda no mês")
    assert "queda" not in por_tipo(alertas.dados_alertas(s, AGORA))
    assert "Desligados: queda no mês" in coordenar("alertas", SemIA(), ctx).resposta
    coordenar("desligar os alertas de meta e dízimo", SemIA(), ctx)
    assert alertas.ligados(s) == {"automacao", "leitura", "chamada_es"}
    assert coordenar("ligar todos os alertas", SemIA(), ctx).resposta.startswith("🔔 Liguei")
    assert alertas.ligados(s) == {t.codigo for t in alertas.TIPOS}
    assert "Qual alerta?" in coordenar("desligar alerta de pizza", SemIA(), ctx).resposta


def test_whatsapp_curto_uma_linha_por_tipo(s):
    ctx = Contexto(s=s, agora=AGORA)
    r = coordenar("alertas de Uraí", SemIA(), ctx).resposta
    assert r.startswith("*⚠️ Alertas — Uraí*") and "Sertaneja" not in r
    assert "📋 Chamada da ES não lançada: Uraí" in r and "Detalhes no app" in r
    r = coordenar("quais os alertas?", SemIA(), ctx).resposta
    assert r.startswith("*⚠️ Alertas — distrito*")
    assert "🎯 Abaixo da meta: distrito e Uraí" in r and "📉 Queda no mês: distrito e Sertaneja" in r
    assert "Pessoa" not in r and "meta 56%" not in r  # números e nomes ficam no app
    assert "Não achei essa igreja" in coordenar("alertas de Marte", SemIA(), ctx).resposta


def test_muitas_igrejas_viram_contagem():
    from assessor.alertas_whatsapp import _onde
    itens = [{"curto": n, "escopo": "igreja"} for n in ("A", "B", "C", "D")]
    assert _onde(itens) == "4 igrejas"
    assert _onde([{"curto": "distrito", "escopo": "distrito"}] + itens) == "distrito e 4 igrejas"
    assert _onde(itens[:2]) == "A e B"


def test_bloco_no_resumo_da_manha(s):
    automacoes.pausar(s, "copia_banco", "teste")
    bloco = alertas_whatsapp.bloco_resumo(alertas.dados_alertas(s, AGORA))
    assert bloco.startswith("*⚠️ Alertas*") and bloco.endswith("_Detalhes no app._")
    assert "🛠️ Falha de automação: Conferência da cópia do banco pausada (*retomar automação copia*)" in bloco
    assert "📥 Leitura atrasada: Integrados de setembro/2026 não lido" in bloco
    texto = resumo.texto_resumo(Contexto(s=s, agora=AGORA))
    assert texto.startswith("Bom dia") and "*⚠️ Alertas*" in texto
    alertas.mudar(s, [t.codigo for t in alertas.TIPOS], ligar=False)
    assert alertas_whatsapp.bloco_resumo(alertas.dados_alertas(s, AGORA)) == ""
