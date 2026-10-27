"""Assistente da comissão de nomeações: quadro da Relação de Oficiais Padrão com os ocupantes do ACMS."""
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from assessor.agentes.base import Contexto
from assessor.agentes.coordenador import coordenar
from assessor.db import Base
from assessor.models import FidelidadeMembro, Igreja, Lider, Membro
from assessor.pastoral import nomeacoes
from assessor.relatorios import pdf


@pytest.fixture
def s():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine, expire_on_commit=False)() as sessao:
        igreja, grupo = Igreja(nome="Sertaneja", tipo="igreja"), Igreja(nome="Uraí", tipo="grupo")
        sessao.add_all([igreja, grupo])
        sessao.flush()
        cargos = [  # (igreja, pessoa, classificação, cargo no ACMS, departamento no ACMS)
            (igreja, "Paulo", "1. Frequente", "Ancião(a)", "Ancionato/Diretoria"),
            (igreja, "Pedro", "1. Frequente", "Diácono Chefe", "Diaconato"),
            (igreja, "Tiago", "2. Não frequente", "Diácono", "Diaconato"),
            (igreja, "Ana", "1. Frequente", "Secretário(a)", "Secretaria"),
            (igreja, "Ana", "1. Frequente", "Diretor", "Escola Sabatina"),
            (igreja, "Ana", "1. Frequente", "Diretor", "CHILDREN'S MINISTRIES"),
            (igreja, "Ana", "1. Frequente", "Diretor(a)", "Comunicação"),
            (igreja, "Rute", "1. Frequente", "Diretor(a) Associado(a)", "Escola Sabatina"),
            (grupo, "Sandra", "1. Frequente", "Diretor(a)", "Ancionato/Diretoria"),
            (grupo, "Loide", "1. Frequente", "Diácono", "Diaconato")]
        pessoas = {}
        for ig, nome, cls, cargo, dep in cargos:
            if nome not in pessoas:
                pessoas[nome] = Membro(nome=f"{nome} Teste", igreja_id=ig.id, e_membro=True, classificacao=cls)
                sessao.add(pessoas[nome])
                sessao.flush()
            sessao.add(Lider(membro_id=pessoas[nome].id, nome=nome, igreja_id=ig.id, cargo=cargo, departamento=dep))
        sessao.add_all([FidelidadeMembro(membro_id=pessoas["Paulo"].id, periodo="2026-09", tipo="dizimo", meses=11),
                        FidelidadeMembro(membro_id=pessoas["Pedro"].id, periodo="2026-09", tipo="dizimo", meses=2)])
        sessao.commit()
        yield sessao


def _cargo(d, depto, cargo):
    return next(c for sec in d["secoes"] for dep in sec["departamentos"] if dep["departamento"] == depto
                for c in dep["cargos"] if c["cargo"] == cargo)


def _ig(s, nome):
    return s.query(Igreja).filter_by(nome=nome).one()


def test_quadro_da_igreja_organizada(s):
    d = nomeacoes.dados_quadro(s, _ig(s, "Sertaneja"))
    assert [o["nome"] for o in _cargo(d, "Ancionato", "Anciãos / Anciãs")["ocupantes"]] == ["Paulo Teste"]
    assert [o["nome"] for o in _cargo(d, "Diaconato", "Primeiro diácono")["ocupantes"]] == ["Pedro Teste"]
    assert [o["nome"] for o in _cargo(d, "Diaconato", "Diáconos")["ocupantes"]] == ["Tiago Teste"]
    assert [o["nome"] for o in _cargo(d, "Escola Sabatina", "Diretor(a)")["ocupantes"]] == ["Ana Teste"]
    assert [o["nome"] for o in _cargo(d, "Escola Sabatina", "Diretor(a) associado(a)")["ocupantes"]] == ["Rute Teste"]
    assert [o["nome"] for o in _cargo(d, "Ministério da Criança", "Coordenador(a)")["ocupantes"]] == ["Ana Teste"]
    assert _cargo(d, "Tesouraria", "Tesoureiro(a)")["vago"] and "Tesouraria: Tesoureiro(a)" in d["vagos"]
    assert d["atencao"]["acumulo"][0]["nome"] == "Ana Teste" and len(d["atencao"]["acumulo"][0]["cargos"]) == 4
    assert d["atencao"]["nao_frequentes"] == ["Tiago Teste (Não frequente)"]
    assert not any(m["tema"] == "Grupo" for m in d["manual"])


def test_quadro_do_grupo_segue_o_manual(s):
    d = nomeacoes.dados_quadro(s, _ig(s, "Uraí"))
    cargos = {c["cargo"] for sec in d["secoes"] for dep in sec["departamentos"] for c in dep["cargos"]}
    assert "Diretor(a) do grupo" in cargos and "Assistentes do grupo" in cargos
    assert not {"Anciãos / Anciãs", "Diáconos", "Primeira diaconisa"} & cargos  # grupo: sem ordenação (p. 42)
    assert [o["nome"] for o in _cargo(d, "Ancionato", "Diretor(a) do grupo")["ocupantes"]] == ["Sandra Teste"]
    assert any(m["tema"] == "Grupo" and m["paginas"] == [42] for m in d["manual"])


def test_fidelidade_dos_lideres_e_restrita_e_so_meses(s):
    f = nomeacoes.dados_fidelidade_lideres(s, _ig(s, "Sertaneja"))
    meses = {l["nome"]: l["meses"] for l in f["lideres"]}
    assert meses["Paulo Teste"] == 11 and meses["Pedro Teste"] == 2 and meses["Ana Teste"] == 0
    assert "Pedro Teste" in f["abaixo_de_4"] and "nunca valores" in f["nota"]


def test_whatsapp_curto_e_sem_fidelidade(s):
    r = coordenar("nomeações de Sertaneja", None, Contexto(s=s)).resposta
    # curto, com espaço e organizado (regra do pastor): blocos separados por linha em branco, um item por linha
    assert r.startswith("🗳️ *Nomeações 2026 — Sertaneja*\n\n✅ ") and "cargos sem ninguém no ACMS" in r
    assert "👥 *Com muitos cargos*\n• Ana — 4" in r and ";" not in r and "meses" not in r
    assert max(len(l) for l in r.splitlines()) <= 60  # nada de linha comprida e grudada
    r = coordenar("nomeações", None, Contexto(s=s)).resposta
    assert "• Uraí: " in r and "• Sertaneja: " in r
    assert "Não achei essa igreja" in coordenar("nomeações de Marte", None, Contexto(s=s)).resposta


def test_pdf_da_relacao_preenchida(s):
    conteudo = pdf.pdf_nomeacoes(nomeacoes.dados_quadro(s, _ig(s, "Uraí")))
    assert conteudo.startswith(b"%PDF")
