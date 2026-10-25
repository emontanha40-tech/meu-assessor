from datetime import date

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from assessor.db import Base
from assessor.models import FidelidadeMembro, Igreja, Membro, PresencaES
from assessor.pastoral import escola_sabatina as es

CAB = ("<tr><th>Nível/Aluno</th><th>Email</th><th>Telefone</th><th>Bat.</th><th>Tem Lição</th><th>Assinat.</th>"
       "<th>Discip.</th><th>Discip. Ativo</th><th>Est. Bib.</th><th>Am.Fé</th><th>Perc.</th></tr>")


def linha(nome, bat="Sim", licao="Sim", perc="100%", discip="Não", amigo="Não"):
    return (f"<tr><td>{nome}</td><td>x@ex.com</td><td>(43) 9999-0000</td><td>{bat}</td><td>{licao}</td><td>Não</td>"
            f"<td>{discip}</td><td>Não</td><td>Não</td><td>{amigo}</td><td>{perc}</td></tr>")


@pytest.fixture
def planilha(tmp_path):
    corpo = (CAB + linha("Ana Lima", perc="75%") + linha("Ana Lima", perc="0%")  # repetição zerada do sistema
             + linha("Bruno Lima", licao="Não", perc="50%") + linha("Bruno Lima", perc="0%")
             + linha("Carla Souza", perc="0%") + linha("Visitante Novo", bat="Não", perc="25%", amigo="Sim"))
    p = tmp_path / "presenca.xls"
    p.write_text(f"<!DOCTYPE html><html><body><table>{corpo}</table></body></html>", encoding="utf-8")
    return p


@pytest.fixture
def s():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine, expire_on_commit=False)() as sessao:
        cp = Igreja(nome="Cornélio Procópio")
        sessao.add(cp)
        sessao.flush()
        sessao.add_all([Membro(nome="Ana Lima", igreja_id=cp.id, classificacao="1. Frequente"),
                        Membro(nome="Bruno Lima", igreja_id=cp.id, classificacao="3. A transferir"),
                        Membro(nome="Carla Souza", igreja_id=cp.id, classificacao="2. Não frequente")])
        sessao.commit()
        yield sessao


def test_le_uma_linha_por_pessoa_sem_contato(planilha):
    linhas = es.ler(planilha)
    assert len(linhas) == 4
    ana = next(l for l in linhas if l["nome"] == "Ana Lima")
    assert ana["presenca"] == 75 and ana["tem_licao"] and "email" not in ana and "telefone" not in ana


def test_importa_e_liga_ao_cadastro(s, planilha):
    n, ligadas = es.importar(s, es.ler(planilha), "2026-09", "Cornélio Procópio")
    assert (n, ligadas) == (4, 3)  # o visitante não está no cadastro
    es.importar(s, es.ler(planilha), "2026-09", "Cornélio Procópio")  # reimportar não duplica
    assert len(list(s.scalars(select(PresencaES)))) == 4


def test_resumo_da_igreja(s, planilha):
    es.importar(s, es.ler(planilha), "2026-09", "Cornélio Procópio")
    r = es.resumo_igreja(s, None)
    assert r.startswith("📖 *Escola Sabatina — Cornélio Procópio* (setembro/2026, Minha ES)")
    assert "4 matriculados (3 batizados, 1 interessados)" in r
    assert "3 vieram ao menos uma vez (75%)" in r and "3/4: 1 · metade: 1 · 1/4: 1 · nenhum: 1" in r
    assert "Ninguém marcado como discipulando" in r
    assert "1 nomes do Minha ES não batem com o cadastro" in r


def test_pessoa_so_o_nome_pedido(s, planilha):
    es.importar(s, es.ler(planilha), "2026-09", "Cornélio Procópio")
    r = es.pessoa(s, "Bruno")
    assert r.startswith("🔒 *Bruno Lima*") and "*50%* dos sábados · lição: não" in r and "Ana" not in r
    assert "Achei 2 pessoas" in es.pessoa(s, "Lima")


def test_revisar_classificacao_cruza_es_e_dizimo(s, planilha):
    es.importar(s, es.ler(planilha), "2026-09", "Cornélio Procópio")
    carla = s.scalar(select(Membro).where(Membro.nome == "Carla Souza"))
    s.add(FidelidadeMembro(membro_id=carla.id, periodo="2026-09", tipo="dizimo", meses=10))
    s.commit()
    r = es.revisar_classificacao(s, None)
    assert "(2 pessoas)" in r
    assert "Bruno Lima (Cornélio Procópio) · A transferir · ES 50%" in r
    assert "Carla Souza (Cornélio Procópio) · Não frequente · dízimo 10/12" in r
    assert "Ana Lima" not in r  # já é Frequente
