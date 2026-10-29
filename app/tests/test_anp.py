import base64
from datetime import date, datetime, time

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from assessor.agentes import institucional
from assessor.agentes.base import FUSO, Contexto
from assessor.agentes.coordenador import coordenar
from assessor.anp import extracao
from assessor.canais.base import MensagemRecebida
from assessor.config import Settings
from assessor.db import Base
from assessor.models import AgendaFonte, Calendario, EventoAnp
from tests.test_agenda import AgendaFake

AGORA = datetime(2026, 10, 27, 10, 0, tzinfo=FUSO)


def pdf_simples(linhas: list[str]) -> bytes:
    """PDF mínimo válido de uma página (texto ASCII), sem dependências."""
    stream = "BT /F1 12 Tf 50 750 Td " + " ".join(f"({t}) Tj 0 -16 Td" for t in linhas) + " ET"
    objs = ["<< /Type /Catalog /Pages 2 0 R >>",
            "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
            "/Resources << /Font << /F1 5 0 R >> >> >>",
            f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream",
            "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    out, offs = "%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        offs.append(len(out))
        out += f"{i} 0 obj\n{o}\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n" + "".join(f"{o:010d} 00000 n \n" for o in offs)
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF"
    return out.encode("latin-1")


class AgendaFakeComUpdate(AgendaFake):
    def __init__(self):
        super().__init__()
        self.atualizados: list[tuple[str, str, dict]] = []

    def atualizar_evento(self, cid, eid, corpo):
        self.atualizados.append((cid, eid, corpo))
        return {"id": eid, **corpo}


class CanalPDF:
    def __init__(self, conteudo: bytes):
        self.conteudo = conteudo

    def baixar_midia_base64(self, msg):
        return base64.b64encode(self.conteudo).decode()


class IAExtracao:
    """Devolve, por página lida, os eventos programados no teste."""

    def __init__(self, eventos: list[dict]):
        self.eventos = eventos
        self.chamadas: list[tuple[str, bytes]] = []

    def json_chat_imagens(self, sistema, texto, imagens):
        self.chamadas.append((texto, imagens[0]))
        return {"eventos": self.eventos}


V1 = [
    {"titulo": "Congresso de Jovens", "data_inicio": "2026-11-13", "data_fim": "2026-11-15", "hora_inicio": None,
     "hora_fim": None, "local": "Maringá", "departamento": "Jovens", "confianca": "alta", "duvida": None},
    {"titulo": "Concílio Pastoral", "data_inicio": "2026-11-20", "data_fim": None, "hora_inicio": "08:00",
     "hora_fim": None, "local": None, "departamento": None, "confianca": "alta", "duvida": None},
    {"titulo": "Reunião de Tesoureiros", "data_inicio": "2026-11-25", "data_fim": None, "hora_inicio": "19h",
     "hora_fim": None, "local": "null", "departamento": "Tesouraria", "confianca": "baixa",
     "duvida": "horário pouco legível"},
]


@pytest.fixture
def s():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine, expire_on_commit=False)() as sessao:
        yield sessao


@pytest.fixture(autouse=True)
def dados(tmp_path, monkeypatch):
    monkeypatch.setattr(institucional, "get_settings", lambda: Settings(dados_dir=str(tmp_path)))


@pytest.fixture
def api():
    return AgendaFakeComUpdate()


def enviar_pdf(s, conteudo: bytes, nome="Agenda ANP 2026.pdf"):
    msg = MensagemRecebida(wa_id="d", chat_id="g", tipo="documento", nome_arquivo=nome, mimetype="application/pdf")
    return institucional.receber_documento(s, CanalPDF(conteudo), msg, AGORA)


def ctx(s, api, ia=None, avisos=None):
    return Contexto(s=s, agenda=api, agora=AGORA, ia=ia, avisar=(avisos.append if avisos is not None else None))


# ---------------- leitura ----------------

def test_ler_pdf_extrai_texto_e_gera_imagem_jpeg():
    paginas = extracao.ler_pdf(pdf_simples(["AGENDA ANP 2026", "13 a 15 NOV - Congresso de Jovens"]))
    assert len(paginas) == 1
    assert "Congresso de Jovens" in paginas[0].texto
    assert paginas[0].imagem_jpeg[:2] == b"\xff\xd8"


def test_detectar_ano():
    assert extracao.detectar_ano(["Calendário 2026", "Revisado em 2025", "2026"]) == 2026
    assert extracao.detectar_ano(["sem ano"], "agenda.pdf") is None


def test_interpretacao_nao_inventa_e_normaliza():
    evs = extracao.interpretar_resposta({"eventos": V1 + [
        {"titulo": "Sem data", "data_inicio": None},
        {"titulo": "Fim antes do início", "data_inicio": "2026-11-10", "data_fim": "2026-11-09", "confianca": "talvez"},
    ]}, pagina=3)
    assert [e.titulo for e in evs] == ["Congresso de Jovens", "Concílio Pastoral", "Reunião de Tesoureiros",
                                       "Fim antes do início"]
    tes = evs[2]
    assert tes.hora_inicio == time(19, 0) and tes.local == "" and tes.pagina == 3
    assert evs[3].data_fim is None and evs[3].confianca == "media"


def test_pagina_que_a_ia_nao_le_e_pulada_e_avisada():
    p = [extracao.Pagina(1, "", b"x"), extracao.Pagina(2, "", b"y"), extracao.Pagina(3, "", b"z")]

    class IA:
        respostas = [{"eventos": [V1[0]]}, {"_falha": "refusal"}, {"eventos": [V1[1]]}]

        def json_chat_imagens(self, *a):
            return self.respostas.pop(0)

    falhas = []
    evs = extracao.extrair_eventos(p, IA(), 2026, falhas=falhas)
    assert [e.titulo for e in evs] == ["Congresso de Jovens", "Concílio Pastoral"] and falhas == [2]


def test_mesmo_evento_em_duas_paginas_fica_a_leitura_mais_confiavel():
    p = [extracao.Pagina(1, "", b"x"), extracao.Pagina(2, "", b"y")]

    class IA:
        respostas = [{"eventos": [dict(V1[1], confianca="baixa", duvida="borrado")]}, {"eventos": [V1[1]]}]

        def json_chat_imagens(self, *a):
            return self.respostas.pop(0)

    evs = extracao.extrair_eventos(p, IA(), 2026)
    assert len(evs) == 1 and evs[0].confianca == "alta" and evs[0].pagina == 2


# ---------------- fluxo completo ----------------

def processar_v1(s, api, avisos=None):
    assert "É o *calendário de eventos da ANP* ou o seu *itinerário pastoral*?" in enviar_pdf(s, pdf_simples(["AGENDA 2026"])).resposta
    ia = IAExtracao(V1)
    r = coordenar("anp", None, ctx(s, api, ia, avisos))
    return r, ia


def test_pdf_so_e_lido_depois_do_sim_e_nada_vai_para_agenda_antes_do_segundo_sim(s, api):
    avisos = []
    r, ia = processar_v1(s, api, avisos)
    assert avisos and "Lendo o PDF" in avisos[0]
    assert "AGENDA 2026" in ia.chamadas[0][0] and ia.chamadas[0][1][:2] == b"\xff\xd8"
    assert "encontrei *3 eventos* de 2026" in r.resposta
    assert "✅ 2 novos com leitura confiável" in r.resposta and "🔎 1 pra você revisar" in r.resposta
    assert "📅 0 já estão no seu Google" in r.resposta
    assert "Reunião de Tesoureiros — horário pouco legível" in r.resposta
    assert api.criados == []  # nada no Google ainda


def test_segundo_sim_coloca_so_os_confiaveis_no_calendario_anp(s, api):
    processar_v1(s, api)
    r = coordenar("sim", None, ctx(s, api))
    assert "2 criados" in r.resposta and "1 pra revisar" in r.resposta
    anp = s.scalar(select(Calendario).where(Calendario.chave == "anp")).google_id
    corpos = {c["summary"]: c for cid, c in api.criados if cid == anp}
    assert set(corpos) == {"Congresso de Jovens", "Concílio Pastoral"}
    cong = corpos["Congresso de Jovens"]
    assert cong["start"] == {"date": "2026-11-13"} and cong["end"] == {"date": "2026-11-16"}  # 3 dias inteiros
    assert cong["location"] == "Maringá" and "Departamento: Jovens" in cong["description"]
    conc = corpos["Concílio Pastoral"]
    assert conc["start"]["dateTime"] == conc["end"]["dateTime"] == "2026-11-20T08:00:00"  # sem término: não inventa
    assert "término não informado" in conc["description"]


def test_revisar_validar_e_ignorar(s, api):
    processar_v1(s, api)
    coordenar("sim", None, ctx(s, api))
    tes = s.scalar(select(EventoAnp).where(EventoAnp.titulo == "Reunião de Tesoureiros"))
    assert f"#{tes.id}" in coordenar("revisar anp", None, ctx(s, api)).resposta
    r = coordenar(f"validar {tes.id}", None, ctx(s, api))
    assert "1 criados" in r.resposta
    assert "Não tem nada" in coordenar("revisar anp", None, ctx(s, api)).resposta
    assert "Não achei" in coordenar(f"ignorar {tes.id}", None, ctx(s, api)).resposta


def test_ignorar_descarta_sem_enviar(s, api):
    processar_v1(s, api)
    tes = s.scalar(select(EventoAnp).where(EventoAnp.titulo == "Reunião de Tesoureiros"))
    assert "descartei 1" in coordenar(f"ignorar {tes.id}", None, ctx(s, api)).resposta
    assert s.get(EventoAnp, tes.id).status == "ignorado"


def test_mesmo_pdf_reenviado_nao_e_lido_de_novo(s, api):
    processar_v1(s, api)
    assert "já li" in enviar_pdf(s, pdf_simples(["AGENDA 2026"])).resposta


def test_nova_versao_atualiza_alterados_e_nao_cancela_ausentes(s, api):
    processar_v1(s, api)
    coordenar("sim", None, ctx(s, api))
    criados_v1 = {c["summary"]: i for i, (_, c) in enumerate(api.criados)}

    v2 = [dict(V1[0]),  # igual
          dict(V1[1], data_inicio="2026-11-27"),  # concílio mudou de data
          {"titulo": "Batismo da Primavera", "data_inicio": "2026-12-05", "confianca": "alta"}]  # novo
    enviar_pdf(s, pdf_simples(["AGENDA 2026 - REVISADA"]), "Agenda ANP 2026 v2.pdf")
    r = coordenar("é a agenda da associação", None, ctx(s, api, IAExtracao(v2)))
    assert "Comparando com a versão 1: *1 novos*, *1 alterados*, 1 iguais" in r.resposta
    assert "Concílio Pastoral: 20/11 08:00 → 27/11 08:00" in r.resposta
    assert "Reunião de Tesoureiros" in r.resposta and "*Não cancelei nada*" in r.resposta

    r = coordenar("sim", None, ctx(s, api))
    assert "1 criados, 1 atualizados, 1 já estavam certos" in r.resposta
    assert [c["summary"] for _, _, c in api.atualizados] == ["Concílio Pastoral"]
    eid_original = f"ev-{criados_v1['Concílio Pastoral'] + 1}"
    assert api.atualizados[0][1] == eid_original  # mesmo evento do Google, não um novo
    assert api.criados[-1][1]["summary"] == "Batismo da Primavera"
    assert s.scalar(select(AgendaFonte).order_by(AgendaFonte.versao.desc())).versao == 2


def test_agenda_do_ano_seguinte_nao_e_comparada_com_a_do_ano_anterior(s, api):
    """A agenda de 2027 é um período novo: os eventos de 2026 não aparecem como "não encontrados" (28/10/2026)."""
    processar_v1(s, api)
    coordenar("sim", None, ctx(s, api))
    v2027 = [{"titulo": "Missão Calebe", "data_inicio": "2027-01-16", "data_fim": "2027-01-30", "confianca": "alta"}]
    enviar_pdf(s, pdf_simples(["AGENDA 2027"]), "Agenda ANP 2027.pdf")
    r = coordenar("é a agenda da associação", None, ctx(s, api, IAExtracao(v2027))).resposta
    assert "encontrei *1 eventos* de 2027" in r
    assert "Comparando" not in r and "Não cancelei" not in r


def test_agenda_anp_lista_proximos_eventos(s, api):
    processar_v1(s, api)
    coordenar("sim", None, ctx(s, api))
    r = coordenar("calendário de eventos", None, ctx(s, api)).resposta
    assert r.startswith("*Calendário de eventos — ANP e distrito — próximos 60 dias*")
    assert r.count("Congresso de Jovens") == 1  # PDF e Google juntos, sem repetir
    assert "13/11–15/11 Congresso de Jovens @ Maringá" in r
    assert "25/11 19:00 Reunião de Tesoureiros 🔎" in r  # vem do PDF, ainda não está no calendário
    assert r.index("Congresso") < r.index("Concílio") < r.index("Tesoureiros")  # tudo em ordem de data


def test_sem_pdf_ainda(s, api):
    sem_google = Contexto(s=s, agenda=None, agora=AGORA)
    assert "me manda o pdf" in coordenar("calendário de eventos", None, sem_google).resposta.lower()


def test_validacao_com_agenda_desconectada_guarda_para_depois(s, api):
    processar_v1(s, api)
    tes = s.scalar(select(EventoAnp).where(EventoAnp.titulo == "Reunião de Tesoureiros"))
    r = coordenar(f"validar {tes.id}", None, Contexto(s=s, agenda=None, agora=AGORA))
    assert "Marquei 1 como validados" in r.resposta and s.get(EventoAnp, tes.id).status == "validado"


def test_datas_preservadas(s, api):
    processar_v1(s, api)
    cong = s.scalar(select(EventoAnp).where(EventoAnp.titulo == "Congresso de Jovens"))
    assert (cong.data_inicio, cong.data_fim) == (date(2026, 11, 13), date(2026, 11, 15))
