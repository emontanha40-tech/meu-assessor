"""Valores mensais de dízimo e oferta (🔒 máximo): cifrados, só na resposta individual, nunca para a IA."""
import json
from datetime import date
from decimal import Decimal

import pytest
from cryptography.fernet import Fernet
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from assessor.agentes.base import Contexto
from assessor.comum import MARCA_RESTRITA
from assessor.config import get_settings
from assessor.db import Base
from assessor.ia import ferramentas
from assessor.models import ContribuicaoMensal, FidelidadeMembro, Igreja, LoteImportacao, Membro
from assessor.mordomia import contribuicoes, fidelidade, fidelidade_whatsapp


@pytest.fixture
def s(monkeypatch):
    get_settings.cache_clear()
    monkeypatch.setenv("SECRET_KEY", Fernet.generate_key().decode())
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine, expire_on_commit=False)() as sessao:
        ig = Igreja(nome="Sertaneja")
        sessao.add(ig)
        sessao.flush()
        maria = Membro(nome="Maria Teste", igreja_id=ig.id, e_membro=True, classificacao="1. Frequente",
                       data_nascimento=date(1980, 5, 10), chave=fidelidade._chave("Maria Teste", date(1980, 5, 10)))
        sessao.add(maria)
        sessao.flush()
        sessao.add(FidelidadeMembro(membro_id=maria.id, periodo="2026-09", tipo="dizimo", meses=10))
        sessao.commit()
        yield sessao
    get_settings.cache_clear()


def test_le_relatorio_com_um_mes_por_linha(tmp_path):
    f = tmp_path / "mensal.csv"
    f.write_text("Nome;Data Nascimento;Mês;Valor;Fundo\nMaria Teste;10/05/1980;09/2026;150,00;Dízimo\n"
                 "Maria Teste;10/05/1980;09/2026;20,50;Oferta\nMaria Teste;10/05/1980;08/2026;1.200,00;Dízimo\n",
                 encoding="utf-8")
    linhas = contribuicoes.ler(f)
    assert [(l["periodo"], l["tipo"], l["valor"]) for l in linhas] == [
        ("2026-09", "dizimo", Decimal("150.00")), ("2026-09", "oferta", Decimal("20.50")),
        ("2026-08", "dizimo", Decimal("1200.00"))]


def test_le_relatorio_com_um_mes_por_coluna(tmp_path):
    f = tmp_path / "mensal.csv"
    f.write_text("MEMBER NAME;Data Nascimento;jan/2026;fev/2026;mar/2026\nMaria Teste;10/05/1980;100;;120,5\n",
                 encoding="utf-8")
    linhas = contribuicoes.ler(f, "oferta")
    assert [(l["periodo"], l["tipo"], l["valor"]) for l in linhas] == [
        ("2026-01", "oferta", Decimal("100.00")), ("2026-03", "oferta", Decimal("120.50"))]


def _importar(s):
    return contribuicoes.importar(s, [
        {"nome": "Maria Teste", "nascimento": "10/05/1980", "periodo": "2026-09", "tipo": "dizimo", "valor": Decimal("150")},
        {"nome": "Maria Teste", "nascimento": "10/05/1980", "periodo": "2026-09", "tipo": "dizimo", "valor": Decimal("50")},
        {"nome": "Maria Teste", "nascimento": "10/05/1980", "periodo": "2026-07", "tipo": "dizimo", "valor": Decimal("180")},
        {"nome": "Fulano Desconhecido", "nascimento": None, "periodo": "2026-09", "tipo": "dizimo",
         "valor": Decimal("10")}])


def test_grava_cifrado_soma_o_mes_e_nao_registra_valor(s):
    gravados, sem_par = _importar(s)
    assert gravados == 2 and sem_par == ["Fulano Desconhecido"]
    for reg in s.scalars(select(ContribuicaoMensal)):
        assert "200" not in reg.valor_cifrado and "180" not in reg.valor_cifrado  # nunca em texto aberto
    lote = s.scalar(select(LoteImportacao).where(LoteImportacao.fonte == "acms_contrib"))
    assert "200" not in lote.resumo and "180" not in lote.resumo


def test_resposta_individual_mes_a_mes(s):
    _importar(s)
    meses = contribuicoes.mensal(s, s.scalar(select(Membro)).id, "dizimo")
    assert len(meses) == 12 and meses[-1] == {"periodo": "2026-09", "valor": Decimal("200.00")}
    assert meses[-2]["valor"] is None and meses[-3]["valor"] == Decimal("180.00")
    r = fidelidade_whatsapp.pessoa(fidelidade.dados_pessoa(s, "Maria Teste", "dizimo"))
    assert r.startswith(f"{MARCA_RESTRITA} *Maria Teste*")
    assert "• jul/2026 — R$ 180,00\n• set/2026 — R$ 200,00" in r  # só os meses com valor
    assert "_Sem lançamento nos outros 10 meses (out/2025 a set/2026)._" in r
    assert "média" not in r.lower()  # o pastor quer mês e valor, sem média
    assert max(len(l) for l in r.splitlines()) <= 70


def test_a_ia_nunca_recebe_os_valores(s):
    _importar(s)
    r = ferramentas.executar(Contexto(s=s, permitir_restritas=True), "fidelidade_pessoa", {"nome": "Maria Teste"})
    assert "R$ 200,00" in r.para_pastor  # direto ao pastor
    assert "200" not in r.para_ia and "Maria" not in r.para_ia and json.loads(r.para_ia)["entregue"] is True


def test_valores_nao_entram_nas_listas_por_igreja(s):
    _importar(s)
    texto = json.dumps(fidelidade.dados_por_igreja(s, None, "dizimo"), default=str)
    assert "200" not in texto and "180" not in texto


def test_le_o_relatorio_anual_do_acms_com_m01_a_m12(tmp_path):
    import openpyxl
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Nome da Igreja", "Nome", "SERVER ID", "É membro", "Tipo", "Tipo de transação"]
              + [f"M{n:02d}" for n in range(1, 13)] + ["Total"])
    ws.append(["Sertaneja", "Maria Teste", None, True, 1, 0] + [0] * 10 + [100.0, 250.5] + [350.5])
    f = tmp_path / "anual.xlsx"
    wb.save(f)
    with pytest.raises(ValueError, match="Período"):
        contribuicoes.ler(f, "dizimo")  # sem o Período não dá para saber os meses
    linhas = contribuicoes.ler(f, "dizimo", "2026-10")  # M12 = Período; M11 = mês anterior
    assert [(l["periodo"], l["valor"], l["igreja"]) for l in linhas] == [
        ("2026-09", Decimal("100.00"), "Sertaneja"), ("2026-10", Decimal("250.50"), "Sertaneja")]


def test_sem_nascimento_acha_pelo_nome_e_igreja(s):
    outra = Igreja(nome="Uraí")
    s.add(outra)
    s.flush()
    s.add(Membro(nome="Maria Teste", igreja_id=outra.id, e_membro=True))  # homônima em outra igreja
    s.commit()
    gravados, sem_par = contribuicoes.importar(s, [{"nome": "Maria Teste", "nascimento": None, "igreja": "Sertaneja",
                                                    "periodo": "2026-10", "tipo": "oferta", "valor": Decimal("30")}])
    reg = s.scalar(select(ContribuicaoMensal))
    assert gravados == 1 and not sem_par and s.get(Membro, reg.membro_id).igreja_id != outra.id
