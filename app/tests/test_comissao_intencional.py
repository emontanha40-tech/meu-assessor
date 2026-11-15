"""Assistente da Comissão Intencional (7Mount): a pauta do plano anual já preenchida com o que o assessor tem."""
from datetime import date, datetime

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from assessor.agentes.base import FUSO, Contexto
from assessor.agentes.coordenador import coordenar
from assessor.db import Base
from assessor.indicadores import painel
from assessor.models import (FidelidadeMembro, Igreja, IndicadorValor, Lider, LoteImportacao, Membro, PresencaES)
from assessor.pastoral import comissao_intencional as ci
from assessor.relatorios import pdf

HOJE = date(2026, 11, 14)
AGORA = datetime(2026, 11, 14, 9, 0, tzinfo=FUSO)


@pytest.fixture
def s():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine, expire_on_commit=False)() as sessao:
        sert, urai = Igreja(nome="Sertaneja", tipo="igreja"), Igreja(nome="Uraí", tipo="grupo")
        sessao.add_all([sert, urai])
        sessao.flush()
        p = {}
        for nome, ig, nasc, batismo, cls in (
                ("Ana Jovem", sert, date(2005, 3, 1), date(2025, 12, 10), "1. Frequente"),
                ("Caio Teen", sert, date(2010, 6, 1), date(2024, 12, 1), "5. A resgatar"),
                ("Bruno Adulto", sert, date(1980, 1, 1), date(2010, 5, 5), "2. Não frequente"),
                ("Davi Mudou", sert, date(1975, 1, 1), None, "3. A transferir"),
                ("Eva Sem", sert, None, None, ""),
                ("Lia Uraí", urai, date(2000, 1, 1), date(2026, 1, 10), "1. Frequente")):
            p[nome] = Membro(nome=nome, igreja_id=ig.id, e_membro=True, data_nascimento=nasc, data_batismo=batismo,
                             classificacao=cls)
            sessao.add(p[nome])
        sessao.flush()
        sessao.add(Lider(membro_id=p["Ana Jovem"].id, nome="Ana", igreja_id=sert.id, departamento="Ministério Jovem",
                         cargo="Diretor(a)"))
        for nome, per, lic, disc, pres in (("Ana Jovem", "2026-09", True, True, 100),
                                            ("Caio Teen", "2026-09", False, False, 0),
                                            ("Bruno Adulto", "2026-09", True, False, 50),
                                            ("Ana Jovem", "2026-08", True, True, 75),
                                            ("Bruno Adulto", "2026-08", False, False, 25)):
            sessao.add(PresencaES(membro_id=p[nome].id, nome=nome, igreja_id=sert.id, periodo=per, presenca=pres,
                                  tem_licao=lic, discipulando=disc))
        for nome, tipo, meses in (("Ana Jovem", "dizimo", 10), ("Caio Teen", "dizimo", 2),
                                  ("Bruno Adulto", "dizimo", 5), ("Ana Jovem", "oferta", 4)):
            sessao.add(FidelidadeMembro(membro_id=p[nome].id, periodo="2026-09", tipo=tipo, meses=meses))
        base = {"fonte": "oficial", "escopo": "igreja", "igreja": "Sertaneja", "igreja_id": sert.id}
        for boletim, per, cod, valor, pessoas, pontos in (
                ("c1s1", "2026-09", "comunhao", 62, 5, 400), ("c1s1", "2026-09", "missao", 40, 3, 0),
                ("c1s1", "2026-09", "batizando", 10, 1, 0), ("c1s1", "2026-09", "ensinando", 20, 2, 143),
                ("c1s1", "2026-09", "dizimistas", 46, 3, 867), ("c1s1", "2026-07", "comunhao", 55, 4, 167),
                ("bim", "2026-09", "presenca_es", 70, None, None), ("bim", "2026-10", "dizimistas", 48, 3, None)):
            sessao.add(IndicadorValor(periodo=per, boletim=boletim, indicador=cod, valor=valor, pessoas=pessoas,
                                      pontos=pontos, **base))
        sessao.add(IndicadorValor(periodo="2026-10", boletim="bim", indicador="geral", pontos=530, monte="Monte Moriá",
                                  **base))
        sessao.add(LoteImportacao(fonte="acms", referencia=date(2026, 10, 24)))
        sessao.commit()
        yield sessao


def _ig(s, nome):
    return s.query(Igreja).filter_by(nome=nome).one()


def _pauta(d, codigo):
    return next(p for p in d["pautas"] if p["codigo"] == codigo)


def _item(p, rotulo):
    return next(i for i in p["itens"] if i["rotulo"] == rotulo)


def test_agenda_anual_do_plano():
    assert ci.pautas_do_mes(1) == ci.pautas_do_mes(10) == ("novos_na_fe", "novas_geracoes", "roda_discipulado")
    assert ci.pautas_do_mes(11) == ci.pautas_do_mes(2) == ("relatorio_integrado", "classificacao")
    assert ci.pautas_do_mes(12) == ci.pautas_do_mes(3) == ("dizimistas", "ofertantes")
    assert ci.trimestre_anterior(HOJE) == ["2026-07", "2026-08", "2026-09"]
    assert ci.trimestre_anterior(date(2026, 2, 1)) == ["2025-10", "2025-11", "2025-12"]


def test_novos_na_fe_lista_batizados_em_24_meses(s):
    p = _pauta(ci.dados_pauta(s, _ig(s, "Sertaneja"), HOJE, mes=1), "novos_na_fe")
    assert [x["nome"] for x in p["lista"]] == ["Caio Teen", "Ana Jovem"]  # pela data do batismo; Bruno é de 2010
    ana = p["lista"][1]
    assert ana["batismo"] == "2025-12-10" and ana["frequente"] and ana["com_cargo"] and ana["presenca_es"] == 100
    assert _item(p, "Batizados nos últimos 24 meses")["valor"] == 2
    assert _item(p, "Vieram à Escola Sabatina no mês")["valor"] == 1
    assert "rebatismo" in p["nota"]


def test_novas_geracoes_preenche_o_que_tem_e_marca_o_que_falta(s):
    p = _pauta(ci.dados_pauta(s, _ig(s, "Sertaneja"), HOJE, mes=1), "novas_geracoes")
    assert p["base"] == 2  # Ana (21) e Caio (16); Bruno e Davi passam de 30, Eva sem nascimento
    assert _item(p, "Matriculados na Escola Sabatina")["valor"] == 2
    assert _item(p, "Possuem a Lição da Escola Sabatina")["valor"] == 1
    assert _item(p, "Participam ativamente apoiando algum ministério")["valor"] == 1
    assert _item(p, "Possuem registro de fidelidade nos dízimos")["valor"] == 1  # Ana 10 meses; Caio só 2
    assert _item(p, "Possuem registro de fidelidade nas ofertas")["valor"] == 1
    assert _item(p, "Envolvimento na Missão")["valor"] == 1
    culto = _item(p, "Famílias que realizam o Culto Familiar diário")
    assert not culto["tem"] and culto["valor"] is None and "sem fonte" in culto["fonte"]
    assert "62%" in _item(p, "Estudam a Bíblia e a Lição diariamente")["detalhe"]  # referência, não o número


def test_roda_do_discipulado_do_trimestre_anterior(s):
    p = _pauta(ci.dados_pauta(s, _ig(s, "Sertaneja"), HOJE, mes=10), "roda_discipulado")
    assert p["meses"] == ["2026-07", "2026-08", "2026-09"]
    roda = {r["codigo"]: [v["valor"] for v in r["meses"]] for r in p["roda"]}
    assert [r["codigo"] for r in p["roda"]] == ["presenca", "comunhao", "missao", "discipulando", "batizando",
                                                "ensinando"]
    assert roda["comunhao"] == [55, None, 62] and roda["presenca"] == [None, None, 70]
    assert roda["discipulando"] == [None, 50.0, 33.3]  # Minha ES: discipulando ÷ matriculados
    assert _item(p, "Escola Sabatina: matriculados / vieram no mês")["valor"] == "3 / 2"


def test_classificacao_e_relatorio_integrado_em_novembro(s):
    d = ci.dados_pauta(s, _ig(s, "Sertaneja"), HOJE)
    assert d["mes"] == 11 and [p["codigo"] for p in d["pautas"]] == ["relatorio_integrado", "classificacao"]
    c = _pauta(d, "classificacao")
    assert c["emitido_em"] == "2026-10-24"
    assert {i["rotulo"]: i["valor"] for i in c["itens"]} == {
        "Assiste em outra igreja adventista": 1, "Membros a resgatar": 1, "Publicação de desaparecidos": 0,
        "Frequente": 1, "Não frequente": 1, "Sem dados": 1, "Total": 5}
    r = _pauta(d, "relatorio_integrado")
    assert _item(r, "Integrados na Missão")["valor"] == "530 pts · Monte Moriá"
    assert _item(r, "Mais pontos a ganhar")["valor"].startswith("Missão (0 pts)")
    sem = _item(r, "Departamentos sem nenhum líder no ACMS")["valor"]
    assert "Tesouraria" in sem and "Ministério Jovem" not in sem
    assert not _item(r, "Relatório Integrado dos departamentos")["tem"]  # vem da secretaria
    assert len(r["campos_comissao"]) == 4


def test_fidelidade_usa_o_boletim_mais_recente_e_nunca_valores(s):
    d = ci.dados_pauta(s, _ig(s, "Sertaneja"), HOJE, mes=12)
    dz = _pauta(d, "dizimistas")
    atual = _item(dz, "Porcentagem atual de dizimistas (mês)")
    assert atual["valor"] == "48%" and "Integrados, outubro/2026" in atual["fonte"]
    assert _item(dz, "Regulares no dízimo (4+ meses em 12)")["valor"] == "40% (2 de 5)"
    assert not _item(dz, "Meta de crescimento da igreja")["tem"]  # a comissão define
    of = _pauta(d, "ofertantes")
    assert not _item(of, "Porcentagem atual de ofertantes (mês)")["tem"] and "pactuantes" in of["nota"]
    assert "R$" not in str(d)


def test_cada_igreja_ve_so_os_proprios_dados(s):
    d = ci.dados_pauta(s, _ig(s, "Uraí"), HOJE, todas=True)
    assert len(d["pautas"]) == 7 and d["igreja"]["nome"] == "Uraí"
    assert [x["nome"] for x in _pauta(d, "novos_na_fe")["lista"]] == ["Lia Uraí"]
    assert not _item(_pauta(d, "novas_geracoes"), "Matriculados na Escola Sabatina")["tem"]  # sem Minha ES em Uraí
    assert "Sertaneja" not in str(d)
    assert d["com_dados"] + len(d["faltam"]) == d["total"]


def test_entender_o_pedido():
    assert ci.entender("Comissão intencional de Sertaneja em PDF") == {"onde": "sertaneja", "mes": None, "pdf": True,
                                                                       "todas": False}
    assert ci.entender("comissão intencional de março")["mes"] == 3
    assert ci.entender("pauta da comissão intencional do distrito")["onde"] == ""
    assert ci.entender("comissão intencional plano anual de Uraí") == {"onde": "urai", "mes": None, "pdf": False,
                                                                       "todas": True}
    assert ci.entender("nomeações de Sertaneja") is None


def test_whatsapp_curto_distrito_e_pdf(s):
    r = coordenar("comissão intencional de Sertaneja", None, Contexto(s=s, agora=AGORA)).resposta
    assert r.startswith("🎯 *Comissão Intencional — Sertaneja*\nPauta de novembro")
    assert len(r.splitlines()) <= 16 and max(len(l) for l in r.splitlines()) <= 60 and ";" not in r
    assert "• Frequente: 1\n• Total: 5" in r and "• Integrados na Missão: 530 pts · Monte Moriá" in r
    r = coordenar("comissão intencional", None, Contexto(s=s, agora=AGORA)).resposta
    assert "• Sertaneja: " in r and "• Uraí: " in r and "• Classificação de Membros" in r
    assert "Não achei essa igreja" in coordenar("comissão intencional de Marte", None,
                                                Contexto(s=s, agora=AGORA)).resposta
    enviados = []
    r = coordenar("comissão intencional de Sertaneja em PDF", None,
                  Contexto(s=s, agora=AGORA, enviar_arquivo=lambda c, n, l: enviados.append((c, n)))).resposta
    assert "PDF acima" in r and enviados[0][0].startswith(b"%PDF") and enviados[0][1].endswith(".pdf")
    leitura = coordenar("comissão intencional de Sertaneja em PDF", None, Contexto(s=s, agora=AGORA),
                        somente_leitura=True)
    assert leitura.intencao == "somente_leitura"  # voz/app: não envia arquivo


def test_pdf_do_plano_anual(s):
    conteudo = pdf.pdf_comissao_intencional(ci.dados_pauta(s, _ig(s, "Sertaneja"), HOJE, todas=True))
    assert conteudo.startswith(b"%PDF")


def test_entra_na_ficha_e_no_distrito(s):
    f = painel.dados_ficha_igreja(s, _ig(s, "Sertaneja"), HOJE)["comissao_intencional"]
    assert f["mes"] == 11 and f["pautas"] == ["Relatório Integrado", "Classificação de Membros"]
    linhas = painel.dados_distrito(s, HOJE)["igrejas"]
    assert all(l["ci_total"] > 0 and 0 <= l["ci_com_dados"] <= l["ci_total"] for l in linhas)


# ---------------- regra do pastor (14/11/2026): cada igreja tem o próprio relatório e a própria análise ----------------

def test_analise_de_sertaneja_vem_dos_numeros_de_sertaneja(s):
    d = ci.dados_pauta(s, _ig(s, "Sertaneja"), HOJE, mes=1)
    assert _pauta(d, "novos_na_fe")["analise"][0] == "1 de 2 não estão como frequentes no ACMS."
    assert _pauta(d, "novas_geracoes")["analise"][0] == "💡 Ponto mais fraco em Sertaneja: com a lição (50%)."
    roda = _pauta(d, "roda_discipulado")["analise"]
    assert roda[0] == "💡 Menor índice em Sertaneja: Batizando (10%)."
    assert "Comunhão subiu de 55% para 62% no trimestre." in roda
    assert "Discipulando caiu de 50% para 33,3% no trimestre." in roda
    nov = ci.dados_pauta(s, _ig(s, "Sertaneja"), HOJE)
    cls = _pauta(nov, "classificacao")["analise"]
    assert cls[0] == "20% de frequentes em Sertaneja (1 de 5)."
    assert "💡 2 não frequentes ou a resgatar: montar plano de visitas." in cls
    assert "💡 1 fora de Frequente, mas vêm à ES ou dizimam: revisar a classificação." in cls  # Bruno
    dez = ci.dados_pauta(s, _ig(s, "Sertaneja"), HOJE, mes=12)
    dz = _pauta(dez, "dizimistas")["analise"]
    assert dz[0] == "Dizimistas em Sertaneja: 48% no mês · 40% regulares."
    assert "💡 Mais gente devolve no mês do que com constância: incentivar a regularidade." in dz
    assert _pauta(dez, "ofertantes")["analise"][0] == "Ofertantes em Sertaneja: 20% regulares."


def test_analise_de_urai_e_outra_e_nao_mistura_igrejas(s):
    d = ci.dados_pauta(s, _ig(s, "Uraí"), HOJE, todas=True)
    analises = [a for p in d["pautas"] for a in p["analise"]]
    assert analises and all("Sertaneja" not in a for a in analises)
    assert _pauta(d, "novos_na_fe")["analise"][0] == "💡 1 de 1 ainda sem função: uma tarefa ajuda a integrar."
    assert _pauta(d, "novas_geracoes")["analise"][0] == "💡 Ponto mais fraco em Uraí: com cargo (0%)."
    assert _pauta(d, "roda_discipulado")["analise"][0].startswith("Uraí sem índices da Roda")
    assert _pauta(d, "relatorio_integrado")["analise"][0].startswith("Uraí não aparece nos boletins")
    assert _pauta(d, "classificacao")["analise"][0] == "100% de frequentes em Uraí (1 de 1)."
    sert = ci.dados_pauta(s, _ig(s, "Sertaneja"), HOJE, todas=True)
    assert [p["analise"] for p in sert["pautas"]] != [p["analise"] for p in d["pautas"]]


def test_pedido_cita_a_igreja_e_recebe_so_os_dados_dela(s):
    r = coordenar("me manda a comissão intencional da igreja de Uraí", None, Contexto(s=s, agora=AGORA)).resposta
    assert r.startswith("🎯 *Comissão Intencional — Uraí*") and "Sertaneja" not in r and "🔎 100% de frequentes" in r
    r = coordenar("comissão intencional de Sertaneja", None, Contexto(s=s, agora=AGORA)).resposta
    assert "Uraí" not in r and "🔎 20% de frequentes em Sertaneja (1 de 5)." in r
    r = coordenar("comissão intencional de Sertaneja e Uraí", None, Contexto(s=s, agora=AGORA)).resposta
    assert "Citou mais de uma igreja" in r
    r = coordenar("comissão intencional de Uraí plano anual", None, Contexto(s=s, agora=AGORA)).resposta
    assert "Plano anual" in r and len(r.splitlines()) <= 15 and max(len(l) for l in r.splitlines()) <= 60
