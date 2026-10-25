import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from assessor import comum
from assessor.anp.extracao import normalizar_titulo
from assessor.db import Base
from assessor.models import Igreja, Membro


@pytest.fixture
def s():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine, expire_on_commit=False)() as sessao:
        cp = Igreja(nome="Cornélio Procópio")
        sessao.add_all([cp, Igreja(nome="Uraí")])
        sessao.flush()
        sessao.add_all([Membro(nome="Joaquim da Silva", igreja_id=cp.id), Membro(nome="Joana Lima", igreja_id=cp.id)])
        sessao.commit()
        yield sessao


def test_meses():
    assert comum.mes_extenso("2026-09") == "setembro/2026"
    assert comum.mes_curto("2026-03") == "mar/2026"


def test_porcentagem():
    assert [comum.pct(v) for v in (45.7, 66.0, 0, 3.75, None)] == ["45,7%", "66%", "0%", "3,8%", "—"]


def test_normalizar_e_o_mesmo_da_agenda():
    assert comum.normalizar("Cornélio  Procópio!") == "cornelio procopio" == normalizar_titulo("Cornélio  Procópio!")


def test_igreja_por_nome(s):
    assert comum.igreja_por_nome(s, "cornelio procopio").nome == "Cornélio Procópio"
    assert comum.igreja_por_nome(s, "URAI").nome == "Uraí"
    assert comum.igreja_por_nome(s, "Londrina") is None and comum.igreja_por_nome(s, "") is None


def test_buscar_por_nome(s):
    assert [m.nome for m in comum.buscar_por_nome(s, "Joa")] == ["Joana Lima", "Joaquim da Silva"]
    assert [m.nome for m in comum.buscar_por_nome(s, "joaquim da silva")] == ["Joaquim da Silva"]
    assert comum.buscar_por_nome(s, "de") == []


def test_igreja_de_nome_repetido_nao_adivinha(s):
    s.add(Igreja(nome="Uraí"))
    s.commit()
    assert comum.igreja_por_nome(s, "Uraí") is None
