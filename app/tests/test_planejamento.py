"""Planejamento pastoral: abas de consulta do itinerário, da agenda da ANP e dos departamentais (28/10/2026)."""
from datetime import date

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from assessor.agentes import itinerario
from assessor.agentes.base import Contexto
from assessor.anp import sincronizacao
from assessor.db import Base
from assessor.models import AgendaFonte, Documento, EventoAnp, Igreja, Preferencia
from assessor.planejamento import consulta
from tests.test_api import chave, cliente, entrar, fabrica, segredo  # noqa: F401 (fixtures da API)

HOJE = date(2026, 10, 28)
_n = iter(range(10_000))


def pdf(s, tipo: str, versao: int, eventos: list[tuple], status_fonte: str = "processada") -> AgendaFonte:
    """Um PDF lido com os eventos dados: (título, início, fim, local[, status])."""
    doc = Documento(nome=f"{tipo}-v{versao}.pdf", mimetype="application/pdf", sha256=f"{next(_n):064d}",
                    caminho="x", origem="teste")
    s.add(doc)
    s.flush()
    fonte = AgendaFonte(tipo=tipo, documento_id=doc.id, versao=versao, paginas=1, status=status_fonte)
    s.add(fonte)
    s.flush()
    for tit, ini, fim, local, *st in eventos:
        s.add(EventoAnp(fonte_id=fonte.id, chave=f"k{next(_n)}", titulo=tit, data_inicio=ini, data_fim=fim,
                        local=local, pagina=1, confianca="alta", status=st[0] if st else "sincronizado"))
    s.commit()
    return fonte


@pytest.fixture
def s():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine, expire_on_commit=False)() as sessao:
        sessao.add_all([Igreja(nome="Sertaneja"), Igreja(nome="Uraí"), Igreja(nome="Cornélio Procópio Central"),
                        Igreja(nome="Nova Fátima")])
        sessao.add(Preferencia(chave="apelido_igreja:central", valor="Cornélio Procópio Central"))
        sessao.commit()
        yield sessao


def titulos(eventos) -> list[str]:
    return [e.titulo for e in eventos]


# ---------------- vários PDFs: em cada dia vale o mais novo que cobre aquele dia ----------------

def test_itinerario_de_um_trimestre_nao_apaga_o_do_trimestre_anterior(s):
    pdf(s, "itinerario", 1, [("Culto em Sertaneja", date(2026, 10, 3), None, "Sertaneja"),
                             ("Culto em Uraí", date(2026, 12, 12), None, "Uraí")])
    pdf(s, "itinerario", 2, [("Culto em Central", date(2027, 1, 9), None, "Central"),
                             ("Batismo em Uraí", date(2027, 3, 27), None, "Uraí")])
    todos = sincronizacao.eventos_vigentes(s, "itinerario", date(2026, 10, 1), date(2027, 3, 31))
    assert titulos(todos) == ["Culto em Sertaneja", "Culto em Uraí", "Culto em Central", "Batismo em Uraí"]


def test_versao_atualizada_substitui_so_o_periodo_que_ela_cobre(s):
    pdf(s, "itinerario", 1, [("Culto em Sertaneja", date(2026, 10, 3), None, "Sertaneja"),
                             ("Culto em Uraí", date(2026, 11, 7), None, "Uraí"),
                             ("Culto em Nova Fátima", date(2026, 12, 19), None, "Nova Fátima")])
    # a versão 2 cobre só de outubro a novembro: o culto de 07/11 mudou para Sertaneja
    pdf(s, "itinerario", 2, [("Culto em Sertaneja", date(2026, 10, 3), None, "Sertaneja"),
                             ("Culto em Sertaneja", date(2026, 11, 7), None, "Sertaneja")])
    todos = sincronizacao.eventos_vigentes(s, "itinerario", date(2026, 10, 1), date(2026, 12, 31))
    assert titulos(todos) == ["Culto em Sertaneja", "Culto em Sertaneja", "Culto em Nova Fátima"]


def test_ignorados_e_pdfs_com_erro_ficam_de_fora(s):
    pdf(s, "anp", 1, [("Concílio", date(2026, 11, 20), None, ""),
                      ("Lido errado", date(2026, 11, 21), None, "", "ignorado")])
    pdf(s, "anp", 2, [("Outro", date(2026, 11, 22), None, "")], status_fonte="erro")
    assert titulos(sincronizacao.eventos_vigentes(s, "anp", date(2026, 1, 1), date(2026, 12, 31))) == ["Concílio"]


def test_whatsapp_e_app_mostram_o_mesmo_itinerario(s):
    pdf(s, "itinerario", 1, [("Culto em Uraí", date(2026, 12, 12), None, "Uraí")])
    pdf(s, "itinerario", 2, [("Culto em Central", date(2027, 1, 9), None, "Central")])
    ctx = Contexto(s=s, agenda=None, agora=None)
    d = itinerario.dados_itinerario(ctx, date(2026, 12, 1), date(2027, 1, 31))
    assert [i["titulo"] for i in d["itens"]] == ["Culto em Uraí", "Culto em Central"]


# ---------------- consulta por igreja ----------------

def itinerario_2026(s):
    pdf(s, "itinerario", 1, [("Culto em Sertaneja", date(2026, 10, 3), None, "Sertaneja"),
                             ("Santa Ceia em Sertaneja", date(2026, 11, 14), None, "Sertaneja"),
                             ("Culto na central", date(2026, 10, 24), None, ""),  # apelido ensinado pelo pastor
                             ("Concílio Pastoral", date(2026, 11, 20), date(2026, 11, 22), "Maringá"),
                             ("Culto em Uraí", date(2026, 12, 5), None, "Uraí", "extraido")])


def test_uma_linha_por_igreja_inclusive_sem_atendimento(s):
    itinerario_2026(s)
    d = consulta.dados_consulta(s, "itinerario", 2026, HOJE)
    linhas = {i["igreja"]: i for i in d["por_igreja"]}
    assert set(linhas) == {"Sertaneja", "Uraí", "Cornélio Procópio Central", "Nova Fátima"}
    assert linhas["Sertaneja"] == {"igreja": "Sertaneja", "atendimentos": 2, "ultimo": date(2026, 10, 3),
                                   "proximo": date(2026, 11, 14)}
    assert linhas["Cornélio Procópio Central"]["atendimentos"] == 1
    assert linhas["Nova Fátima"] == {"igreja": "Nova Fátima", "atendimentos": 0, "ultimo": None, "proximo": None}
    concilio = next(e for e in d["eventos"] if e["titulo"] == "Concílio Pastoral")
    assert concilio["igreja"] is None and concilio["fim"] == "2026-11-22"
    assert next(e for e in d["eventos"] if e["titulo"] == "Culto em Uraí")["revisar"] is True
    assert d["fontes"][0]["pdf"] == "itinerario-v1.pdf" and d["sem_fonte"] is None


def test_nome_completo_da_igreja_vale_antes_da_palavra_em_comum(s):
    s.add(Igreja(nome="Cornélio Procópio Vila Nova"))
    s.commit()
    pdf(s, "itinerario", 1, [("Culto em Cornélio Procópio Vila Nova", date(2026, 11, 7), None, "")])
    d = consulta.dados_consulta(s, "itinerario", 2026, HOJE)
    assert d["eventos"][0]["igreja"] == "Cornélio Procópio Vila Nova"


def test_filtro_por_igreja_mostra_so_os_compromissos_dela(s):
    itinerario_2026(s)
    sert = s.query(Igreja).filter_by(nome="Sertaneja").one()
    d = consulta.dados_consulta(s, "itinerario", 2026, HOJE, sert)
    assert d["igreja"] == "Sertaneja"
    assert [e["titulo"] for e in d["eventos"]] == ["Culto em Sertaneja", "Santa Ceia em Sertaneja"]
    assert len(d["por_igreja"]) == 4  # o quadro do distrito continua inteiro


def test_agenda_da_anp_sem_o_ano_pedido_diz_que_falta_e_nao_inventa(s):
    pdf(s, "anp", 1, [("Semana Santa", date(2026, 3, 21), date(2026, 3, 28), "")])
    d = consulta.dados_consulta(s, "anp", 2027, HOJE)
    assert d["eventos"] == [] and "agenda da ANP de 2027" in d["sem_fonte"]
    assert d["por_igreja"] is None
    assert d["anos"] == [2026, 2027]


def test_departamentais_sem_pdf_ainda(s):
    d = consulta.dados_consulta(s, "departamentais", 2026, HOJE)
    assert "itinerário dos departamentais" in d["sem_fonte"] and d["eventos"] == []


# ---------------- API (só leitura, com login) ----------------

def test_api_planejamento_exige_login_e_so_le(cliente, segredo, fabrica):  # noqa: F811
    assert cliente.get("/api/v1/planejamento/itinerario").status_code == 401
    with fabrica() as sessao:
        pdf(sessao, "itinerario", 1, [("Culto em Sertaneja", date(2026, 11, 14), None, "Sertaneja")])
    assert entrar(cliente, segredo).status_code == 200
    r = cliente.get("/api/v1/planejamento/itinerario?ano=2026")
    assert r.status_code == 200
    d = r.json()
    assert d["titulo"] == "Meu itinerário" and d["eventos"][0]["igreja"] == "Sertaneja"
    assert d["por_igreja"][0]["atendimentos"] == 1
    assert cliente.get("/api/v1/planejamento/financas").status_code == 404
    assert cliente.get("/api/v1/planejamento/anp?ano=1500").status_code == 422
    assert cliente.post("/api/v1/planejamento/itinerario").status_code == 405


def test_telas_de_consulta_no_app():
    from pathlib import Path
    js = (Path(consulta.__file__).parents[1] / "web" / "app.js").read_text(encoding="utf-8")
    assert 'itinerario: () => telaConsulta("itinerario")' in js and "Só consulta: nada é alterado aqui" in js


def test_api_planejador_sem_ia_avisa_e_com_ia_responde(cliente, segredo, fabrica, monkeypatch, tmp_path):  # noqa: F811
    from assessor.config import get_settings
    from assessor.ia import cerebro
    from tests.test_cerebro import ClienteFalso, resp, texto
    assert cliente.post("/api/v1/planejador", json={"pergunta": "plano de 2027"}).status_code == 401
    assert entrar(cliente, segredo).status_code == 200
    monkeypatch.setenv("DADOS_DIR", str(tmp_path))
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    get_settings.cache_clear()
    r = cliente.post("/api/v1/planejador", json={"pergunta": "plano de 2027"}).json()
    assert r["disponivel"] is False and "nenhum está disponível" in r["resposta"]

    monkeypatch.setenv("ANTHROPIC_API_KEY", "chave-de-teste")
    get_settings.cache_clear()
    cli = ClienteFalso([resp([texto("*Proposta*\n• Semana Santa (a confirmar)")])])
    cerebro.fabrica_cliente = lambda chave: cli
    try:
        r = cliente.post("/api/v1/planejador", json={"pergunta": "plano de 2027",
                                                     "historico": [["pastor", "oi"], ["assessor", "olá"]]}).json()
    finally:
        cerebro.fabrica_cliente = None
    assert r == {"resposta": "*Proposta*\n• Semana Santa (a confirmar)", "disponivel": True}
    pedido = cli.pedidos[0]["messages"][0]["content"]
    assert "pastor: oi" in pedido and "plano de 2027" in pedido
    assert "ASSESSOR DE PLANEJAMENTO" in cli.pedidos[0]["system"][1]["text"]
    assert cliente.post("/api/v1/planejador", json={"pergunta": "a"}).status_code == 422


def test_menu_com_cada_consulta_separada_e_indicadores():
    from pathlib import Path
    web = Path(consulta.__file__).parents[1] / "web"
    html = (web / "index.html").read_text(encoding="utf-8")
    for tela in ("itinerario", "anp", "departamentais", "planejador", "indicadores"):
        assert f'data-tela="{tela}"' in html
    assert 'data-tela="planejamento"' not in html  # o endereço antigo continua funcionando, mas sai do menu
    assert html.count('class="menu-grupo"') == 4


@pytest.mark.parametrize("expirada", [False, True])
@pytest.mark.parametrize("nome", ["fidelidade_pessoa", "escola_sabatina_pessoa", "detalhe_visita", "financas_pessoais"])
def test_planejador_bloqueia_restritas_mesmo_quando_modelo_insiste(
        cliente, segredo, fabrica, monkeypatch, tmp_path, caplog, expirada, nome):
    import json
    from dataclasses import replace
    from datetime import timedelta
    from assessor.api import rotas
    from assessor.config import get_settings
    from assessor.ia import cerebro, ferramentas
    from assessor.models import SessaoApp
    from tests.test_cerebro import ClienteFalso, resp, texto, ferramenta

    assert entrar(cliente, segredo).status_code == 200
    if expirada:
        with fabrica() as s:
            se = s.query(SessaoApp).one()
            se.confirmado_em = rotas.agora() - timedelta(minutes=11)
            s.commit()
    monkeypatch.setenv("DADOS_DIR", str(tmp_path))
    monkeypatch.setenv("ANTHROPIC_API_KEY", "chave-de-teste")
    get_settings.cache_clear()

    def proibida(*args):
        pytest.fail("planejador executou consulta individual restrita")

    f = ferramentas.POR_NOME[nome]
    monkeypatch.setitem(ferramentas.POR_NOME, nome, replace(f, executar=proibida))
    cli = ClienteFalso([resp([ferramenta(nome, {})], "tool_use"), resp([texto("Use a consulta protegida no app.")])])
    monkeypatch.setattr(cerebro, "fabrica_cliente", lambda _: cli)
    r = cliente.post("/api/v1/planejador", json={"pergunta": "consulte o dado individual"})
    assert r.status_code == 200
    nomes = {t.get("name") for t in cli.pedidos[0]["tools"]}
    assert not ({"acao", "fidelidade_pessoa", "escola_sabatina_pessoa", "detalhe_visita", "financas_pessoais"} & nomes)
    retorno = cli.pedidos[1]["messages"][-1]["content"][0]
    assert retorno["is_error"] and "não autorizada" in json.loads(retorno["content"])["erro"]
