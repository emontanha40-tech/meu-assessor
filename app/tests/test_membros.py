from datetime import date, datetime

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from assessor.agentes import membros
from assessor.agentes.base import FUSO, Contexto
from assessor.agentes.coordenador import coordenar
from assessor.db import Base
from assessor.models import Igreja, Lider, Membro

HOJE = datetime(2026, 10, 24, 10, 0, tzinfo=FUSO)


class IA:
    """1ª chamada: coordenador → pastoral; 2ª: pedido estruturado. Guarda o prompt recebido."""

    def __init__(self, pedido: dict):
        self.respostas = [{"intencao": "pastoral"}, pedido]
        self.sistemas: list[str] = []

    def json_chat(self, sistema, usuario):
        self.sistemas.append(sistema)
        return self.respostas.pop(0)


@pytest.fixture
def s():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine, expire_on_commit=False)() as sessao:
        alfa, beta = Igreja(nome="Sertaneja"), Igreja(nome="Uraí")
        sessao.add_all([alfa, beta])
        sessao.flush()
        pessoas = {
            "keila": Membro(nome="Keila Fernandes Dos Anjos", igreja_id=beta.id, data_nascimento=date(1997, 10, 26),
                            wa_destino="5543999990001", email="keila@ex.com", classificacao="1. Frequente", sexo="F",
                            data_batismo=date(2010, 5, 1)),
            "joao": Membro(nome="João Pereira", igreja_id=alfa.id, data_nascimento=date(1960, 11, 3),
                           celular="4333330000", classificacao="1. Frequente", sexo="M"),
            "joana": Membro(nome="Joana Pereira", igreja_id=alfa.id, data_nascimento=date(1970, 11, 20),
                            classificacao="5. A resgatar", sexo="F"),
            "sec": Membro(nome="Carla Secretária", igreja_id=None, data_nascimento=date(1985, 1, 1),
                          e_membro=False, classificacao=""),
        }
        sessao.add_all(pessoas.values())
        sessao.flush()
        sessao.add_all([
            Lider(membro_id=pessoas["joao"].id, nome="João Pereira", igreja_id=alfa.id, cargo="Ancião(a)",
                  departamento="Ancionato/Diretoria"),
            Lider(membro_id=pessoas["keila"].id, nome="Keila", igreja_id=beta.id, cargo="Diretor(a)",
                  departamento="Sociedade de Jovens Adventistas"),
            Lider(membro_id=pessoas["keila"].id, nome="Keila", igreja_id=alfa.id, cargo="Professor(a)",
                  departamento="Escola Sabatina"),
        ])
        sessao.commit()
        yield sessao


def perguntar(s, texto, pedido):
    ia = IA(pedido)
    return coordenar(texto, ia, Contexto(s=s, agora=HOJE)).resposta, ia


def test_prompt_traz_listas_reais_do_banco(s):
    _, ia = perguntar(s, "quantos membros em Sertaneja", {"acao": "outro"})  # liderança nem chega à IA
    p = ia.sistemas[1]
    assert '"Sertaneja"' in p and '"Ancião(a)"' in p and '"Sociedade de Jovens Adventistas"' in p
    assert '"5. A resgatar"' in p


def test_ficha_da_pessoa(s):
    r, _ = perguntar(s, "telefone da Keila", {"acao": "pessoa", "nome": "Keila"})
    assert r.startswith("*Keila Fernandes Dos Anjos* — Uraí")
    assert "Nascimento: 26/10/1997 (28 anos)" in r
    assert "WhatsApp: (43) 99999-0001 — wa.me/5543999990001" in r
    assert "Diretor(a) – Sociedade de Jovens Adventistas" in r and "Professor(a) – Escola Sabatina (Sertaneja)" in r
    assert "Frequente · batismo 01/05/2010" in r


def test_pessoa_sem_whatsapp_mostra_telefone_do_acms(s):
    r, _ = perguntar(s, "telefone do João Pereira", {"acao": "pessoa", "nome": "João Pereira"})
    assert "Telefone no ACMS: 4333330000 (sem WhatsApp confirmado)" in r


def test_nome_ambiguo_pergunta_qual(s):
    r, _ = perguntar(s, "telefone do Pereira", {"acao": "pessoa", "nome": "Pereira"})
    assert "Achei 2 pessoas" in r and "João Pereira (Sertaneja)" in r and "De qual" in r


def test_prefixo_de_nome_e_sem_acento(s):
    assert [m.nome for m in membros.buscar_por_nome(s, "joao per")] == ["João Pereira"]
    assert membros.buscar_por_nome(s, "Zé Ninguém") == []


def test_cargo_com_e_sem_igreja(s):
    r, _ = perguntar(s, "anciãos de Sertaneja", {"acao": "cargo", "cargos": ["Ancião(a)"], "igreja": "Sertaneja"})
    assert r.startswith("*Anciãos — Sertaneja* (1 pessoa)")  # reconhecido direto, sem IA
    assert "*Ancionato/Diretoria*\n• João Pereira — Ancião(a) · sem WhatsApp" in r  # por departamento
    r, _ = perguntar(s, "diretor de jovens", {"acao": "cargo", "cargos": ["Diretor(a)", "Diretor"],
                                              "departamentos": ["Sociedade de Jovens Adventistas"]})
    assert r.startswith("*Direção — Jovens — distrito* (1 pessoa)")  # só o diretor, sem associados
    assert "*Sociedade de Jovens Adventistas*\n• Keila Fernandes Dos Anjos (Uraí) — Diretor(a) · (43) 99999-0001" in r


def test_lideres_e_oficiais_agrupa_por_pessoa(s):
    r, _ = perguntar(s, "quem são os líderes oficiais de Sertaneja", {"acao": "oficiais", "igreja": "Sertaneja"})
    assert r.startswith("*Líderes e oficiais — Sertaneja* (2 pessoas)")
    # cargo em outra igreja: aparece com a igreja da pessoa, no departamento certo
    assert "*Escola Sabatina*\n• Keila Fernandes Dos Anjos (Uraí) — Professor(a) · (43) 99999-0001" in r
    r, _ = perguntar(s, "liderança do distrito", {"acao": "oficiais"})
    assert r.startswith("*Líderes e oficiais — distrito* (2 pessoas)")
    # por categoria: quem tem cargos em dois departamentos aparece em cada um, com o cargo daquele departamento
    assert "*Escola Sabatina*\n• Keila Fernandes Dos Anjos (Uraí) — Professor(a)" in r
    assert "*Sociedade de Jovens Adventistas*\n• Keila Fernandes Dos Anjos (Uraí) — Diretor(a)" in r
    assert r.index("*Ancionato/Diretoria*") < r.index("*Escola Sabatina*") < r.index("*Sociedade de Jovens")


def test_muitos_cargos_viram_lideres_e_oficiais_no_titulo(s):
    cargos = ["Ancião(a)", "Diretor(a)", "Professor(a)"]
    deptos = ["Ancionato/Diretoria", "Escola Sabatina"]
    r, _ = perguntar(s, "líderes", {"acao": "cargo", "cargos": cargos, "departamentos": deptos})
    assert r.startswith("*Líderes e oficiais — distrito*")


def test_telefone_legivel_devolve_o_9():
    from assessor.pastoral.aniversarios import _telefone_legivel
    assert _telefone_legivel("554396244905") == "(43) 99624-4905"  # celular guardado sem o 9
    assert _telefone_legivel("5543999990001") == "(43) 99999-0001"
    assert _telefone_legivel("554333330000") == "(43) 3333-0000"  # fixo continua igual


def test_valores_inventados_pela_ia_sao_ignorados(s):
    r, _ = perguntar(s, "bispos", {"acao": "cargo", "cargos": ["Bispo"]})
    assert "Não reconheci esse cargo" in r
    r, _ = perguntar(s, "membros de Londrina", {"acao": "contar", "igreja": "Londrina"})
    assert "Não achei a igreja \"Londrina\"" in r and "Sertaneja, Uraí" in r


def test_contar_e_listar(s):
    r, _ = perguntar(s, "quantos membros tem Sertaneja", {"acao": "contar", "igreja": "Sertaneja"})
    assert r.startswith("*2* membros em Sertaneja.") and "• Frequente: 1" in r and "• A resgatar: 1" in r
    r, _ = perguntar(s, "quantos frequentes no distrito", {"acao": "contar", "classificacao": "1. Frequente"})
    assert r.startswith("*2* membros frequentes no distrito.\n\n📅 _Fontes: ACMS")  # secretária não conta
    r, _ = perguntar(s, "quem está a resgatar", {"acao": "listar", "classificacao": "5. A resgatar"})
    assert "*1 membros a resgatar no distrito*" in r and "• Joana Pereira (Sertaneja)" in r


def test_aniversariantes_do_mes(s):
    r, _ = perguntar(s, "aniversariantes de novembro", {"acao": "aniversarios", "mes": 11})
    assert "*Aniversariantes de novembro* (2)" in r
    assert "• 03/11 — João Pereira (faz 66, Sertaneja)" in r and "• 20/11 — Joana Pereira (faz 56" in r


def test_visao_das_igrejas(s):
    r, _ = perguntar(s, "como estão as igrejas", {"acao": "igrejas"})
    assert "👥 *3 membros* (ACMS): 2 frequentes · 1 a resgatar" in r  # agora cruza com o Power BI
    assert "• Sertaneja: 2 · 50% · sem C1S1 · — · —" in r and "• Uraí: 1 · 100% · sem C1S1 · — · —" in r
