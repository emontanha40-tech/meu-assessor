"""Relatórios em PDF: do distrito e por igreja, só números agregados, pedidos pelo grupo sem IA."""
import io
from datetime import datetime

import pdfplumber
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from assessor.agentes.base import FUSO, Contexto
from assessor.agentes.coordenador import coordenar
from assessor.db import Base
from assessor.indicadores import leituras
from assessor.models import FidelidadeMembro, Igreja, Membro, Preferencia
from assessor.relatorios import pdf, pedido

AGORA = datetime(2026, 10, 26, 9, 0, tzinfo=FUSO)


def texto_do_pdf(conteudo: bytes) -> str:
    with pdfplumber.open(io.BytesIO(conteudo)) as doc:
        return "\n".join(p.extract_text() or "" for p in doc.pages)


@pytest.fixture
def s():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine, expire_on_commit=False)() as sessao:
        cp, sert = Igreja(nome="Cornélio Procópio"), Igreja(nome="Sertaneja")
        sessao.add_all([cp, sert])
        sessao.flush()
        for nome, igreja in (("Ana Lima", sert), ("Bruno Costa", cp), ("Carla Dias", cp)):
            m = Membro(nome=nome, igreja_id=igreja.id, classificacao="1. Frequente", e_membro=True)
            sessao.add(m)
            sessao.flush()
            sessao.add(FidelidadeMembro(membro_id=m.id, periodo="2026-09", tipo="dizimo", meses=10))
        sessao.add(Preferencia(chave="apelido_igreja:central", valor="Cornélio Procópio", origem="pastor"))
        sessao.commit()
        leituras.gravar(sessao, {"periodo": "2026-09", "boletim": "bim",
                                 "origem": "Power BI, atualizado em 16/10/2026",
                                 "distrito": {"geral": {"pontos": 530, "monte": "Monte Moriá"}},
                                 "igrejas": [{"nome": "Sertaneja", "indicadores": {"dizimistas": {"valor": 46},
                                                                                   "presenca_es": {"valor": 66}}}]})
        yield sessao


def test_texto_seguro_para_o_pdf():
    assert pdf._t("Comunhão — 50% “ok” 🔒") == 'Comunhão - 50% "ok" '
    assert pdf._pct(None) == "Sem dados" and pdf._pct(48.0) == "48%" and pdf._pct(5.2) == "5,2%"


def test_pdf_do_distrito_tem_as_igrejas_e_nenhum_nome_de_pessoa(s):
    d = pdf.dados_relatorio_distrito(s, AGORA.date())
    conteudo = pdf.pdf_distrito(d)
    assert conteudo.startswith(b"%PDF")
    texto = texto_do_pdf(conteudo)
    assert "Relatório mensal do distrito" in texto and "Sertaneja" in texto and "Cornélio Procópio" in texto
    assert "530 pts" in texto and "Fontes:" in texto and "Página 1/" in texto
    assert not any(nome in texto for nome in ("Ana", "Bruno", "Carla"))
    assert pdf.nome_arquivo(d).startswith("relatorio-distrito-") and pdf.nome_arquivo(d).endswith(".pdf")


def test_pdf_da_igreja(s):
    sert = s.query(Igreja).filter_by(nome="Sertaneja").one()
    d = pdf.dados_relatorio_igreja(s, sert, AGORA.date())
    texto = texto_do_pdf(pdf.pdf_igreja(d))
    assert "Relatório da igreja Sertaneja" in texto and "Dizimistas" in texto and "46%" in texto
    assert "Ana" not in texto
    assert pdf.nome_arquivo(d).startswith("relatorio-sertaneja-")


def test_banco_vazio_vira_sem_dados_e_nao_quebra():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine)() as vazio:
        texto = texto_do_pdf(pdf.pdf_distrito(pdf.dados_relatorio_distrito(vazio, AGORA.date())))
    assert "Sem dados" in texto


@pytest.mark.parametrize("frase,eh", [
    ("relatório do distrito em PDF", True),
    ("me manda o PDF do relatório de Sertaneja", True),
    ("relatorio da central em pdf", True),
    ("relatório do mês", False),          # relatório pastoral em texto (já existia)
    ("li o pdf do boletim", False),        # PDF recebido, não pedido de relatório
])
def test_entende_o_pedido(frase, eh):
    assert pedido.eh_pedido(frase) is eh


class SemIA:
    def json_chat(self, *a):
        raise AssertionError("o pedido de PDF é entendido sem a IA")


def test_pedido_no_grupo_gera_e_envia_o_arquivo(s):
    enviados = []
    ctx = Contexto(s=s, agora=AGORA, enviar_arquivo=lambda c, nome, legenda: enviados.append((c, nome, legenda)))
    r = coordenar("relatório da central em PDF", SemIA(), ctx)
    assert r.intencao == "relatorio_pdf" and "PDF acima" in r.resposta
    conteudo, nome, legenda = enviados[-1]
    assert legenda == "Relatório da igreja Cornélio Procópio" and nome.startswith("relatorio-cornelio-procopio-")
    assert "Cornélio Procópio" in texto_do_pdf(conteudo)
    coordenar("relatório do distrito em pdf", SemIA(), ctx)
    assert enviados[-1][2] == "Relatório mensal do distrito"


def test_sem_whatsapp_avisa_em_vez_de_quebrar(s):
    r = coordenar("relatório do distrito em PDF", SemIA(), Contexto(s=s, agora=AGORA))
    assert "não está disponível" in r.resposta
