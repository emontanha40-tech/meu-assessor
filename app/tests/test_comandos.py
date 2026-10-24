from datetime import date, datetime

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from assessor import confirmacoes
from assessor.agentes import comandos
from assessor.agentes.base import FUSO, Contexto
from assessor.agentes.coordenador import coordenar
from assessor.db import Base
from assessor.models import EnvioAniversario, Igreja, Membro, SugestaoContato
from assessor.pastoral import aniversarios

HOJE = datetime(2026, 10, 24, 10, 0, tzinfo=FUSO)


class Canal:
    def __init__(self):
        self.enviadas = []

    def enviar_texto(self, numero, texto):
        self.enviadas.append(numero)
        return "W"


class IA:
    def __init__(self, *respostas):
        self.respostas = list(respostas)
        self.sistemas = []

    def json_chat(self, sistema, usuario):
        self.sistemas.append(sistema)
        return self.respostas.pop(0)


@pytest.fixture
def s(monkeypatch):
    monkeypatch.setattr(aniversarios, "_dormir", lambda seg: None)
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine, expire_on_commit=False)() as sessao:
        ig = Igreja(nome="Uraí")
        sessao.add(ig)
        sessao.flush()
        for nome, wa in [("Alexandre Magalhães", "5543999990001"), ("Sandra Pereira", "5543999990002"),
                         ("Maria Silva", "")]:
            sessao.add(Membro(nome=nome, igreja_id=ig.id, data_nascimento=date(1980, 10, 24), wa_destino=wa,
                              celular="43911110000" if not wa else ""))
        sessao.commit()
        maria = sessao.scalar(select(Membro).where(Membro.nome == "Maria Silva"))
        sessao.add_all([SugestaoContato(membro_id=maria.id, numero="554388880001", nome_contato="Maria Silva CP",
                                        pontuacao=95),
                        SugestaoContato(membro_id=maria.id, numero="554388880002", nome_contato="Maria S.",
                                        pontuacao=60)])
        sessao.commit()
        class Verificador:  # como no sistema real: a lista é montada conferindo os números no WhatsApp
            def verificar_numeros(self, numeros):
                return {n: (n if n.startswith("55439999") else None) for n in numeros}

        aniversarios.propor(sessao, HOJE.date(), Verificador())  # 1=Alexandre, 2=Maria (escolher), 3=Sandra
        yield sessao


def ctx(s, canal=None):
    return Contexto(s=s, agora=HOJE, canal=canal)


def ordem_de(s, nome):
    m = s.scalar(select(Membro).where(Membro.nome.like(nome + "%")))
    return s.scalar(select(EnvioAniversario).where(EnvioAniversario.membro_id == m.id)).ordem


def test_normalizar_tira_vocativo_e_pontuacao():
    assert comandos.normalizar("Meu assessor, resumo!") == "resumo"
    assert comandos.normalizar("  Assessor: Aniversariantes da semana... ") == "aniversariantes da semana"
    assert comandos.normalizar("Oi assessor, status?") == "status"


def test_atalho_falado_funciona_sem_ia(s):
    r = coordenar("Meu assessor, aniversariantes!", None, ctx(s, Canal()))
    assert "Aniversariantes de hoje" in r.resposta


def test_sim_e_nao_com_jeito_de_falar():
    for frase in ["Pode mandar!", "Meu assessor, pode sim.", "manda ver", "Sim, pode mandar", "Isso mesmo"]:
        assert confirmacoes.classificar_resposta(frase) == "sim", frase
    for frase in ["Deixa pra lá.", "não, obrigado", "Agora não"]:
        assert confirmacoes.classificar_resposta(frase) == "nao", frase
    assert confirmacoes.classificar_resposta("sim, mas muda o horário") is None


def test_estado_atual_mostra_pendencias_com_numeros(s):
    estado = comandos.estado_atual(ctx(s))
    assert f"{ordem_de(s, 'Sandra')}=Sandra Pereira (proposto)" in estado
    assert f"{ordem_de(s, 'Maria')}=Maria Silva (escolher) opções: a) Maria Silva CP b) Maria S." in estado


def test_envio_por_frase_livre_pede_confirmacao_e_so_depois_envia(s):
    canal = Canal()
    n = ordem_de(s, "Sandra")
    ia = IA({"intencao": "comando", "comando": "enviar", "numeros": [n]})
    r = coordenar("pode mandar a felicitação pra Sandra", ia, ctx(s, canal))
    assert r.resposta == f"Vou enviar a felicitação pra Sandra ({n}). Confirma? Responde *sim* ou *não*."
    assert "ESTADO ATUAL" in ia.sistemas[0] and canal.enviadas == []
    assert "Enviei pra Sandra" in coordenar("pode sim", None, ctx(s, canal)).resposta
    assert canal.enviadas == ["5543999990002"]


def test_mandar_pros_dois_e_cancelar(s):
    canal = Canal()
    r = coordenar("manda pros dois aí", IA({"intencao": "comando", "comando": "enviar", "todos": True}), ctx(s, canal))
    assert "Alexandre" in r.resposta and "Sandra" in r.resposta and "Maria" not in r.resposta  # Maria espera contato
    assert coordenar("deixa pra lá", None, ctx(s, canal)).resposta == "Beleza, não fiz nada."
    assert canal.enviadas == []


def test_numero_inventado_pela_ia_nao_envia(s):
    r = coordenar("manda pro João", IA({"intencao": "comando", "comando": "enviar", "numeros": [99]}), ctx(s, Canal()))
    assert "Não tenho felicitação pendente" in r.resposta


def test_escolher_contato_falando(s):
    n = ordem_de(s, "Maria")
    ia = IA({"intencao": "comando", "comando": "usar", "numeros": [n], "letra": "A"})
    r = coordenar("o contato certo da Maria é o primeiro", ia, ctx(s, Canal()))
    assert "Maria Silva CP" in r.resposta
    assert s.scalar(select(Membro).where(Membro.nome == "Maria Silva")).wa_destino == "554388880001"


def test_pular_e_mudar_falando(s):
    a = ordem_de(s, "Alexandre")
    r = coordenar("não manda pro Alexandre", IA({"intencao": "comando", "comando": "pular", "numeros": [a]}), ctx(s))
    assert "não vou enviar pra Alexandre" in r.resposta
    sd = ordem_de(s, "Sandra")
    r = coordenar("troca o texto da Sandra", IA({"intencao": "comando", "comando": "mudar", "numeros": [sd],
                                                 "texto_novo": "Parabéns, Sandra!"}), ctx(s))
    assert "Parabéns, Sandra!" in r.resposta


def test_esclarecer_quando_nao_da_pra_saber(s):
    ia = IA({"intencao": "comando", "comando": "esclarecer", "resposta": "Pra qual das duas Marias?"})
    assert coordenar("manda pra Maria", ia, ctx(s)).resposta == "Pra qual das duas Marias?"


def test_atalho_por_frase_livre(s):
    r = coordenar("quem faz aniversário hoje mesmo?", IA({"intencao": "comando", "comando": "aniversariantes"}),
                  ctx(s, Canal()))
    assert "Aniversariantes de hoje" in r.resposta


def test_ia_que_poe_o_comando_na_intencao_tambem_funciona(s):
    r = coordenar("quem faz aniversário hoje?", IA({"intencao": "aniversariantes", "resposta": ""}), ctx(s, Canal()))
    assert "Aniversariantes de hoje" in r.resposta


def test_sem_numero_acha_pelo_nome_citado(s):
    r = coordenar("Não manda pro Alexandre não", IA({"intencao": "comando", "comando": "pular", "numeros": []}),
                  ctx(s))
    assert "não vou enviar pra Alexandre" in r.resposta


def test_usar_sem_numero_com_uma_so_pessoa_esperando_escolha(s):
    r = coordenar("é o primeiro contato", IA({"intencao": "comando", "comando": "usar", "letra": "a"}), ctx(s))
    assert "Maria Silva CP" in r.resposta


def test_ensinar_lembrar_listar_e_esquecer(s):
    ia = IA({"intencao": "ensinar", "instrucao": "Quando eu disser 'manda bala', é enviar todas as felicitações."})
    assert coordenar("aprenda: manda bala é enviar todos", ia, ctx(s)).resposta.startswith("Aprendido!")
    ia2 = IA({"intencao": "conversa", "resposta": "ok"})
    coordenar("oi", ia2, ctx(s))
    assert "1. Quando eu disser 'manda bala'" in ia2.sistemas[0]  # vai em toda conversa
    lista = coordenar("o que você aprendeu", IA({"intencao": "comando", "comando": "listar_instrucoes"}), ctx(s))
    assert "manda bala" in lista.resposta
    r = coordenar("esquece a 1", IA({"intencao": "comando", "comando": "esquecer_instrucao", "numeros": [1]}), ctx(s))
    assert "Esqueci 1" in r.resposta and comandos.instrucoes(s) == []
