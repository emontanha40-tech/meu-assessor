"""Novos na fé: quem foi batizado nos últimos 12 meses, por igreja, com fonte e lacunas.

Só dados fictícios (igrejas Alfa/Beta/Gama e nomes inventados). Nada acessa o ACMS nem gravação real.
"""
import json
from datetime import date, datetime

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from assessor.agentes.base import FUSO, Contexto
from assessor.db import Base
from assessor.ia import ferramentas
from assessor.indicadores import painel
from assessor.models import Igreja, LoteImportacao, Membro
from assessor.pastoral import novos_na_fe, novos_na_fe_whatsapp

HOJE = datetime(2026, 11, 16, 9, 0, tzinfo=FUSO)
DIA = HOJE.date()


def _membro(s, nome, igreja, batismo, e_membro=True, classificacao=""):
    s.add(Membro(nome=nome, igreja_id=igreja.id if igreja else None, data_batismo=batismo, e_membro=e_membro,
                 classificacao=classificacao, chave=f"{nome.lower()}|", celular="43999990000",
                 email="fulano@exemplo.invalid"))


@pytest.fixture
def s():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine, expire_on_commit=False)() as sessao:
        alfa, beta, gama = Igreja(nome="Igreja Alfa"), Igreja(nome="Igreja Beta"), Igreja(nome="Igreja Gama")
        sessao.add_all([alfa, beta, gama])
        sessao.flush()
        # Classificações com os valores EXATOS que o ACMS traz (mesmo formato dos demais testes do projeto).
        _membro(sessao, "Ana Nova", alfa, date(2026, 10, 20), classificacao="1. Frequente")
        _membro(sessao, "Bento Recente", alfa, date(2026, 3, 1), classificacao="5. A resgatar")
        _membro(sessao, "Caio Limite", alfa, date(2025, 11, 16), classificacao="1. Frequente")  # 12 meses: conta
        _membro(sessao, "Dora Antiga", alfa, date(2025, 11, 15), classificacao="2. Não frequente")  # um dia antes
        _membro(sessao, "Eli Sem Data", alfa, None, classificacao="1. Frequente")
        _membro(sessao, "Fabi Futuro", alfa, date(2026, 12, 1), classificacao="1. Frequente")  # data no futuro
        _membro(sessao, "Gil Só Oficial", alfa, date(2026, 5, 5), e_membro=False, classificacao="5. A resgatar")
        _membro(sessao, "Hugo Beta", beta, date(2026, 6, 10), classificacao="2. Não frequente")
        _membro(sessao, "Iara Beta", beta, date(2019, 1, 1), classificacao="1. Frequente")
        _membro(sessao, "Joel Distrito", None, date(2026, 8, 8))        # vínculo distrital, não é de igreja
        sessao.add(LoteImportacao(fonte="acms", referencia=date(2026, 11, 2), arquivo="contatos-acms.csv"))
        sessao.commit()
        yield sessao


def _id(s, nome):
    return s.query(Igreja).filter_by(nome=nome).one().id


# ---------------- janela ----------------

def test_inicio_da_janela_cobre_fim_de_mes_e_bissexto():
    assert novos_na_fe.inicio_da_janela(date(2026, 11, 16), 12) == date(2025, 11, 16)
    assert novos_na_fe.inicio_da_janela(date(2026, 3, 31), 1) == date(2026, 2, 28)
    assert novos_na_fe.inicio_da_janela(date(2028, 2, 29), 12) == date(2027, 2, 28)
    assert novos_na_fe.inicio_da_janela(date(2026, 1, 15), 2) == date(2025, 11, 15)


def test_janela_invalida_e_recusada(s):
    for meses in (0, -3, 61):
        with pytest.raises(ValueError):
            novos_na_fe.dados_novos_na_fe(s, DIA, None, meses)


# ---------------- dados por igreja ----------------

def test_uma_igreja_lista_so_quem_foi_batizado_na_janela(s):
    d = novos_na_fe.dados_novos_na_fe(s, DIA, _id(s, "Igreja Alfa"))
    assert d["igreja"] == "Igreja Alfa" and d["total"] == 3 and len(d["por_igreja"]) == 1
    assert [p["nome"] for p in d["por_igreja"][0]["pessoas"]] == ["Ana Nova", "Bento Recente", "Caio Limite"]
    assert d["por_igreja"][0]["pessoas"][0]["data_batismo"] == "2026-10-20"
    assert d["janela"] == {"inicio": "2025-11-16", "fim": "2026-11-16", "meses": 12}
    assert d["fonte"] == {"sistema": "ACMS", "campo": "Data de Batismo", "cadastro_importado_em": "2026-11-02"}


def test_distrito_tem_uma_linha_por_igreja_e_o_total(s):
    d = novos_na_fe.dados_novos_na_fe(s, DIA)
    assert d["igreja"] is None and d["total"] == 4
    assert {ln["nome"]: ln["total"] for ln in d["por_igreja"]} == {"Igreja Alfa": 3, "Igreja Beta": 1, "Igreja Gama": 0}


def test_lacunas_dizem_o_que_o_numero_nao_cobre(s):
    lacunas = novos_na_fe.dados_novos_na_fe(s, DIA)["lacunas"]
    assert "sem membros importados do ACMS: Igreja Gama" in lacunas
    assert "Igreja Alfa: 1 membro(s) sem Data de Batismo no cadastro" in lacunas
    assert "Igreja Alfa: 1 Data(s) de Batismo no futuro (ignoradas)" in lacunas
    assert not any("Beta" in x for x in lacunas)


def test_janela_menor_muda_o_resultado(s):
    d = novos_na_fe.dados_novos_na_fe(s, DIA, _id(s, "Igreja Alfa"), meses=1)
    assert [p["nome"] for p in d["por_igreja"][0]["pessoas"]] == ["Ana Nova"]


def test_resposta_nao_expoe_contato_nem_chave(s):
    texto = json.dumps(novos_na_fe.dados_novos_na_fe(s, DIA), ensure_ascii=False)
    assert "43999990000" not in texto and "exemplo.invalid" not in texto and "|" not in texto


def test_sem_importacao_a_fonte_diz_que_nao_ha_data(s):
    s.query(LoteImportacao).delete()
    assert novos_na_fe.dados_novos_na_fe(s, DIA)["fonte"]["cadastro_importado_em"] is None
    assert "sem importação registrada" in novos_na_fe_whatsapp.novos_na_fe(novos_na_fe.dados_novos_na_fe(s, DIA))


# ---------------- ficha da igreja e visão do distrito ----------------

def test_entra_na_ficha_e_numa_coluna_do_distrito(s):
    alfa = s.get(Igreja, _id(s, "Igreja Alfa"))
    assert painel.dados_ficha_igreja(s, alfa, DIA)["novos_na_fe"] == {
        "total": 3, "meses": 12, "sem_data_batismo": 1,
        "por_classificacao": [{"classificacao": "1. Frequente", "total": 2},
                              {"classificacao": "5. A resgatar", "total": 1}]}
    colunas = {i["nome"]: i["novos_na_fe"] for i in painel.dados_distrito(s, DIA)["igrejas"]}
    assert colunas == {"Igreja Alfa": 3, "Igreja Beta": 1, "Igreja Gama": 0}


# ---------------- texto do WhatsApp ----------------

def test_texto_de_uma_igreja_e_curto_e_com_marcadores(s):
    t = novos_na_fe_whatsapp.novos_na_fe(novos_na_fe.dados_novos_na_fe(s, DIA, _id(s, "Igreja Alfa")))
    assert t.startswith("🌱 *Novos na fé — Igreja Alfa* (3 nos últimos 12 meses)")
    assert "• 20/10/2026 — Ana Nova" in t and "• 16/11/2025 — Caio Limite" in t
    assert "Dora Antiga" not in t and "Gil Só Oficial" not in t
    assert "Fonte: Data de Batismo no ACMS, cadastro de 02/11/2026." in t
    assert "⚠️ 2 aviso(s)" in t
    assert len(t.splitlines()) <= 15
    assert ";" not in t


def test_texto_do_distrito_tem_uma_linha_por_igreja(s):
    t = novos_na_fe_whatsapp.novos_na_fe(novos_na_fe.dados_novos_na_fe(s, DIA))
    assert "🌱 *Novos na fé no distrito* (4 nos últimos 12 meses)" in t
    assert "• Igreja Alfa — 3" in t and "• Igreja Beta — 1" in t and "• Igreja Gama — 0" in t
    assert "Ana Nova" not in t  # nomes só por igreja
    assert len(t.splitlines()) <= 15


def test_texto_sem_novos_e_igreja_sem_cadastro(s):
    nenhum = novos_na_fe_whatsapp.novos_na_fe(novos_na_fe.dados_novos_na_fe(s, DIA, _id(s, "Igreja Beta"), meses=1))
    assert nenhum.startswith("Nenhum novo na fé em Igreja Beta no último mês.")
    sem_cadastro = novos_na_fe_whatsapp.novos_na_fe(novos_na_fe.dados_novos_na_fe(s, DIA, _id(s, "Igreja Gama")))
    assert "Não tenho membros de Igreja Gama" in sem_cadastro


def test_lista_grande_vira_resumo_com_aviso_do_app(s):
    alfa = s.get(Igreja, _id(s, "Igreja Alfa"))
    for n in range(12):
        _membro(s, f"Pessoa Teste {n:02d}", alfa, date(2026, 9, 1), classificacao="1. Frequente")
    s.commit()
    t = novos_na_fe_whatsapp.novos_na_fe(novos_na_fe.dados_novos_na_fe(s, DIA, alfa.id))
    assert "(15 nos últimos 12 meses)" in t and "… e mais 10. 📱 lista completa no app" in t
    assert "• 1. Frequente — 14" in t  # a divisão por classificação continua inteira
    assert len(t.splitlines()) <= 15


# ---------------- ferramenta do cérebro ----------------

def _usar(s, entrada):
    r = ferramentas.executar(Contexto(s=s, agora=HOJE), "novos_na_fe", entrada)
    return r.erro, json.loads(r.para_ia)


def test_ferramenta_responde_por_igreja_citada(s):
    erro, d = _usar(s, {"igreja": "Igreja Alfa"})
    assert not erro and d["total"] == 3 and d["igreja"] == "Igreja Alfa"


def test_ferramenta_sem_igreja_responde_o_distrito(s):
    erro, d = _usar(s, {})
    assert not erro and d["igreja"] is None and len(d["por_igreja"]) == 3


def test_ferramenta_recusa_janela_invalida_e_igreja_desconhecida(s):
    for entrada in ({"meses": 0}, {"meses": -2}, {"meses": "x"}, {"igreja": "Igreja Inexistente"}):
        erro, d = _usar(s, entrada)
        assert erro and "erro" in d


def test_ferramenta_corta_nomes_no_distrito_grande(s, monkeypatch):
    monkeypatch.setattr(ferramentas, "MAX_ITENS", 2)
    erro, d = _usar(s, {})
    assert not erro and "aviso" in d and all(ln["pessoas"] == [] for ln in d["por_igreja"])
    assert {ln["nome"]: ln["total"] for ln in d["por_igreja"]}["Igreja Alfa"] == 3  # totais continuam


def test_ferramenta_esta_registrada():
    assert "novos_na_fe" in ferramentas.POR_NOME


# ---------------- classificação GER (passo 1 da ampliação) ----------------

def test_contagem_por_classificacao_por_igreja_e_no_distrito(s):
    d = novos_na_fe.dados_novos_na_fe(s, DIA)
    por = {ln["nome"]: ln["por_classificacao"] for ln in d["por_igreja"]}
    assert por["Igreja Alfa"] == [{"classificacao": "1. Frequente", "total": 2},
                                  {"classificacao": "5. A resgatar", "total": 1}]
    assert por["Igreja Beta"] == [{"classificacao": "2. Não frequente", "total": 1}]
    assert por["Igreja Gama"] == []
    assert d["por_classificacao"] == [{"classificacao": "1. Frequente", "total": 2},
                                      {"classificacao": "2. Não frequente", "total": 1},
                                      {"classificacao": "5. A resgatar", "total": 1}]
    assert d["classificacao"] is None and d["total"] == d["total_na_janela"] == 4


def test_filtro_usa_o_valor_exato_e_a_janela_continua_visivel(s):
    d = novos_na_fe.dados_novos_na_fe(s, DIA, _id(s, "Igreja Alfa"), classificacao="5. A resgatar")
    linha = d["por_igreja"][0]
    assert d["classificacao"] == "5. A resgatar" and d["total"] == 1 and d["total_na_janela"] == 3
    assert [p["nome"] for p in linha["pessoas"]] == ["Bento Recente"]
    assert linha["pessoas"][0]["classificacao"] == "5. A resgatar"
    assert len(linha["por_classificacao"]) == 2  # a divisão mostra a janela inteira, mesmo filtrada
    no_distrito = novos_na_fe.dados_novos_na_fe(s, DIA, classificacao="1. Frequente")
    assert {ln["nome"]: ln["total"] for ln in no_distrito["por_igreja"]} == {
        "Igreja Alfa": 2, "Igreja Beta": 0, "Igreja Gama": 0}
    assert no_distrito["total"] == 2


def test_valor_que_nao_existe_no_cadastro_e_recusado_sem_criar_categoria(s):
    for inexistente in ("frequente", "Frequente", "1. frequente", "3. A transferir", "Novo na fé"):
        with pytest.raises(ValueError, match="Existentes: 1. Frequente, 2. Não frequente, 5. A resgatar"):
            novos_na_fe.dados_novos_na_fe(s, DIA, classificacao=inexistente)
    assert novos_na_fe.classificacoes_existentes(s) == ["1. Frequente", "2. Não frequente", "5. A resgatar"]


def test_novo_sem_classificacao_fica_vazio_e_vira_lacuna(s):
    alfa = s.get(Igreja, _id(s, "Igreja Alfa"))
    _membro(s, "Kai Sem Classe", alfa, date(2026, 9, 2))
    s.commit()
    d = novos_na_fe.dados_novos_na_fe(s, DIA, alfa.id)
    assert d["por_igreja"][0]["por_classificacao"][-1] == {"classificacao": "", "total": 1}  # vazio por último
    assert d["por_igreja"][0]["sem_classificacao"] == 1
    assert "Igreja Alfa: 1 novo(s) na fé sem classificação no cadastro" in d["lacunas"]
    t = novos_na_fe_whatsapp.novos_na_fe(d)
    assert "• sem classificação — 1" in t and "(sem classificação)" not in t.split("Por classificação:")[0]


def test_texto_de_uma_igreja_mostra_a_divisao_com_valores_exatos(s):
    t = novos_na_fe_whatsapp.novos_na_fe(novos_na_fe.dados_novos_na_fe(s, DIA, _id(s, "Igreja Alfa")))
    assert "Por classificação:" in t and "• 1. Frequente — 2" in t and "• 5. A resgatar — 1" in t
    assert "• 20/10/2026 — Ana Nova (1. Frequente)" in t
    assert len(t.splitlines()) <= 15


def test_texto_filtrado_por_classificacao(s):
    d = novos_na_fe.dados_novos_na_fe(s, DIA, _id(s, "Igreja Alfa"), classificacao="5. A resgatar")
    t = novos_na_fe_whatsapp.novos_na_fe(d)
    assert t.startswith("🌱 *Novos na fé — Igreja Alfa · 5. A resgatar* (1 nos últimos 12 meses)")
    assert "• 01/03/2026 — Bento Recente" in t and "Ana Nova" not in t
    assert "Sem o filtro: 3 na janela." in t
    vazio = novos_na_fe_whatsapp.novos_na_fe(
        novos_na_fe.dados_novos_na_fe(s, DIA, _id(s, "Igreja Beta"), classificacao="5. A resgatar"))
    assert vazio.startswith("Nenhum novo na fé em Igreja Beta com classificação “5. A resgatar”")
    assert "Sem o filtro: 1 na janela." in vazio


def test_texto_do_distrito_filtrado_mantem_uma_linha_por_igreja(s):
    t = novos_na_fe_whatsapp.novos_na_fe(novos_na_fe.dados_novos_na_fe(s, DIA, classificacao="1. Frequente"))
    assert "🌱 *Novos na fé no distrito · 1. Frequente* (2 nos últimos 12 meses)" in t
    assert "• Igreja Alfa — 2" in t and "• Igreja Beta — 0" in t and "• Igreja Gama — 0" in t
    assert len(t.splitlines()) <= 15


def test_distrito_de_7_igrejas_cabe_em_15_linhas_sem_cortar_igreja(s):
    for n in range(4):  # 7 igrejas no total, como um distrito real
        s.add(Igreja(nome=f"Igreja Extra {n}"))
    s.commit()
    t = novos_na_fe_whatsapp.novos_na_fe(novos_na_fe.dados_novos_na_fe(s, DIA))
    assert len(t.splitlines()) <= 15 and "• Igreja Extra 3 — 0" in t and "• Igreja Gama — 0" in t
    assert "divisão por classificação" in t  # o bloco não coube: virou dica de uma linha


def test_distrito_muito_grande_corta_com_aviso_e_continua_em_15_linhas(s):
    for n in range(9):  # 12 igrejas no total
        s.add(Igreja(nome=f"Igreja Extra {n}"))
    s.commit()
    t = novos_na_fe_whatsapp.novos_na_fe(novos_na_fe.dados_novos_na_fe(s, DIA))
    assert len(t.splitlines()) <= 15 and "… e mais 5 igrejas. 📱 detalhes no app" in t


def test_ferramenta_traduz_o_pedido_para_o_valor_exato(s):
    erro, d = _usar(s, {"igreja": "Igreja Alfa", "classificacao": "frequentes"})
    assert not erro and d["classificacao"] == "1. Frequente" and d["total"] == 2   # não "2. Não frequente"
    erro, d = _usar(s, {"igreja": "Igreja Beta", "classificacao": "não frequentes"})
    assert not erro and d["classificacao"] == "2. Não frequente" and d["total"] == 1
    erro, d = _usar(s, {"igreja": "Igreja Alfa", "classificacao": "a resgatar"})
    assert not erro and d["classificacao"] == "5. A resgatar" and d["total"] == 1
    erro, d = _usar(s, {"classificacao": "visitantes"})
    assert erro and "Existentes" in d["erro"]


def test_rota_da_api_valida_e_filtra(s, monkeypatch):
    from fastapi import HTTPException
    from assessor.api import rotas
    monkeypatch.setattr(rotas, "agora", lambda: HOJE)
    alfa = _id(s, "Igreja Alfa")
    ok = rotas.novos_na_fe_rota(igreja_id=alfa, meses=12, classificacao="1. Frequente", _=None, s=s)
    assert ok["total"] == 2 and ok["classificacao"] == "1. Frequente"
    for erro in ({"classificacao": "Frequente"}, {"meses": 0}, {"meses": 61}):
        with pytest.raises(HTTPException) as e:
            rotas.novos_na_fe_rota(**{"igreja_id": alfa, "meses": 12, "classificacao": "", **erro}, _=None, s=s)
        assert e.value.status_code == 422
