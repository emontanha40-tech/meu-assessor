from datetime import date, datetime

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from assessor.agentes.base import FUSO, Contexto
from assessor.agentes.coordenador import coordenar
from assessor.db import Base
from assessor.indicadores import leituras, painel
from assessor.models import Igreja, Lider, LogAuditoria, LoteImportacao, Membro, MembroHistorico, Visita
from assessor.pastoral import importar_acms

HOJE = date(2026, 10, 24)


@pytest.fixture
def s():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine, expire_on_commit=False)() as sessao:
        sert, ura = Igreja(nome="Sertaneja"), Igreja(nome="Uraí")
        sessao.add_all([sert, ura])
        sessao.flush()
        ms = [Membro(nome=f"Pessoa {i}", igreja_id=sert.id, classificacao="1. Frequente",
                     data_nascimento=date(2000, 10, 1) if i < 3 else date(1970, 1, 1)) for i in range(8)]
        ms += [Membro(nome="Ana Resgate", igreja_id=sert.id, classificacao="5. A resgatar",
                      data_batismo=date(2026, 3, 1)),
               Membro(nome="Zé Uraí", igreja_id=ura.id, classificacao="2. Não frequente")]
        sessao.add_all(ms)
        sessao.flush()
        sessao.add(Lider(membro_id=ms[0].id, nome=ms[0].nome, igreja_id=sert.id, cargo="Ancião(a)"))
        sessao.add(Visita(data=date(2026, 10, 10), membro_id=ms[0].id, pessoa=ms[0].nome, igreja_id=sert.id,
                          tipo="visita", resumo="Visita"))
        sessao.add(LoteImportacao(fonte="acms", referencia=date(2026, 10, 24)))
        sessao.commit()
        leituras.gravar(sessao, {
            "periodo": "2026-09", "boletim": "c1s1", "origem": "Power BI C1S1, atualizado em 09/10/2026",
            "distrito": {"geral": {"pontos": 493, "monte": "Monte Nebo"},
                         "indicadores": {"dizimistas": {"valor": 48, "pessoas": 137, "pontos": 962}}},
            "igrejas": [{"nome": "Sertaneja", "geral": {"pontos": 509, "monte": "Monte Moriá", "variacao_mes": 21},
                         "indicadores": {"engajados": {"valor": 48.8, "pessoas": 5, "pontos": 735},
                                         "dizimistas": {"valor": 45.7, "pessoas": 4, "pontos": 877},
                                         "comunhao": {"valor": 0, "pontos": 0}}}]})
        leituras.gravar(sessao, {
            "periodo": "2026-09", "boletim": "bim", "origem": "Power BI BIM, atualizado em 16/10/2026",
            "distrito": {"indicadores": {"dizimistas": {"valor": 47}}},
            "igrejas": [{"nome": "Sertaneja", "geral": {"nivel": 4}, "indicadores": {"dizimistas": {"valor": 46}}},
                        {"nome": "Uraí", "geral": {"nivel": 2}, "indicadores": {"dizimistas": {"valor": 62}}}]})
        yield sessao


def test_referencias_dizem_a_data_de_cada_fonte(s):
    assert painel.referencias(s) == ("📅 _Fontes: ACMS de 24/10/2026 · Power BI C1S1 set/2026 (atualizado 09/10), "
                                     "Integrados set/2026 (atualizado 16/10)_")


def test_ficha_da_igreja_cruza_acms_powerbi_e_grupo(s):
    sert = s.scalar(select(Igreja).filter_by(nome="Sertaneja"))
    # no WhatsApp: curta (o essencial); o resto vai para o app pelos mesmos dados
    r = painel.ficha_igreja(s, sert, HOJE)
    assert "👥 9 membros · 8 frequentes · 1 a resgatar" in r
    assert "🏔️ 7Mount: C1S1 509 pts · Monte Moriá (+21 no mês) · Integrados nível 4" in r
    assert "📊 Dizimistas 46% · Comunhão 0%" in r  # o mesmo indicador uma vez, do boletim mais novo
    assert "45,7%" not in r
    assert "🔎 3 frequentes ainda sem dízimo regular no Power BI" in r
    assert "⚠️ Comunhão em 0%: chamada da ES provavelmente não lançada" in r
    assert "🏠 1 visitas em outubro · 0 estudos ativos" in r and "Ficha completa" in r
    assert len(r.splitlines()) <= 12 and r.endswith("(atualizado 16/10)_")
    d = painel.dados_ficha_igreja(s, sert, HOJE)
    c = d["cadastro"]
    assert (c["novas_geracoes"], c["batizados_12m"], c["com_cargo"], c["aniversariantes_mes"]) == (3, 1, 1, 3)
    ind = {i["codigo"]: i["fontes"] for i in d["indicadores"]}
    assert [f["valor"] for f in ind["dizimistas"]] == [46]  # só o mais atualizado (Integrados de 16/10)
    assert (ind["engajados"][0]["valor"], ind["engajados"][0]["pessoas"], ind["engajados"][0]["pontos"]) == (48.8, 5, 735)
    assert [f["nome"] for f in d["c1s1"]["mais_pontos_a_ganhar"]] == ["Comunhão", "Membros engajados", "Dizimistas mês"]
    assert d["acompanhamento"]["sem_visita_90d"] == 8


def test_igreja_fora_do_c1s1_avisa(s):
    r = painel.ficha_igreja(s, s.scalar(select(Igreja).filter_by(nome="Uraí")), HOJE)
    assert "esta igreja não aparece na tabela do boletim" in r


def test_visao_do_distrito(s):
    r = painel.visao_distrito(s, HOJE)
    assert "🏔️ C1S1: *493 pts · Monte Nebo*" in r
    assert "• Sertaneja: 9 · 89% · 509 pts · 46% · —" in r
    assert "• Uraí: 1 · 0% · sem C1S1 · 62% · —" in r


def test_indicador_no_distrito_mostra_por_igreja(s):
    r = painel.consultar_indicador(s, "dizimistas", None)
    assert "• Boletim Integrados na Missão (set/2026): *47%*" in r  # o mais atualizado (16/10)
    assert "Boletim Estratégico" not in r  # o mesmo número repetido do C1S1 não aparece
    assert "Uraí 62% · Sertaneja 46%" in r
    assert "Não conheço esse indicador" in painel.consultar_indicador(s, "inventado", None)


def test_pergunta_livre_vai_para_a_ficha_e_fica_na_auditoria(s):
    respostas = iter([{"intencao": "pastoral"}, {"acao": "igreja", "igreja": "Sertaneja"}])
    ia = type("IA", (), {"json_chat": lambda self, sist, u: next(respostas)})()
    agora = datetime(2026, 10, 24, 10, 0, tzinfo=FUSO)
    r = coordenar("como está Sertaneja?", ia, Contexto(s=s, agora=agora)).resposta
    assert r.startswith("⛪ *Sertaneja*")
    log = s.scalar(select(LogAuditoria))
    assert (log.acao, log.escopo) == ("membros.igreja", "Sertaneja")


def test_reimportar_acms_guarda_historico(s, tmp_path):
    csv = tmp_path / "acms.csv"
    csv.write_text("igreja;nome;nascimento;classificacao;cargos\n"
                   "Sertaneja;Maria Nova;01/02/1990;1. Frequente;\n", encoding="utf-8")
    importar_acms.importar(s, importar_acms.ler_csv(csv), gravar=True, referencia=date(2026, 11, 2))
    csv.write_text("igreja;nome;nascimento;classificacao;cargos\n"
                   "Uraí;Maria Nova;01/02/1990;2. Não frequente;\n", encoding="utf-8")
    importar_acms.importar(s, importar_acms.ler_csv(csv), gravar=True, referencia=date(2026, 12, 1))
    eventos = [(h.evento, h.campo, h.valor_antigo, h.valor_novo) for h in s.scalars(select(MembroHistorico))]
    assert ("novo", "", "", "") in eventos
    assert ("alterado", "classificacao", "1. Frequente", "2. Não frequente") in eventos
    assert any(e[1] == "igreja_id" for e in eventos)
    assert "ACMS de 01/12/2026" in painel.referencias(s)


def test_ficha_e_distrito_trazem_fidelidade_e_es_por_igreja(s):
    from assessor.models import FidelidadeMembro, PresencaES
    from assessor.pastoral import escola_sabatina
    sert = s.scalar(select(Igreja).filter_by(nome="Sertaneja"))
    ms = list(s.scalars(select(Membro).filter_by(igreja_id=sert.id)))
    s.add_all([FidelidadeMembro(membro_id=m.id, periodo="2026-09", tipo="dizimo", meses=12 if i < 6 else 1)
               for i, m in enumerate(ms)])
    s.add_all([PresencaES(nome=m.nome, membro_id=m.id, igreja_id=sert.id, periodo="2026-09",
                          presenca=100 if i < 2 else 0, tem_licao=i < 3) for i, m in enumerate(ms)])
    leituras.gravar(s, {"periodo": "2026-09", "boletim": "bim", "origem": "Power BI BIM, atualizado em 16/10/2026",
                        "igrejas": [{"nome": "Sertaneja", "indicadores": {"dizimistas": {"valor": 46},
                                                                          "presenca_es": {"valor": 66}}},
                                    {"nome": "Uraí", "indicadores": {"dizimistas": {"valor": 62},
                                                                     "presenca_es": {"valor": 58},
                                                                     "participacao_es": {"valor": 50}}}]})
    s.commit()
    r = painel.ficha_igreja(s, sert, HOJE)
    assert "💰 Dízimo regular (ACMS, 4+ meses em 12): 67%" in r
    f = painel.dados_ficha_igreja(s, sert, HOJE)
    diz = f["fidelidade"]["dizimo"]
    assert (diz["recorrentes"], diz["pontuais"], diz["total"]) == (6, 3, 9)
    es = f["escola_sabatina"]
    assert (es["fonte"], es["matriculados"], es["vieram"]) == ("Minha ES", 9, 2)
    d = painel.visao_distrito(s, HOJE)
    assert "• Sertaneja: 9 · 89% · 509 pts · 46% · — · 66% · 67%" in d
    assert "• Uraí: 1 · 0% · sem C1S1 · 62% · — · 58% · —" in d
    ura = s.scalar(select(Igreja).filter_by(nome="Uraí"))
    e = escola_sabatina.resumo_igreja(s, ura.id)
    assert "Escola Sabatina — Uraí* (setembro/2026, Power BI Integrados)" in e
    assert "Presença: *58%* · Participação: *50%*" in e
    d = escola_sabatina.resumo_igreja(s, None)
    assert "distrito por igreja* (setembro/2026, Power BI Integrados)" in d
    assert "• Sertaneja: 66% · —\n• Uraí: 58% · 50%" in d
    assert "Lista por pessoa (Minha ES): Sertaneja" in d


def test_igreja_citada_na_frase_quando_a_ia_esquece():
    from assessor.agentes.membros import _igreja_citada
    igrejas = ["Cornélio Procópio", "Nova Fátima", "Santa Mariana", "Uraí", "Vila Independência"]
    assert _igreja_citada("fidelidade nos dízimos de Nova Fátima", igrejas) == "Nova Fátima"
    assert _igreja_citada("presença na ES de cornelio", igrejas) == "Cornélio Procópio"
    assert _igreja_citada("como está a ES de Urai?", igrejas) == "Uraí"
    assert _igreja_citada("presença na ES por igreja", igrejas) == ""
    assert _igreja_citada("uma nova lista da vila", igrejas) == ""


def test_dados_da_ficha_sem_texto_do_whatsapp(s):
    import json
    sert = s.scalar(select(Igreja).filter_by(nome="Sertaneja"))
    d = painel.dados_ficha_igreja(s, sert, HOJE)
    json.dumps(d)  # o aplicativo recebe exatamente isto
    assert d["igreja"] == {"id": sert.id, "nome": "Sertaneja"}
    assert d["cadastro"]["membros"] == 9 and d["cadastro"]["classes"]["frequentes"] == 8
    assert d["cadastro"]["classes"]["a_resgatar"] == 1 and d["cadastro"]["com_cargo"] == 1
    assert d["c1s1"]["geral"] == {"pontos": 509, "monte": "Monte Moriá", "nivel": None, "variacao_mes": 21}
    assert [i["codigo"] for i in d["c1s1"]["mais_pontos_a_ganhar"]] == ["comunhao", "engajados", "dizimistas"]
    assert d["bim"]["geral"]["nivel"] == 4
    assert {"tipo": "frequentes_sem_engajar", "frequentes": 8, "engajados": 5, "falta": 3} in d["cruzamentos"]
    assert d["acompanhamento"]["visitas_mes"] == 1
    assert d["referencias"]["acms"] == "2026-10-24"
    assert not any(c in json.dumps(d, ensure_ascii=False) for c in ("*", "⛪", "📅"))  # nada de formatação


def test_dados_do_distrito_uma_linha_por_igreja(s):
    import json
    d = painel.dados_distrito(s, HOJE)
    json.dumps(d)
    assert [i["nome"] for i in d["igrejas"]] == ["Sertaneja", "Uraí"]
    sert, ura = d["igrejas"]
    assert (sert["membros"], sert["frequentes"], sert["no_c1s1"], sert["c1s1_pontos"]) == (9, 8, True, 509)
    assert (ura["no_c1s1"], ura["c1s1_pontos"], ura["dizimistas"]) == (False, None, 62)
    assert d["c1s1_geral"]["pontos"] == 493 and d["cadastro"]["membros"] == 10


def test_indicador_repetido_segue_o_boletim_mais_atualizado(s):
    sert = s.scalar(select(Igreja).filter_by(nome="Sertaneja"))
    # em novembro o C1S1 de outubro sai antes do Integrados: aí o C1S1 passa a valer
    leituras.gravar(s, {"periodo": "2026-10", "boletim": "c1s1", "origem": "Power BI C1S1, atualizado em 09/11/2026",
                        "distrito": {"indicadores": {"dizimistas": {"valor": 50}}},
                        "igrejas": [{"nome": "Sertaneja", "indicadores": {"dizimistas": {"valor": 51.2, "pessoas": 22},
                                                                          "comunhao": {"valor": 55}}}]})
    d = painel.dados_ficha_igreja(s, sert, HOJE)
    diz = next(i for i in d["indicadores"] if i["codigo"] == "dizimistas")
    assert [(f["boletim"], f["valor"]) for f in diz["fontes"]] == [("c1s1", 51.2)]
    assert d["mais_atualizado"] == {"boletim": "c1s1", "periodo": "2026-10", "atualizado": "2026-11-09"}
    r = painel.consultar_indicador(s, "dizimistas", None)
    assert "• Boletim Estratégico (C1S1) (out/2026): *50%*" in r and "Integrados" not in r.split("\n")[1]


def test_comunhao_mostra_as_duas_contas(s):
    leituras.gravar(s, {"periodo": "2026-09", "boletim": "bim", "origem": "Power BI BIM, atualizado em 16/10/2026",
                        "igrejas": [{"nome": "Sertaneja", "indicadores": {"dizimistas": {"valor": 46},
                                                                          "comunhao": {"valor": 44}}}]})
    d = painel.dados_ficha_igreja(s, s.scalar(select(Igreja).filter_by(nome="Sertaneja")), HOJE)
    com = next(i["fontes"] for i in d["indicadores"] if i["codigo"] == "comunhao")
    assert [(f["valor"], f["definicao"], f["boletim"]) for f in com] == [
        (44, "diária, dos batizados", "bim"), (0, "de quem responde a chamada", "c1s1")]


def test_numeros_ficam_ligados_a_igreja_do_cadastro(s):
    from assessor.models import IndicadorValor
    sert = s.scalar(select(Igreja).filter_by(nome="Sertaneja"))
    linhas = list(s.scalars(select(IndicadorValor).filter_by(escopo="igreja", igreja="Sertaneja")))
    assert linhas and all(v.igreja_id == sert.id for v in linhas)
    assert all(v.igreja_id is None for v in s.scalars(select(IndicadorValor).filter_by(escopo="distrito")))


def test_igreja_de_mesmo_nome_nao_se_confunde(s):
    # a ficha acha os números pela ligação, não pelo nome: uma igreja nova com o mesmo nome fica sem eles
    from assessor.models import IndicadorValor
    outra = Igreja(nome="Sertaneja")
    s.add(outra)
    s.commit()
    assert painel.dados_ficha_igreja(s, outra, HOJE)["c1s1"] is None
    sert = s.scalar(select(Igreja).filter_by(nome="Sertaneja").order_by(Igreja.id))
    assert painel.dados_ficha_igreja(s, sert, HOJE)["c1s1"]["geral"]["pontos"] == 509
    # e uma leitura nova com nome ambíguo não adivinha: fica sem ligação e o assessor avisa
    leitura = {"periodo": "2026-10", "boletim": "bim", "origem": "x",
               "igrejas": [{"nome": "Sertaneja", "indicadores": {"dizimistas": {"valor": 50}}}]}
    leituras.gravar(s, leitura)
    v = s.scalar(select(IndicadorValor).filter_by(periodo="2026-10", escopo="igreja"))
    assert v.igreja_id is None and leituras.igrejas_sem_cadastro(s, leitura) == ["Sertaneja"]
