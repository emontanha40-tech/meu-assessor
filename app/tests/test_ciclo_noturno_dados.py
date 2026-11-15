"""Qualidade dos dados existentes, com cadastro inteiramente sintético."""
from datetime import date
from decimal import Decimal

from cryptography.fernet import Fernet
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from assessor.comum import igreja_por_nome
from assessor.config import get_settings
from assessor.db import Base
from assessor.indicadores import leituras, painel
from assessor.models import ContribuicaoMensal, Igreja, IndicadorValor, Membro, OrgUnidade
from assessor.mordomia import contribuicoes


@pytest.fixture
def cadastro(monkeypatch):
    monkeypatch.setenv("SECRET_KEY", Fernet.generate_key().decode())
    get_settings.cache_clear()
    engine = create_engine("sqlite://")
    with engine.connect() as conexao:
        conexao.exec_driver_sql("PRAGMA foreign_keys=ON")
        conexao.commit()
    Base.metadata.create_all(engine)
    try:
        with Session(engine) as s:
            yield s
    finally:
        engine.dispose()
        get_settings.cache_clear()


def test_relacao_existente_recusa_membro_com_igreja_inexistente(cadastro):
    with pytest.raises(IntegrityError):
        with cadastro.begin_nested():
            cadastro.add(Membro(nome="Pessoa Sintética Órfã", igreja_id=99999))
            cadastro.flush()
    assert cadastro.scalars(select(Membro)).all() == []


def test_ficha_sem_fonte_nao_inventa_indicadores(cadastro):
    ig = Igreja(nome="Igreja Sintética Sem Fonte")
    cadastro.add(ig)
    cadastro.commit()
    d = painel.dados_ficha_igreja(cadastro, ig, date(2026, 11, 5))
    assert d["cadastro"]["membros"] == 0
    assert d["c1s1"] is None and d["bim"] is None
    assert d["indicadores"] == []
    assert d["referencias"] == {"acms": None, "powerbi": []}


def test_zero_e_ausencia_sao_distintos_e_tem_fonte_periodo(cadastro):
    zero, ausente = Igreja(nome="Igreja Sintética Zero"), Igreja(nome="Igreja Sintética Ausente")
    cadastro.add_all([zero, ausente])
    cadastro.commit()
    leitura = {"periodo": "2026-10", "boletim": "c1s1", "origem": "Fonte Sintética, atualizado em 04/11/2026",
               "distrito": {"indicadores": {"dizimistas": {"valor": 0}}},
               "igrejas": [{"nome": zero.nome, "indicadores": {"dizimistas": {"valor": 0}}},
                           {"nome": ausente.nome, "indicadores": {"dizimistas": {"valor": None}}}]}
    leituras.gravar(cadastro, leitura)
    z = cadastro.scalar(select(IndicadorValor).where(IndicadorValor.igreja_id == zero.id))
    a = cadastro.scalar(select(IndicadorValor).where(IndicadorValor.igreja_id == ausente.id))
    assert z.valor == 0 and a.valor is None
    assert z.periodo == a.periodo == "2026-10"
    assert z.origem == a.origem == leitura["origem"]
    assert painel.dados_referencias(cadastro)["powerbi"] == [{"boletim": "c1s1", "periodo": "2026-10", "atualizado": "04/11"}]


def test_reimportacao_indicador_atualiza_sem_duplicar(cadastro):
    leitura = {"periodo": "2026-10", "boletim": "bim", "origem": "Fonte Sintética",
               "distrito": {"indicadores": {"dizimistas": {"valor": 10}}}}
    leituras.gravar(cadastro, leitura)
    leitura["distrito"]["indicadores"]["dizimistas"]["valor"] = 20
    leituras.gravar(cadastro, leitura)
    rows = cadastro.scalars(select(IndicadorValor)).all()
    assert len(rows) == 1 and rows[0].valor == 20


def test_homonimos_de_igreja_nao_sao_associados_por_palpite(cadastro):
    cadastro.add_all([Igreja(nome="Central Sintética"), Igreja(nome="Central Sintética")])
    cadastro.commit()
    assert igreja_por_nome(cadastro, "Central Sintética") is None
    leitura = {"periodo": "2026-10", "boletim": "bim", "igrejas": [
        {"nome": "Central Sintética", "indicadores": {"dizimistas": {"valor": 10}}}]}
    leituras.gravar(cadastro, leitura)
    assert cadastro.scalar(select(IndicadorValor)).igreja_id is None
    assert leituras.igrejas_sem_cadastro(cadastro, leitura) == ["Central Sintética"]


def test_soma_decimal_cifrada_e_reimportacao_sem_dobrar(cadastro):
    m = Membro(nome="Contribuinte Inteiramente Sintético")
    cadastro.add(m)
    cadastro.commit()
    linhas = [{"nome": m.nome, "nascimento": None, "periodo": "2026-10", "tipo": "dizimo", "valor": valor}
              for valor in (Decimal("0.10"), Decimal("0.20"))]
    for _ in range(2):
        assert contribuicoes.importar(cadastro, linhas) == (1, [])
    assert len(cadastro.scalars(select(ContribuicaoMensal)).all()) == 1
    janela = contribuicoes.mensal(cadastro, m.id, "dizimo", meses=2)
    assert janela == [{"periodo": "2026-09", "valor": None}, {"periodo": "2026-10", "valor": Decimal("0.30")}]
    assert cadastro.scalar(select(ContribuicaoMensal)).valor_cifrado != "0.30"


def test_caracteriza_unicidade_global_de_membro_antes_do_tenant(cadastro):
    # Limitação do esquema atual: distritos não criam fronteira de identidade.
    orgs = [OrgUnidade(tipo="distrito", nome=f"Distrito Sintético {n}") for n in (1, 2)]
    cadastro.add_all(orgs)
    cadastro.flush()
    igrejas = [Igreja(nome=f"Igreja Sintética {n}", distrito_id=o.id) for n, o in enumerate(orgs)]
    cadastro.add_all(igrejas)
    cadastro.flush()
    cadastro.add(Membro(nome="Homônimo Sintético", chave="chave-sintetica-igual", igreja_id=igrejas[0].id))
    cadastro.flush()
    with pytest.raises(IntegrityError):
        with cadastro.begin_nested():
            cadastro.add(Membro(nome="Homônimo Sintético", chave="chave-sintetica-igual", igreja_id=igrejas[1].id))
            cadastro.flush()
