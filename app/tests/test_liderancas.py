"""Liderança em linguagem livre (texto e áudio): só o grupo pedido, ou todos quando pedir a liderança."""
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from assessor.agentes.base import Contexto
from assessor.agentes.coordenador import coordenar
from assessor.db import Base
from assessor.models import Igreja, Lider, Membro, Preferencia
from assessor.pastoral import liderancas


def cats(texto):
    p = liderancas.interpretar(texto)
    return None if p is None else ("todos" if p["todos"] else sorted(c.codigo for c in p["categorias"]))


@pytest.mark.parametrize("texto,esperado", [
    ("Quem são anciãos na igreja central de Cornélio Procópio", ["anciaos"]),
    ("Meu senhor, quem são os anciãos da central?", ["anciaos"]),
    ("ancião de Uraí", ["anciaos"]),
    ("me passa os ansiãos de sertaneja", ["anciaos"]),  # áudio transcrito com erro
    ("primeiro ancião", ["anciaos"]),
    ("quem são as anciãs", ["anciaos"]),
    ("diáconos de Santa Mariana", ["diaconos"]),
    ("diaconisas da central", ["diaconisas"]),
    ("diáconos e diaconisas", ["diaconisas", "diaconos"]),
    ("anciãos e diáconos de Uraí", ["anciaos", "diaconos"]),
    ("quem é o tesoureiro de Congonhas", ["tesoureiros"]),
    ("secretária da igreja de Nova Fátima", ["secretarios"]),
    ("professores da escola sabatina", ["professores"]),
    ("diretor da escola sabatina", ["professores"]),
    ("diretor de jovens de Sertaneja", ["jovens"]),
    ("quem lidera os desbravadores", ["desbravadores"]),
    ("líder do ministério da mulher", ["mulheres"]),
    ("diretor de música", ["musica"]),
    ("quem são os líderes de Uraí", "todos"),
    ("liderança da central", "todos"),
    ("oficiais de Sertaneja", "todos"),
])
def test_entende_o_grupo_pedido(texto, esperado):
    assert cats(texto) == esperado


@pytest.mark.parametrize("texto", [
    "aniversário do ancião João",          # assunto: aniversário
    "fidelidade dos anciãos",              # assunto: fidelidade (dado restrito)
    "líderes engajados de Sertaneja",      # indicador do Power BI
    "presença na escola sabatina",         # Escola Sabatina, não liderança
    "como está a família Silva",           # família sem papel de liderança
    "marca reunião com os anciãos quinta",  # agenda
    "quantos membros em Uraí",
])
def test_nao_confunde_outros_assuntos(texto):
    assert cats(texto) is None


def test_so_o_diretor_quando_pede_diretor():
    assert liderancas.interpretar("diretor de jovens")["so_diretor"] is True
    assert liderancas.interpretar("jovens adventistas de Uraí")["so_diretor"] is False
    assert liderancas.interpretar("diretor associado de jovens")["so_diretor"] is False


@pytest.fixture
def s():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine, expire_on_commit=False)() as sessao:
        cp, ura = Igreja(nome="Cornélio Procópio"), Igreja(nome="Uraí")
        sessao.add_all([cp, ura])
        sessao.flush()
        ana = Membro(nome="Ana Teste", igreja_id=cp.id, e_membro=True)
        bia = Membro(nome="Bia Teste", igreja_id=ura.id, e_membro=True)
        caio = Membro(nome="Caio Teste", igreja_id=cp.id, e_membro=True)
        sessao.add_all([ana, bia, caio])
        sessao.flush()
        sessao.add_all([
            Lider(membro_id=ana.id, nome=ana.nome, igreja_id=cp.id, cargo="Ancião(a)",
                  departamento="Ancionato/Diretoria"),
            Lider(membro_id=bia.id, nome=bia.nome, igreja_id=ura.id, cargo="Diretor(a)",
                  departamento="Ancionato/Diretoria"),
            Lider(membro_id=caio.id, nome=caio.nome, igreja_id=cp.id, cargo="Diácono", departamento="Diaconato"),
            Preferencia(chave="apelido_igreja:central", valor="Cornélio Procópio", origem="pastor")])
        sessao.commit()
        yield sessao


class SemIA:
    def json_chat(self, *a):
        raise AssertionError("liderança é respondida sem a IA")


def test_responde_so_o_grupo_e_entende_a_central_sem_ia(s):
    ctx = Contexto(s=s)
    r = coordenar("Quem são anciãos na igreja central de Cornélio Procópio", SemIA(), ctx).resposta
    assert r.startswith("*Anciãos — Cornélio Procópio* (1 pessoa)") and "Ana Teste" in r and "Caio" not in r
    r = coordenar("quem são os anciãos da central?", SemIA(), ctx).resposta
    assert r.startswith("*Anciãos — Cornélio Procópio*")
    r = coordenar("anciãos de Uraí", SemIA(), ctx).resposta  # ancião cadastrado como "Diretor(a)" do Ancionato
    assert r.startswith("*Anciãos — Uraí* (1 pessoa)") and "Bia Teste" in r
    r = coordenar("liderança da central", SemIA(), ctx).resposta
    assert r.startswith("*Líderes e oficiais — Cornélio Procópio* (2 pessoas)")
    r = coordenar("anciãos e diáconos", SemIA(), ctx).resposta
    assert r.startswith("*Anciãos e Diáconos — distrito* (3 pessoas)")


def test_ia_que_escolhe_lideranca_inteira_e_corrigida(s):
    class IAErrada:  # escolhe "oficiais" (todos) mesmo com a frase citando um grupo
        def json_chat(self, sistema, usuario):
            return {"intencao": "pastoral"} if "intencao" in sistema else {"acao": "oficiais"}
    from assessor.agentes import membros
    r = membros.responder("quero ver os anciãos", Contexto(s=s), IAErrada())
    assert r.resposta.startswith("*Anciãos")


def test_professores_e_diretor_da_escola_sabatina(s):
    cp = s.query(Igreja).filter_by(nome="Cornélio Procópio").one()
    for nome, cargo in (("Duda Teste", "Professor(a)"), ("Edu Teste", "Diretor")):
        m = Membro(nome=nome, igreja_id=cp.id, e_membro=True)
        s.add(m)
        s.flush()
        s.add(Lider(membro_id=m.id, nome=nome, igreja_id=cp.id, cargo=cargo, departamento="Escola Sabatina"))
    s.commit()
    r = coordenar("professores da escola sabatina da central", SemIA(), Contexto(s=s)).resposta
    assert r.startswith("*Professores da Escola Sabatina — Cornélio Procópio* (1 pessoa)") and "Duda" in r
    r = coordenar("diretor da escola sabatina da central", SemIA(), Contexto(s=s)).resposta
    assert r.startswith("*Direção — Escola Sabatina — Cornélio Procópio* (1 pessoa)") and "Edu" in r
