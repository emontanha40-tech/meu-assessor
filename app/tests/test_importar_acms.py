from datetime import date

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from assessor.db import Base
from assessor.models import Igreja, Lider, Membro
from assessor.pastoral.importar_acms import importar, ler_csv, separar_cargo, texto_totais

CAB = "igreja;nome;nascimento;celular;outros_telefones;email;whatsapp;cargos;classificacao;batismo;sexo;estado_civil;profissao;so_oficial"
LINHAS = [
    "Igreja Alfa;Ana Teste;01/02/1980;43999990001;;ANA@EXEMPLO.COM;https://wa.me/5543999990001;"
    '"Ancião(a) - Ancionato/Diretoria; Diretor(a) - ASA (ASA); Professor(a) - Escola Sabatina (Igreja Beta)";'
    "1. Frequente;10/10/1995;F;Casado;Professora;",
    "Igreja Beta;Bruno Exemplo;15/06/1990;;4333330000;;;;2. Não frequente;;M;Solteiro;;",
    "Distrito;Carla Secretária;20/12/1985;43999990003;;;https://wa.me/5543999990003;"
    "DISTRICT SECRETARY - Secretaria (Igreja Alfa);;;F;Casado;Secretária;sim",
]


def escrever(tmp_path, linhas, nome="contatos.csv"):
    p = tmp_path / nome
    p.write_text("﻿" + "\n".join([CAB, *linhas]) + "\n", encoding="utf-8")
    return p


@pytest.fixture
def s():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine, expire_on_commit=False)() as sessao:
        yield sessao


def contar(s, modelo):
    return s.scalar(select(func.count()).select_from(modelo))


def test_separar_cargo_reconhece_so_igrejas_conhecidas():
    igrejas = {"Igreja Alfa", "Igreja Beta"}
    assert separar_cargo("Ancião(a) - Ancionato/Diretoria", "Igreja Alfa", igrejas) == \
        separar_cargo("Ancião(a) - Ancionato/Diretoria", "Igreja Alfa", igrejas)
    c = separar_cargo("Professor(a) - Escola Sabatina (Igreja Beta)", "Igreja Alfa", igrejas)
    assert (c.cargo, c.departamento, c.igreja) == ("Professor(a)", "Escola Sabatina", "Igreja Beta")
    asa = separar_cargo("Diretor(a) - ASA (ASA)", "Igreja Alfa", igrejas)
    assert (asa.departamento, asa.igreja) == ("ASA (ASA)", "Igreja Alfa")


def test_leitura_do_csv(tmp_path):
    pessoas = ler_csv(escrever(tmp_path, LINHAS))
    ana, bruno, carla = pessoas
    assert ana.nascimento == date(1980, 2, 1) and ana.batismo == date(1995, 10, 10)
    assert ana.email == "ana@exemplo.com" and len(ana.cargos) == 3 and ana.e_membro
    assert bruno.batismo is None and bruno.celular == "" and bruno.cargos == []
    assert not carla.e_membro and carla.cargos[0].igreja == "Igreja Alfa"


def test_previa_nao_grava_nada(s, tmp_path):
    r = importar(s, ler_csv(escrever(tmp_path, LINHAS)), gravar=False)
    assert (r.novos, r.cargos, r.sem_celular, r.gravado) == (3, 4, 1, False)
    assert r.igrejas_novas == ["Igreja Alfa", "Igreja Beta"]
    assert contar(s, Membro) == contar(s, Lider) == contar(s, Igreja) == 0
    assert texto_totais(r).startswith("PRÉVIA (nada foi gravado)")


def test_gravar_e_reimportar_nao_duplica(s, tmp_path):
    pessoas = ler_csv(escrever(tmp_path, LINHAS))
    r = importar(s, pessoas, gravar=True)
    assert r.gravado and contar(s, Membro) == 3 and contar(s, Lider) == 4 and contar(s, Igreja) == 2
    carla = s.scalar(select(Membro).where(Membro.nome == "Carla Secretária"))
    assert carla.igreja_id is None and not carla.e_membro
    prof = s.scalar(select(Lider).where(Lider.cargo == "Professor(a)"))
    assert s.get(Igreja, prof.igreja_id).nome == "Igreja Beta"  # cargo em outra igreja

    r2 = importar(s, ler_csv(escrever(tmp_path, LINHAS)), gravar=True)
    assert (r2.novos, r2.atualizados, r2.iguais, r2.pessoas_com_cargos_alterados) == (0, 0, 3, 0)
    assert contar(s, Membro) == 3 and contar(s, Lider) == 4 and contar(s, Igreja) == 2


def test_reimportacao_atualiza_campos_e_cargos_e_nao_apaga_ausentes(s, tmp_path):
    importar(s, ler_csv(escrever(tmp_path, LINHAS)), gravar=True)
    s.add(Lider(membro_id=s.scalar(select(Membro.id).where(Membro.nome == "Ana Teste")), nome="Ana Teste",
                cargo="Conselheira", origem="manual"))
    s.commit()
    nova_ana = LINHAS[0].replace("43999990001", "43988887777").replace(
        "; Diretor(a) - ASA (ASA)", "")
    r = importar(s, ler_csv(escrever(tmp_path, [nova_ana, LINHAS[1]], "v2.csv")), gravar=True)
    assert (r.atualizados, r.iguais, r.pessoas_com_cargos_alterados) == (1, 1, 1)
    assert r.campos_alterados == {"celular": 1, "whatsapp": 1}
    assert r.ausentes == ["Carla Secretária"]
    assert contar(s, Membro) == 3  # Carla continua no banco
    ana_id = s.scalar(select(Membro.id).where(Membro.nome == "Ana Teste"))
    cargos = sorted(s.scalars(select(Lider.cargo).where(Lider.membro_id == ana_id)))
    assert cargos == ["Ancião(a)", "Conselheira", "Professor(a)"]  # ASA saiu; manual ficou
