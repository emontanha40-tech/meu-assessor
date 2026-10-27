"""Os dados que o aplicativo vai receber: completos, em formato JSON e sem formatação do WhatsApp."""
import json

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from assessor.db import Base
from assessor.indicadores import leituras, painel
from assessor.models import FidelidadeMembro, Igreja, Membro, PresencaES
from assessor.mordomia import fidelidade
from assessor.pastoral import escola_sabatina as es

FORMATACAO = ("*", "🔒", "📖", "⛪", "📊", "•")


def sem_formatacao(d) -> bool:
    texto = json.dumps(d, ensure_ascii=False)  # também prova que o aplicativo consegue ler
    return not any(c in texto for c in FORMATACAO)


@pytest.fixture
def s():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine, expire_on_commit=False)() as sessao:
        sert, ura = Igreja(nome="Sertaneja"), Igreja(nome="Uraí")
        sessao.add_all([sert, ura])
        sessao.flush()
        ms = [Membro(nome="Ana Lima", igreja_id=sert.id, classificacao="1. Frequente"),
              Membro(nome="Ana Souza", igreja_id=sert.id, classificacao="2. Não frequente"),
              Membro(nome="Bruno Reis", igreja_id=ura.id, classificacao="1. Frequente")]
        sessao.add_all(ms)
        sessao.flush()
        sessao.add_all([FidelidadeMembro(membro_id=ms[0].id, periodo="2026-09", tipo="dizimo", meses=12),
                        FidelidadeMembro(membro_id=ms[1].id, periodo="2026-09", tipo="dizimo", meses=5),
                        FidelidadeMembro(membro_id=ms[2].id, periodo="2026-09", tipo="dizimo", meses=0),
                        PresencaES(nome="Ana Lima", membro_id=ms[0].id, igreja_id=sert.id, periodo="2026-09",
                                   presenca=75, tem_licao=True)])
        sessao.commit()
        leituras.gravar(sessao, {
            "periodo": "2026-09", "boletim": "bim", "origem": "Power BI BIM, atualizado em 16/10/2026",
            "distrito": {"geral": {"pontos": 530, "monte": "Monte Moriá", "nivel": 3},
                         "indicadores": {"dizimistas": {"valor": 47, "pessoas": 133, "pontos": 937, "meta": 46},
                                         "presenca_es": {"valor": 51}}},
            "igrejas": [{"nome": "Sertaneja", "geral": {"nivel": 4},
                         "indicadores": {"dizimistas": {"valor": 46}, "presenca_es": {"valor": 66}}},
                        {"nome": "Uraí", "indicadores": {"dizimistas": {"valor": 62}, "presenca_es": {"valor": 58}}}]})
        yield sessao


def test_fidelidade_por_igreja(s):
    d = fidelidade.dados_por_igreja(s, None, "dizimo")
    assert sem_formatacao(d)
    assert [i["nome"] for i in d["igrejas"]] == ["Sertaneja", "Uraí"]
    sert = d["igrejas"][0]
    assert (sert["recorrentes"], sert["sazonais"], sert["pontuais"], sert["nenhum"]) == (1, 1, 0, 0)
    assert (sert["regulares"], sert["total"]) == (2, 2)
    assert [c["classe"] for c in sert["classes"]] == ["Frequente", "Não frequente"]
    assert d["distrito"] == {"recorrentes": 1, "sazonais": 1, "pontuais": 0, "nenhum": 1, "regulares": 2,
                             "total": 3}
    assert fidelidade.dados_por_igreja(s, None, "oferta")["periodo"] is None


def test_fidelidade_pessoa_so_quem_foi_pedido(s):
    varios = fidelidade.dados_pessoa(s, "Ana")
    assert varios["achados"] == 2 and varios["pessoa"] is None and varios["registros"] == []
    assert varios["opcoes"] == [{"nome": "Ana Lima", "igreja": "Sertaneja"}, {"nome": "Ana Souza", "igreja": "Sertaneja"}]
    um = fidelidade.dados_pessoa(s, "Ana Souza")
    assert sem_formatacao(um)
    assert um["pessoa"] == {"nome": "Ana Souza", "igreja": "Sertaneja", "classe": "Não frequente"}
    assert um["registros"] == [{"tipo": "dizimo", "periodo": "2026-09", "meses": 5, "categoria": "sazonais",
                                "mensal": []}]  # mês a mês só quando o relatório mensal foi importado


def test_escola_sabatina(s):
    d = es.dados_resumo(s, None)
    assert sem_formatacao(d) and d["tipo"] == "distrito_powerbi"
    assert d["distrito"]["presenca"] == 51 and [i["nome"] for i in d["igrejas"]] == ["Sertaneja", "Uraí"]
    assert d["com_lista"] == ["Sertaneja"]
    sert = es.dados_resumo(s, s.get(Igreja, 1).id)
    assert sert["tipo"] == "minhaes" and sert["vieram"] == 1 and sert["faixas"]["75"] == 1
    ura = es.dados_resumo(s, s.get(Igreja, 2).id)
    assert (ura["tipo"], ura["presenca"]) == ("igreja_powerbi", 58)
    p = es.dados_pessoa(s, "Ana Lima")
    assert p["pessoa"]["presenca"] == 75 and p["pessoa"]["tem_licao"] is True
    rev = es.dados_revisar_classificacao(s, None)
    assert rev["candidatos"] == [{"nome": "Ana Souza", "igreja": "Sertaneja", "situacao": "Não frequente",
                                  "es_presenca": None, "dizimo_meses": 5}]


def test_indicador(s):
    d = painel.dados_indicador(s, "dizimistas", None)
    assert sem_formatacao(d)
    f = d["fontes"][0]
    assert (f["boletim"], f["valor"], f["pessoas"], f["meta"]) == ("bim", 47, 133, 46)
    assert f["por_igreja"] == [{"igreja": "Uraí", "igreja_id": 2, "valor": 62},
                              {"igreja": "Sertaneja", "igreja_id": 1, "valor": 46}]
    assert painel.dados_indicador(s, "inventado", None)["nome"] is None


def test_resumo_do_boletim(s):
    d = leituras.dados_resumo(s, "2026-09", "bim")
    assert sem_formatacao(d)
    assert d["geral"]["pontos"] == 530
    diz = next(i for i in d["indicadores"] if i["codigo"] == "dizimistas")
    assert (diz["valor"], diz["pontos"], diz["pontos_pela_formula"]) == (47, 937, False)
    assert [i["nome"] for i in d["igrejas"]] == ["Sertaneja"]  # só quem tem a pontuação geral
    assert leituras.dados_resumo(s, "2026-01", "bim") is None


def test_membros_pessoa_cargo_contagem_lista_e_aniversarios(s):
    from datetime import date

    from assessor.agentes import membros, membros_whatsapp
    from assessor.models import Lider
    ana = s.scalar(select(Membro).filter_by(nome="Ana Lima"))
    ana.data_nascimento, ana.wa_destino = date(1990, 11, 3), "5543999990000"
    s.add(Lider(membro_id=ana.id, nome=ana.nome, igreja_id=ana.igreja_id, cargo="Ancião(a)", departamento="Igreja"))
    s.commit()
    hoje = date(2026, 10, 25)
    p = membros.dados_pessoa(s, "Ana Lima", hoje)
    assert sem_formatacao(p) and p["pessoa"]["idade"] == 35 and p["pessoa"]["whatsapp"] == "5543999990000"
    assert p["pessoa"]["cargos"] == [{"cargo": "Ancião(a)", "departamento": "Igreja", "outra_igreja": None}]
    assert membros.dados_pessoa(s, "Ana", hoje)["opcoes"] == [{"nome": "Ana Lima", "igreja": "Sertaneja"},
                                                            {"nome": "Ana Souza", "igreja": "Sertaneja"}]
    c = membros.dados_por_cargo(s, ["Ancião(a)"], [], None)
    assert sem_formatacao(c) and [x["nome"] for x in c["pessoas"]] == ["Ana Lima"] and c["por_igreja"] is True
    n = membros.dados_contar(s, None, "", "")
    assert n["total"] == 3 and {"classificacao": "Frequente", "total": 2} in n["por_classificacao"]
    a = membros.dados_aniversarios_mes(s, 11, 2026, None)
    assert a["aniversariantes"] == [{"data": "2026-11-03", "id": ana.id, "nome": "Ana Lima", "idade": 36,
                                     "igreja": "Sertaneja"}]
    # o grupo mostra até 40 nomes; os dados trazem a lista completa (o aplicativo pagina)
    sert = s.scalar(select(Igreja).filter_by(nome="Sertaneja"))
    s.add_all([Membro(nome=f"Pessoa {i:02d}", igreja_id=sert.id, classificacao="1. Frequente") for i in range(45)])
    s.commit()
    lista = membros.dados_listar(s, sert.id, "", "")
    assert len(lista["pessoas"]) == 47 and sem_formatacao(lista)
    assert "… e mais 7." in membros_whatsapp.listar(lista)


def test_visitas_e_estudos(s, monkeypatch):
    from datetime import date

    from cryptography.fernet import Fernet

    from assessor.agentes import acompanhamento as ac
    from assessor.config import get_settings
    from assessor.models import EstudoBiblico, Visita
    from assessor.seguranca import cifrar
    get_settings.cache_clear()
    monkeypatch.setenv("SECRET_KEY", Fernet.generate_key().decode())
    try:
        ana = s.scalar(select(Membro).filter_by(nome="Ana Lima"))
        s.add_all([Visita(data=date(2026, 10, 10), membro_id=ana.id, pessoa=ana.nome, igreja_id=ana.igreja_id,
                          tipo="enfermo", resumo="Visita no hospital", detalhes_cifrados=cifrar("exame marcado"),
                          origem="texto"),
                   EstudoBiblico(interessado="Carlos Interessado", serie="Está Escrito", licao_atual=3,
                                 total_licoes=20, inicio=date(2026, 10, 1), atualizado_em=date(2026, 10, 20))])
        s.commit()
        v = ac.dados_visitas_periodo(s, date(2026, 10, 1), date(2026, 10, 25))
        assert sem_formatacao(v) and v["total"] == 1 and v["visitas"][0]["tem_detalhes"] is True
        assert "exame marcado" not in json.dumps(v, ensure_ascii=False)  # a lista nunca traz o detalhe sigiloso
        det = ac.dados_detalhes_visita(s, v["visitas"][0]["id"])
        assert det["restrito"] is True and det["detalhes"] == "exame marcado"
        sv = ac.dados_sem_visita(s, None, date(2026, 10, 25))
        assert sv["pessoas"][-1] == {"id": ana.id, "nome": "Ana Lima", "igreja": "Sertaneja", "ultima": "2026-10-10",
                                     "dias": 15, "situacao": "Frequente"}  # visitada por último fica no fim
        e = ac.dados_estudos(s)
        assert sem_formatacao(e) and e["em_andamento"] == 1 and e["abertos"][0]["licao"] == 3
        r = ac.dados_relatorio(s, date(2026, 10, 1), date(2026, 10, 31))
        assert r["visitas"]["por_tipo"] == [{"tipo": "enfermo", "total": 1}] and r["estudos"]["comecaram"] == 1
    finally:
        get_settings.cache_clear()


def test_financas_do_dia_e_do_mes(s):
    from datetime import date, time
    from decimal import Decimal

    from assessor.agentes import registro, registro_whatsapp
    from assessor.models import Registro
    for dia, tipo, desc, valor, cat in [(25, "ganho", "salário", "5000.00", "salário"),
                                        (25, "gasto", "gasolina", "150.35", "combustível"),
                                        (25, "ideia", "série sobre família", "0", ""),
                                        (10, "gasto", "luz", "180.10", "moradia")]:
        s.add(Registro(data=date(2026, 10, dia), hora=time(9), tipo=tipo, descricao=desc, valor=Decimal(valor),
                       categoria=cat, origem="texto", transcricao_original=desc))
    s.commit()
    d = registro.dados_ontem(s, date(2026, 10, 26))
    assert sem_formatacao(d)
    assert (d["dia"]["ganhos"], d["dia"]["gastos"]) == ("5000.00", "150.35")  # texto exato, sem perder centavos
    assert d["dia"]["ideias"] == ["série sobre família"] and len(d["dia"]["lancamentos"]) == 2
    assert d["mes"]["saldo"] == "4669.55" and d["mes"]["maiores_gastos"][0] == {"categoria": "moradia",
                                                                                "valor": "180.10"}
    assert "saldo *R$ 4.669,55*" in registro_whatsapp.ontem(d)
    assert registro.dados_mes(s, date(2026, 9, 30)) is None  # mês sem lançamentos


def test_situacao_das_leituras_e_status(s):
    from datetime import date

    from assessor.indicadores import lembrete
    from assessor.processamento import dados_status
    d = lembrete.dados_leituras(s, date(2026, 10, 25))
    assert sem_formatacao(d) and d["periodo"] == "2026-09"
    por = {b["codigo"]: b for b in d["boletins"]}
    assert por["bim"]["ja_lido"] is True and por["c1s1"]["ja_lido"] is False  # o fixture só gravou o Integrados
    assert por["c1s1"]["dia_esperado"] == 9 and por["c1s1"]["ultimo_aviso"] is None
    lembrete.marcar(s, lembrete.BOLETINS[0], date(2026, 10, 9))
    assert lembrete.dados_leituras(s, date(2026, 10, 25))["boletins"][0]["ultimo_aviso"] == "2026-10-09"
    st = dados_status(s, None, False)
    assert sem_formatacao(st) and st["ia"] is False and st["mensagens_recebidas"] == 0


def test_status_mostra_automacoes_custo_e_ultima_copia(s, tmp_path, monkeypatch):
    from datetime import datetime

    from assessor import automacoes, status_whatsapp
    from assessor.agentes.base import FUSO
    from assessor.config import get_settings
    from assessor.ia import custos
    from assessor.processamento import dados_status
    agora = datetime(2026, 10, 25, 15, 0, tzinfo=FUSO)
    (tmp_path / "backups").mkdir()
    for nome in ("assessor-2026-10-24.sql.gz", "assessor-2026-10-25.sql.gz", "assessor-antes-etapa4.sql"):
        (tmp_path / "backups" / nome).write_bytes(b"x" * 2000)
    get_settings.cache_clear()
    monkeypatch.setenv("DADOS_DIR", str(tmp_path))
    try:
        fabrica = lambda: s  # noqa: E731 — a mesma sessão do teste
        automacoes.pausar(s, "lembrete_indicadores")
        custos.registrar(fabrica, "gpt-4o-mini", "texto", 1_000_000, 0, quando=agora)
        d = dados_status(s, object(), True, agora)
    finally:
        get_settings.cache_clear()
    assert d["ultima_copia"] == "2026-10-25" and d["automacoes"] == {"ativas": 4, "pausadas": 1, "falhas_hoje": 0}
    texto = status_whatsapp.status(d)
    assert "• Automações: 4 ativas · 1 pausadas · nenhuma falha hoje" in texto
    assert "• Custo da IA hoje: US$ 0,1500" in texto and "• Última cópia do banco: 25/10/2026" in texto
    assert "Etapa atual" not in texto
