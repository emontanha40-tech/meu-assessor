from datetime import date

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from assessor.agentes.base import Contexto
from assessor.agentes.coordenador import coordenar
from assessor.db import Base
from assessor.models import FidelidadeMembro, Igreja, LogAuditoria, Membro, Mensagem
from assessor.mordomia import fidelidade
from assessor.processamento import PREFIXO_ROBO, historico_recente


def membro(nome, nasc, igreja, classe):
    return Membro(nome=nome, data_nascimento=nasc, igreja_id=igreja.id, classificacao=classe,
                  chave=f"{fidelidade.normalizar_titulo(nome)}|{nasc.isoformat()}")


@pytest.fixture
def s():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine, expire_on_commit=False)() as sessao:
        sert, ura = Igreja(nome="Sertaneja"), Igreja(nome="Uraí")
        sessao.add_all([sert, ura])
        sessao.flush()
        sessao.add_all([membro("Ana Lima", date(1980, 1, 1), sert, "1. Frequente"),
                        membro("Bruno Lima", date(1981, 2, 2), sert, "2. Não frequente"),
                        membro("Carla Souza", date(1982, 3, 3), sert, "1. Frequente"),
                        membro("Davi Rocha", date(1990, 4, 4), ura, "3. A transferir")])
        sessao.commit()
        fidelidade.importar(sessao, [
            {"igreja": "Sertaneja", "nome": "Ana Lima", "nascimento": "01/01/1980", "meses": 12},
            {"igreja": "Sertaneja", "nome": "Bruno Lima", "nascimento": "02/02/1981", "meses": 5},
            {"igreja": "Sertaneja", "nome": "Carla Souza", "nascimento": "03/03/1982", "meses": 0},
            {"igreja": "Uraí", "nome": "Davi Rocha", "nascimento": "04/04/1990", "meses": 2},
            {"igreja": "Uraí", "nome": "Fora Do Cadastro", "nascimento": "05/05/1970", "meses": 9},
        ], "2026-09")
        yield sessao


def test_importa_so_meses_e_reimportar_atualiza(s):
    assert s.scalar(select(FidelidadeMembro).join(Membro).where(Membro.nome == "Ana Lima")).meses == 12
    n, sem_par = fidelidade.importar(s, [{"igreja": "Sertaneja", "nome": "Ana Lima", "nascimento": "01/01/1980",
                                          "meses": 11}], "2026-09")
    assert (n, sem_par) == (1, [])
    assert len(list(s.scalars(select(FidelidadeMembro)))) == 4
    assert not hasattr(FidelidadeMembro, "valor")  # nunca guarda dinheiro


def test_por_igreja_e_classificacao(s):
    r = fidelidade.por_igreja(s)
    assert r.startswith("🔒 *Fidelidade no dízimo — distrito* (out/25 a set/26, ACMS)")
    assert ("⛪ *Sertaneja*: 1 recorrente · 1 sazonal · 1 não dizimista · de 3 (regulares 4+: 2, 67%)"
            in r)
    assert "   • Frequente: 1 recorrente · 1 não dizimista · de 2 (regulares 4+: 1, 50%)" in r
    assert "   • Não frequente: 1 sazonal · de 1 (regulares 4+: 1, 100%)" in r
    assert "⛪ *Uraí*: 1 pontual · de 1 (regulares 4+: 0, 0%)" in r
    assert ("*Distrito*: 1 recorrente · 1 sazonal · 1 pontual · 1 não dizimista · de 4 (regulares 4+: 2, 50%)"
            in r)
    assert "Recorrente = 8 a 12 dos 12 meses · sazonal = 4 a 7 · pontual = 1 a 3" in r


def test_categorias_do_power_bi():
    assert [fidelidade.categoria(m) for m in (12, 8, 7, 4, 3, 1, 0)] == [
        "recorrentes", "recorrentes", "sazonais", "sazonais", "pontuais", "pontuais", "nenhum"]
    assert fidelidade.contar([12, 9, 5, 2, 0, 0]) == {"recorrentes": 2, "sazonais": 1, "pontuais": 1, "nenhum": 2,
                                                      "regulares": 3, "total": 6}


def test_individual_so_do_nome_pedido(s):
    r = fidelidade.pessoa(s, "Bruno")
    assert r.startswith("🔒 *Bruno Lima* — Sertaneja · Não frequente")
    assert "💰 *Dízimo* — 5 de 12 meses · sazonal (4 a 7 meses) (out/25 a set/26)" in r
    assert "Ana" not in r and "Carla" not in r
    ambiguo = fidelidade.pessoa(s, "Lima")
    assert "Achei 2 pessoas" in ambiguo and "meses" not in ambiguo  # não mostra o dado de ninguém


def test_comando_e_auditoria_e_fora_do_historico_da_ia(s):
    respostas = iter([{"intencao": "pastoral"}, {"acao": "fidelidade_pessoa", "nome": "Davi"}])
    ia = type("IA", (), {"json_chat": lambda self, sist, u: next(respostas)})()
    r = coordenar("quantos meses o Davi dizimou?", ia, Contexto(s=s)).resposta
    assert "Davi Rocha" in r and "2 de 12 meses" in r and "pontual (1 a 3 meses)" in r
    assert s.scalar(select(LogAuditoria).where(LogAuditoria.acao == "fidelidade.pessoa")).escopo == "Davi"
    s.add_all([Mensagem(wa_id="e1", direcao="entrada", texto="quantos meses o Davi dizimou?"),
               Mensagem(wa_id="s1", direcao="saida", texto=f"{PREFIXO_ROBO} {r}"),
               Mensagem(wa_id="e2", direcao="entrada", texto="obrigado")])
    s.commit()
    hist = historico_recente(s, 10**6)
    assert ("Assessor", "[dado restrito]") in hist and not any("12 meses" in t for _, t in hist)
