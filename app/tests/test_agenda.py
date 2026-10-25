from datetime import date, datetime, timedelta

import pytest
from cryptography.fernet import Fernet
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from assessor import confirmacoes
from assessor.agenda import servico
from assessor.agenda.rotina_padrao import CALENDARIOS
from assessor.agentes.base import FUSO, Contexto, tratamento
from assessor.agentes.coordenador import coordenar
from assessor.db import Base
from assessor.models import Calendario, ConfirmacaoPendente, RotinaItem

# terça-feira, 27/10/2026, 10:00
AGORA = datetime(2026, 10, 27, 10, 0, tzinfo=FUSO)


class AgendaFake:
    def __init__(self):
        self.calendarios = [{"id": "primary", "summary": "eu@gmail.com", "primary": True, "accessRole": "owner"},
                            {"id": "feriados", "summary": "Feriados", "accessRole": "reader"}]
        self.eventos: dict[str, list[dict]] = {"primary": [], "feriados": []}
        self.criados: list[tuple[str, dict]] = []

    def listar_calendarios(self):
        return list(self.calendarios)

    def criar_calendario(self, nome, fuso):
        cid = f"cal-{len(self.calendarios)}"
        self.calendarios.append({"id": cid, "summary": nome, "accessRole": "owner"})
        self.eventos[cid] = []
        return {"id": cid}

    def listar_eventos(self, cid, inicio, fim):
        out = []
        for e in self.eventos.get(cid, []):
            ini = datetime.fromisoformat(e["start"]["dateTime"]) if "dateTime" in e["start"] else None
            if ini is not None and ini.tzinfo is None:  # evento criado pelo robô: horário local + timeZone
                ini = ini.replace(tzinfo=FUSO)
            if ini is None or inicio <= ini < fim:
                out.append(e)
        return out

    def criar_evento(self, cid, corpo):
        self.criados.append((cid, corpo))
        self.eventos.setdefault(cid, []).append(corpo)
        return {"id": f"ev-{len(self.criados)}", **corpo}


def ev(titulo, ini, fim):
    return {"summary": titulo, "start": {"dateTime": ini}, "end": {"dateTime": fim}}


class IAFake:
    def __init__(self, *respostas):
        self.respostas = list(respostas)

    def json_chat(self, sistema, usuario):
        return self.respostas.pop(0)


@pytest.fixture
def s():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine, expire_on_commit=False)() as sessao:
        yield sessao


@pytest.fixture
def api():
    return AgendaFake()


def ctx(s, api, agora=AGORA):
    return Contexto(s=s, agenda=api, agora=agora)


# ---------------- consulta e conflitos ----------------

def test_consulta_amanha_lista_eventos_e_ignora_calendarios_de_terceiros(s, api):
    api.eventos["primary"] = [ev("Comissão", "2026-10-28T15:00:00-03:00", "2026-10-28T16:00:00-03:00")]
    api.eventos["feriados"] = [ev("Feriado X", "2026-10-28T00:00:00-03:00", "2026-10-28T23:00:00-03:00")]
    ia = IAFake({"intencao": "agenda"}, {"acao": "consultar", "inicio": "2026-10-28", "fim": "2026-10-28"})
    r = coordenar("o que tenho amanhã?", ia, ctx(s, api))
    assert "*Quarta, 28/10*" in r.resposta
    assert "15:00–16:00 Comissão" in r.resposta
    assert "Feriado X" not in r.resposta


def test_mesmo_evento_em_varios_calendarios_aparece_uma_vez(api):
    api.calendarios.append({"id": "igreja", "summary": "Igreja", "accessRole": "writer"})
    dup = ev("Escola de Evangelismo", "2026-10-28T08:00:00-03:00", "2026-10-28T17:00:00-03:00")
    api.eventos["primary"] = [dup]
    api.eventos["igreja"] = [dict(dup)]
    inicio = datetime(2026, 10, 28, tzinfo=FUSO)
    eventos = servico.eventos_periodo(api, inicio, inicio + timedelta(1))
    assert [e.titulo for e in eventos] == ["Escola de Evangelismo"]
    assert servico.conflitos(eventos) == []  # não é conflito consigo mesmo


def test_dia_sem_compromissos_diz_nada_marcado(s, api):
    ia = IAFake({"intencao": "agenda"}, {"acao": "consultar", "inicio": "2026-10-29", "fim": "2026-10-29"})
    assert "nada marcado" in coordenar("e quinta?", ia, ctx(s, api)).resposta


def test_conflitos_sao_detectados_e_nao_resolvidos():
    a = servico.Evento("Visitas", datetime(2026, 10, 27, 18, tzinfo=FUSO), datetime(2026, 10, 27, 20, tzinfo=FUSO),
                       False, "Visitas")
    b = servico.Evento("Mentoria", datetime(2026, 10, 27, 19, 30, tzinfo=FUSO),
                       datetime(2026, 10, 27, 20, 30, tzinfo=FUSO), False, "Reuniões")
    c = servico.Evento("Culto", datetime(2026, 10, 27, 20, 30, tzinfo=FUSO), datetime(2026, 10, 27, 21, tzinfo=FUSO),
                       False, "Rotina")
    assert servico.conflitos([a, b, c]) == [(a, b)]  # encostar (20:30) não é conflito
    texto = servico.formatar([a, b, c], a.inicio.date(), a.inicio.date())
    assert "ter 19:30–20:00: Visitas × Mentoria" in texto
    assert "Não mudo nada sem você pedir" in texto


def test_dia_inteiro_e_livre_nao_geram_conflito():
    dia = servico.Evento("Folga", datetime(2026, 10, 26, tzinfo=FUSO), datetime(2026, 10, 27, tzinfo=FUSO), True, "P")
    x = servico.Evento("Algo", datetime(2026, 10, 26, 9, tzinfo=FUSO), datetime(2026, 10, 26, 10, tzinfo=FUSO),
                       False, "P")
    livre = servico.Evento("Lembrete", datetime(2026, 10, 26, 9, tzinfo=FUSO), datetime(2026, 10, 26, 10, tzinfo=FUSO),
                           False, "P", ocupado=False)
    assert servico.conflitos([dia, x, livre]) == []


# ---------------- criação com confirmação ----------------

def criar_reuniao(s, api, ini="2026-10-29T15:00", fim="2026-10-29T16:00"):
    ia = IAFake({"intencao": "agenda"}, {"acao": "criar", "inicio": ini, "fim": fim, "titulo": "Reunião da comissão",
                                         "calendario": "reunioes", "local": "Igreja Central"})
    return coordenar("marca reunião da comissão quinta 15h na Central", ia, ctx(s, api))


def test_criar_evento_pede_confirmacao_e_nao_cria_antes(s, api):
    r = criar_reuniao(s, api)
    assert "Posso marcar?" in r.resposta and "quinta, 29/10, 15:00–16:00" in r.resposta
    assert api.criados == []
    assert s.scalar(select(ConfirmacaoPendente)).acao == "criar_evento"


def test_sim_cria_no_calendario_certo(s, api):
    criar_reuniao(s, api)
    r = coordenar("Sim!", None, ctx(s, api))
    assert "Pronto, marquei" in r.resposta
    cid, corpo = api.criados[-1]
    reunioes = s.scalar(select(Calendario).where(Calendario.chave == "reunioes"))
    assert cid == reunioes.google_id
    assert corpo["summary"] == "Reunião da comissão" and corpo["location"] == "Igreja Central"
    assert corpo["start"]["timeZone"] == "America/Sao_Paulo"
    # um segundo "sim" não cria de novo
    coordenar("sim", IAFake({"intencao": "conversa", "resposta": "?"}), ctx(s, api))
    assert len([c for c in api.criados if c[1].get("summary") == "Reunião da comissão"]) == 1


def test_nao_cancela(s, api):
    criar_reuniao(s, api)
    assert coordenar("não", None, ctx(s, api)).resposta == "Beleza, não fiz nada."
    assert api.criados == []


def test_confirmacao_expira(s, api):
    criar_reuniao(s, api)
    depois = AGORA + timedelta(hours=1)
    r = coordenar("sim", IAFake({"intencao": "conversa", "resposta": "Oi!"}), ctx(s, api, depois))
    assert r.resposta == "Oi!" and api.criados == []


def test_criar_avisa_choque_de_horario(s, api):
    api.eventos["primary"] = [ev("Visita", "2026-10-29T15:30:00-03:00", "2026-10-29T16:30:00-03:00")]
    assert "Bate com: Visita (15:30–16:30)" in criar_reuniao(s, api).resposta


def test_criar_sem_horario_pergunta_em_vez_de_inventar(s, api):
    r = criar_reuniao(s, api, ini="2026-10-29", fim="")
    assert "Que dia e horário" in r.resposta
    assert s.scalar(select(ConfirmacaoPendente)) is None


def test_criar_no_passado_e_recusado(s, api):
    assert "já passou" in criar_reuniao(s, api, ini="2026-10-26T15:00", fim="2026-10-26T16:00").resposta


def test_nao_cria_no_calendario_oficial_anp_pelo_chat(s, api):
    ia = IAFake({"intencao": "agenda"}, {"acao": "criar", "inicio": "2026-10-29T15:00", "fim": "2026-10-29T16:00",
                                         "titulo": "Evento", "calendario": "anp"})
    coordenar("marca", ia, ctx(s, api))
    assert s.scalar(select(ConfirmacaoPendente)).payload["calendario"] == "reunioes"


# ---------------- calendários e rotina ----------------

def test_garantir_calendarios_nao_duplica(s, api):
    servico.garantir_calendarios(s, api)
    n = len(api.calendarios)
    servico.garantir_calendarios(s, api)
    assert len(api.calendarios) == n == 2 + len(CALENDARIOS)


def test_rotina_proposta_cria_recorrentes_sem_condicionais_e_sem_duplicar(s, api):
    r = coordenar("rotina", None, ctx(s, api))
    assert "mentoria (19:30)" in r.resposta and "Responde *sim*" in r.resposta
    fixos = s.scalars(select(RotinaItem).where(~RotinaItem.condicional)).all()

    r = coordenar("sim", None, ctx(s, api))
    assert f"Coloquei {len(fixos)} compromissos" in r.resposta
    corpos = [c for _, c in api.criados]
    assert len(corpos) == len(fixos)
    assert all(c["recurrence"][0].startswith("RRULE:FREQ=WEEKLY;BYDAY=") for c in corpos)
    titulos = [c["summary"] for c in corpos]
    assert "Pequenos grupos ou reunião de jovens" not in titulos  # condicional
    folga = next(c for c in corpos if c["summary"].startswith("Folga"))
    assert folga["start"] == {"date": "2026-11-02"}  # próxima segunda, dia inteiro
    mentoria = next(c for c in corpos if c["summary"] == "Mentoria de líderes")
    assert mentoria["start"]["dateTime"] == "2026-10-27T19:30:00"  # terça de hoje

    assert "já está toda na agenda" in coordenar("rotina", None, ctx(s, api)).resposta
    assert len(api.criados) == len(fixos)


def test_resumo_do_dia(s, api):
    api.eventos["primary"] = [ev("Indicadores", "2026-10-27T08:00:00-03:00", "2026-10-27T12:00:00-03:00")]
    r = coordenar("resumo", None, ctx(s, api))
    assert r.resposta.startswith(f"Bom dia, {tratamento()}!") and "08:00–12:00 Indicadores" in r.resposta


def test_resumo_dia_livre(s, api):
    assert "a agenda está livre" in coordenar("resumo", None, ctx(s, api)).resposta


def test_confirmacao_classifica_respostas():
    assert confirmacoes.classificar_resposta("Pode sim!") == "sim"
    assert confirmacoes.classificar_resposta("Não.") == "nao"
    assert confirmacoes.classificar_resposta("sim, mas muda para 16h") is None


# ---------------- segurança ----------------

def test_tokens_sao_cifrados(monkeypatch):
    from assessor import seguranca
    from assessor.config import get_settings

    get_settings.cache_clear()
    monkeypatch.setenv("SECRET_KEY", Fernet.generate_key().decode())
    try:
        cifrado = seguranca.cifrar("refresh-token-secreto")
        assert "refresh-token-secreto" not in cifrado
        assert seguranca.decifrar(cifrado) == "refresh-token-secreto"
    finally:
        get_settings.cache_clear()


def test_tratamento_usa_nome_do_pastor(monkeypatch):

    from assessor.config import get_settings

    get_settings.cache_clear()
    monkeypatch.setenv("PASTOR_NOME", "Eduardo")
    try:
        assert tratamento() == "pastor Eduardo"
    finally:
        get_settings.cache_clear()
    monkeypatch.delenv("PASTOR_NOME")
    assert tratamento() == "pastor"
    get_settings.cache_clear()


def test_dados_da_agenda_por_dia_para_o_aplicativo():
    import json
    a = servico.Evento("Visitas", datetime(2026, 10, 27, 18, tzinfo=FUSO), datetime(2026, 10, 27, 20, tzinfo=FUSO),
                       False, "Visitas")
    b = servico.Evento("Mentoria", datetime(2026, 10, 27, 19, 30, tzinfo=FUSO),
                       datetime(2026, 10, 27, 20, 30, tzinfo=FUSO), False, "Reuniões")
    folga = servico.Evento("Folga", datetime(2026, 10, 28, tzinfo=FUSO), datetime(2026, 10, 29, tzinfo=FUSO), True, "P")
    d = servico.dados_por_dia([a, b, folga], date(2026, 10, 27), date(2026, 10, 29), {date(2026, 10, 29): "viagem"})
    json.dumps(d)  # o aplicativo recebe exatamente isto
    assert [len(x["eventos"]) for x in d["dias"]] == [2, 1, 0] and d["dias"][2]["pausa"] == "viagem"
    assert d["dias"][1]["eventos"][0] == {"titulo": "Folga", "inicio": "2026-10-28T00:00:00-03:00",
                                          "fim": "2026-10-29T00:00:00-03:00", "dia_inteiro": True,
                                          "calendario": "P", "ocupado": True}
    assert d["conflitos"] == [{"a": "Visitas", "b": "Mentoria", "dia_semana": 1,
                               "inicio": "2026-10-27T19:30:00-03:00", "fim": "2026-10-27T20:00:00-03:00"}]
    assert "• nada marcado" not in servico.formatar([a, b, folga], date(2026, 10, 27), date(2026, 10, 29),
                                                    {date(2026, 10, 29): "viagem"})  # dia pausado não é "vazio"
