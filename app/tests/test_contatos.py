from datetime import date, datetime

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from assessor.agentes.base import FUSO, Contexto
from assessor.agentes.coordenador import coordenar
from assessor.db import Base
from assessor.models import EnvioAniversario, Igreja, Membro, SugestaoContato
from assessor.pastoral import aniversarios, contatos

HOJE = datetime(2026, 10, 24, 9, 0, tzinfo=FUSO)


class WhatsAppFake:
    def __init__(self, existentes: dict[str, str], agenda: list[tuple[str, str]]):
        self.existentes, self.agenda = existentes, agenda
        self.enviadas: list[tuple[str, str]] = []

    def verificar_numeros(self, numeros):
        return {n: self.existentes.get(n) for n in numeros}

    def listar_contatos(self):
        return self.agenda

    def enviar_texto(self, numero, texto):
        self.enviadas.append((numero, texto))
        return "W"


@pytest.fixture
def s(monkeypatch):
    monkeypatch.setattr(aniversarios, "_dormir", lambda seg: None)
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine, expire_on_commit=False)() as sessao:
        cp = Igreja(nome="Cornélio Procópio")
        sessao.add(cp)
        sessao.flush()
        pessoas = [
            ("Ana Lima Souza", "43999990001", ""),          # número do ACMS já ok
            ("Bruno Costa", "4399990002", ""),              # antigo, sem o 9: corrige
            ("Carla Dias Rocha", "43911110003", ""),        # número sem WhatsApp; contato salvo único
            ("Maria Silva", "43911110004", ""),             # sem WhatsApp; dois contatos parecidos
            ("Zeca Ninguém", "43911110005", ""),            # sem WhatsApp e sem contato
            ("Pedro Outro", "", "(43) 3333-0006  43999990006"),  # só nos outros telefones
        ]
        for nome, cel, outros in pessoas:
            sessao.add(Membro(nome=nome, igreja_id=cp.id, celular=cel, outros_telefones=outros,
                              data_nascimento=date(1980, 10, 24)))
        sessao.commit()
        yield sessao


def zap():
    agenda = [("554388880003", "Irmã Carla Rocha CP"), ("554388880004", "Maria Silva Igreja"),
              ("554388880044", "Maria Aparecida"), ("554377770000", "Maria Silva Santos"),
              ("554366660000", "João Qualquer")]
    existentes = {"5543999990001": "5543999990001", "5543999990002": "554399990002",
                  "5543999990006": "5543999990006"}
    existentes.update({n: n for n, _ in agenda})  # contatos salvos sempre têm WhatsApp
    return WhatsAppFake(existentes=existentes, agenda=agenda)


def test_variacoes_dos_telefones():
    assert contatos.variacoes("43999990001") == ["5543999990001", "554399990001"]
    assert contatos.variacoes("4399990002") == ["5543999990002", "554399990002"]  # acrescenta o 9 primeiro
    assert contatos.variacoes("4333330000") == ["554333330000"]  # fixo: não inventa o 9
    assert contatos.variacoes("99990002") == ["5543999990002", "554399990002"]  # sem DDD: assume 43
    assert contatos.variacoes("+55 (43) 99999-0001") == ["5543999990001", "554399990001"]
    assert contatos.variacoes("") == []


def test_pontuacao_de_nomes():
    extras = {"cornelio", "procopio", "cp"}
    assert contatos.pontuar("Carla Dias Rocha", "Irmã Carla Rocha CP", extras) == 95
    assert contatos.pontuar("Maria Silva", "Maria Silva Santos", extras) == 60
    assert contatos.pontuar("Maria Silva", "Maria", extras) == 40
    assert contatos.pontuar("Maria Silva", "João Silva", extras) == 0  # primeiro nome tem de bater


def test_previa_nao_grava(s):
    r = contatos.conferir(s, zap(), gravar=False)
    assert (r.pelo_acms, r.por_variacao, r.pelo_outro_telefone, r.por_contato, r.com_sugestoes, r.sem_nada) == \
        (1, 1, 1, 1, 1, 1)
    assert s.scalars(select(Membro.wa_destino).where(Membro.wa_destino != "")).all() == []


def test_gravar_liga_e_guarda_sugestoes_sem_apagar_o_acms(s):
    contatos.conferir(s, zap(), gravar=True)
    m = {x.nome: x for x in s.scalars(select(Membro))}
    assert (m["Ana Lima Souza"].wa_destino, m["Ana Lima Souza"].wa_fonte) == ("5543999990001", "acms")
    assert (m["Bruno Costa"].wa_destino, m["Bruno Costa"].wa_fonte) == ("554399990002", "variacao")
    assert m["Bruno Costa"].celular == "4399990002"  # ACMS intacto
    assert (m["Pedro Outro"].wa_destino, m["Pedro Outro"].wa_fonte) == ("5543999990006", "outro_tel")
    assert (m["Carla Dias Rocha"].wa_destino, m["Carla Dias Rocha"].wa_fonte) == ("554388880003", "contato")
    assert m["Maria Silva"].wa_destino == ""
    sugs = s.scalars(select(SugestaoContato).where(SugestaoContato.membro_id == m["Maria Silva"].id)
                     .order_by(SugestaoContato.pontuacao.desc())).all()
    assert [x.nome_contato for x in sugs] == ["Maria Silva Igreja", "Maria Silva Santos"]
    assert m["Zeca Ninguém"].wa_destino == ""


def test_reexecutar_nao_duplica_sugestoes(s):
    contatos.conferir(s, zap(), gravar=True)
    r = contatos.conferir(s, zap(), gravar=True)
    assert r.ja_tinham == 4
    assert len(s.scalars(select(SugestaoContato)).all()) == 2


def test_no_aniversario_mostra_opcoes_e_usar_liga_e_permite_enviar(s):
    contatos.conferir(s, zap(), gravar=True)
    canal = zap()
    lista = coordenar("aniversariantes", None, Contexto(s=s, agora=HOJE, canal=canal)).resposta
    maria = next(e for e in s.scalars(select(EnvioAniversario)) if e.status == "escolher")
    assert f"*{maria.ordem}. Maria Silva*" in lista
    assert "a) Maria Silva Igreja — (43) 98888-0004" in lista and "b) Maria Silva Santos — (43) 97777-0000" in lista
    assert f"usar {maria.ordem}a" in lista
    assert "Zeca Ninguém" in lista and "não tem WhatsApp" in lista

    r = coordenar(f"usar {maria.ordem}b", None, Contexto(s=s, agora=HOJE, canal=canal)).resposta
    assert "Maria Silva Santos" in r and f"enviar {maria.ordem}" in r
    coordenar(f"enviar {maria.ordem}", None, Contexto(s=s, agora=HOJE, canal=canal))
    assert canal.enviadas[-1][0] == "554377770000"
    assert s.scalar(select(Membro).where(Membro.nome == "Maria Silva")).wa_fonte == "escolhido"


def test_usar_nenhum(s):
    contatos.conferir(s, zap(), gravar=True)
    canal = zap()
    coordenar("aniversariantes", None, Contexto(s=s, agora=HOJE, canal=canal))
    maria = next(e for e in s.scalars(select(EnvioAniversario)) if e.status == "escolher")
    r = coordenar(f"usar {maria.ordem} nenhum", None, Contexto(s=s, agora=HOJE, canal=canal)).resposta
    assert "Melhor ligar" in r
    assert set(s.scalars(select(SugestaoContato.status))) == {"descartada"}


def test_importacao_do_acms_nao_desfaz_numero_confirmado(s, tmp_path):
    from assessor.pastoral.importar_acms import importar, ler_csv
    contatos.conferir(s, zap(), gravar=True)
    bruno = s.scalar(select(Membro).where(Membro.nome == "Bruno Costa"))
    bruno.chave = "bruno costa|1980-10-24"
    s.commit()
    csv = tmp_path / "c.csv"
    csv.write_text("igreja;nome;nascimento;celular;outros_telefones;email;whatsapp;cargos;classificacao;batismo;"
                   "sexo;estado_civil;profissao;so_oficial\nCornélio Procópio;Bruno Costa;24/10/1980;4399990002;;;;;"
                   ";;M;;;\n", encoding="utf-8")
    importar(s, ler_csv(csv), gravar=True)
    assert s.get(Membro, bruno.id).wa_destino == "554399990002"
