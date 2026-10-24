from datetime import date, datetime, time
from decimal import Decimal

import httpx
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from assessor import agendador
from assessor.agentes import registro
from assessor.agentes.base import FUSO, Contexto
from assessor.agentes.coordenador import coordenar
from assessor.config import Settings
from assessor.db import Base
from assessor.models import Mensagem, Registro
from tests.test_agenda import AgendaFake

PLANILHA = "planilha-123"
AGORA = datetime(2026, 10, 27, 14, 35, 50, tzinfo=FUSO)


class PlanilhaFake:
    def __init__(self, falhar: Exception | None = None):
        self.linhas: list[list] = []
        self.falhar = falhar

    def acrescentar_linha(self, pid, valores):
        assert pid == PLANILHA
        if self.falhar:
            raise self.falhar
        self.linhas.append(valores)


class IA:
    """1ª chamada: coordenador classifica; 2ª: extração do registro."""

    def __init__(self, extracao: dict):
        self.respostas = [{"intencao": "registro"}, extracao]

    def json_chat(self, sistema, usuario):
        return self.respostas.pop(0)


@pytest.fixture
def s():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine, expire_on_commit=False)() as sessao:
        yield sessao


@pytest.fixture(autouse=True)
def cfg(monkeypatch):
    monkeypatch.setattr(registro, "get_settings", lambda: Settings(google_planilha_id=PLANILHA))


def anotar(s, texto, extracao, planilha=None, origem="texto"):
    return coordenar(texto, IA(extracao), Contexto(s=s, agora=AGORA, planilha=planilha, origem=origem))


def test_gasto_vai_pro_banco_e_pra_planilha_e_confirma(s):
    p = PlanilhaFake()
    r = anotar(s, "gastei 30 de gasolina", {"tipo": "gasto", "descricao": "gasolina", "valor": 30,
                                             "categoria": "combustível"}, p)
    assert r.resposta == "Anotado! 💸 Gasto: gasolina — R$ 30,00 (combustível)."
    reg = s.scalar(select(Registro))
    assert (reg.tipo, reg.valor, reg.categoria, reg.planilha_status) == ("gasto", Decimal("30.00"), "combustível",
                                                                         "enviado")
    assert p.linhas == [["27/10/2026", "14:35", "gasto", "gasolina", 30.0, "combustível", "texto",
                         "gastei 30 de gasolina"]]


def test_salario_por_audio(s):
    p = PlanilhaFake()
    r = anotar(s, "recebi o salário, cinco mil", {"tipo": "ganho", "descricao": "salário de outubro",
                                                   "valor": "5.000,00", "categoria": "salário"}, p, origem="audio")
    assert r.resposta == "Anotado! 💵 Ganho: salário de outubro — R$ 5.000,00 (salário)."
    assert p.linhas[0][2:7] == ["ganho", "salário de outubro", 5000.0, "salário", "audio"]


def test_categoria_invalida_vira_outros_e_ideia_nao_tem_categoria(s):
    anotar(s, "comprei um troço", {"tipo": "gasto", "descricao": "troço", "valor": 10, "categoria": "xyz"},
           PlanilhaFake())
    r = anotar(s, "ideia: série sobre família", {"tipo": "ideia", "descricao": "série sobre família",
                                                  "categoria": "lazer"}, PlanilhaFake())
    assert r.resposta == "Anotado! 💡 Ideia: série sobre família."
    assert s.scalars(select(Registro.categoria).order_by(Registro.id)).all() == ["outros", ""]


def test_tipos_antigos_viram_anotacao(s):
    r = anotar(s, "vendi 10", {"tipo": "venda", "descricao": "x", "valor": 10}, PlanilhaFake())
    assert r.resposta.startswith("Anotado! 🗒️ Anotação: x")


def test_gasto_sem_valor_avisa(s):
    r = anotar(s, "paguei a luz", {"tipo": "gasto", "descricao": "conta de luz", "valor": 0,
                                    "categoria": "moradia"}, PlanilhaFake())
    assert "Não peguei o valor" in r.resposta


def test_valores_em_reais():
    assert registro.brl(Decimal("1500")) == "R$ 1.500,00"
    assert registro._valor("1.234,56") == Decimal("1234.56")
    assert registro._valor("R$ 30,5") == Decimal("30.50")
    assert registro._valor(1500) == Decimal("1500.00")
    assert registro._valor(12.5) == Decimal("12.50")
    assert registro._valor("abc") == Decimal(0) and registro._valor(None) == Decimal(0)


def test_planilha_fora_do_ar_nao_perde_o_registro_e_reenvia_depois(s):
    quebrada = PlanilhaFake(falhar=httpx.ConnectError("sem rede"))
    r = anotar(s, "gastei 10", {"tipo": "gasto", "descricao": "pão", "valor": 10}, quebrada)
    assert "Anotado!" in r.resposta and "Tento de novo no próximo registro" in r.resposta
    assert s.scalar(select(Registro)).planilha_status == "pendente"

    boa = PlanilhaFake()
    anotar(s, "gastei 20", {"tipo": "gasto", "descricao": "almoço", "valor": 20}, boa)
    assert [l[3] for l in boa.linhas] == ["pão", "almoço"]  # o pendente vai primeiro, na ordem
    assert set(s.scalars(select(Registro.planilha_status))) == {"enviado"}


def test_sem_permissao_na_planilha_pede_reconectar(s):
    resp = httpx.Response(403, request=httpx.Request("POST", "https://x"))
    erro = httpx.HTTPStatusError("403 Forbidden", request=resp.request, response=resp)
    r = anotar(s, "gastei 10", {"tipo": "gasto", "descricao": "pão", "valor": 10}, PlanilhaFake(falhar=erro))
    assert "conectar agenda" in r.resposta


def test_google_desconectado_guarda_no_banco(s):
    r = anotar(s, "gastei 10", {"tipo": "gasto", "descricao": "pão", "valor": 10}, None)
    assert "Google não conectado" in r.resposta
    assert s.scalar(select(Registro)).planilha_status == "pendente"


# ---------------- resumo ----------------

def semear(s):
    for dia, tipo, desc, valor, cat in [
        (date(2026, 10, 5), "ganho", "salário", 5000, "salário"),
        (date(2026, 10, 5), "gasto", "dízimo", 500, "dízimo e ofertas"),
        (date(2026, 10, 10), "gasto", "mercado", 800, "alimentação"),
        (date(2026, 10, 26), "gasto", "gasolina", 150, "transporte"),
        (date(2026, 10, 26), "gasto", "farmácia", 45, "saúde"),
        (date(2026, 10, 26), "ganho", "reembolso", 200, "reembolso"),
        (date(2026, 10, 26), "tarefa", "ligar pro ancião", 0, ""),
        (date(2026, 10, 27), "gasto", "hoje", 999, "outros"),
        (date(2026, 9, 30), "gasto", "setembro", 777, "outros"),
    ]:
        s.add(Registro(data=dia, hora=time(10), tipo=tipo, descricao=desc, valor=Decimal(valor), categoria=cat))
    s.commit()


def test_resumo_traz_ontem_e_mes_ate_ontem(s):
    semear(s)
    texto = registro.resumo_de_ontem(s, date(2026, 10, 27))
    assert "📊 *Ontem (26/10)*: entrou R$ 200,00 · saiu R$ 195,00" in texto
    assert "• 💸 gasolina — R$ 150,00" in texto and "• 💵 reembolso — R$ 200,00" in texto
    assert "📝 Tarefas:\n• ligar pro ancião" in texto
    assert "📅 *Outubro até 26/10*: ganhos R$ 5.200,00 · gastos R$ 1.495,00 · saldo *R$ 3.705,00*" in texto
    assert "Onde mais saiu: alimentação R$ 800,00, dízimo e ofertas R$ 500,00, transporte R$ 150,00" in texto
    assert "999" not in texto and "777" not in texto  # hoje e mês anterior não entram


def test_no_dia_primeiro_mostra_o_mes_anterior_fechado(s):
    semear(s)
    texto = registro.resumo_de_ontem(s, date(2026, 10, 1))
    assert "📅 *Setembro (fechado)*: ganhos R$ 0,00 · gastos R$ 777,00" in texto


def test_comando_resumo_junta_agenda_e_financas(s):
    semear(s)
    r = coordenar("resumo", None, Contexto(s=s, agenda=AgendaFake(), agora=AGORA))
    assert r.resposta.startswith("Bom dia") and "a agenda está livre" in r.resposta and "saldo" in r.resposta


def test_resumo_sem_agenda_mas_com_registros(s):
    semear(s)
    r = coordenar("resumo", None, Contexto(s=s, agenda=None, agora=AGORA))
    assert r.resposta.startswith("Bom dia") and "Outubro até 26/10" in r.resposta


def test_agendador_envia_resumo_mesmo_sem_agenda(s, monkeypatch):
    semear(s)
    enviados = []
    monkeypatch.setattr(agendador, "get_settings", lambda: Settings(grupo_id="g"))
    monkeypatch.setattr("assessor.processamento.enviar", lambda sess, canal, chat, texto: enviados.append(texto))

    class Fabrica:
        def __call__(self):
            return self

        def __enter__(self):
            return s

        def __exit__(self, *a):
            return False

    monkeypatch.setattr(agendador.resumo, "texto_resumo",
                        lambda ctx: registro.resumo_de_ontem(ctx.s, date(2026, 10, 27)) or None)
    enviar = lambda agora: agendador.enviar_resumo_diario(Fabrica(), None, lambda sess: None, agora)  # noqa: E731

    assert enviar(datetime(2026, 10, 27, 6, 0, tzinfo=FUSO)) == "pulado:fora_do_horario"  # antes das 06:30
    # PC acordou às 08:44: ainda manda o resumo da manhã
    assert enviar(datetime(2026, 10, 27, 8, 44, tzinfo=FUSO)) == "enviado"
    assert "saldo" in enviados[0]
    assert enviar(datetime(2026, 10, 27, 8, 49, tzinfo=FUSO)) == "pulado:ja_enviado"  # uma vez por dia
    assert enviar(datetime(2026, 10, 28, 15, 0, tzinfo=FUSO)) == "pulado:fora_do_horario"  # tarde demais
    assert enviar(datetime(2026, 10, 28, 6, 30, tzinfo=FUSO)) == "enviado"  # dia seguinte, de novo
    assert len(enviados) == 2


def test_pergunta_sobre_o_mes_responde_com_dados_ate_hoje(s):
    semear(s)

    class IAFinancas:
        def json_chat(self, sistema, usuario):
            return {"intencao": "financas"}

    r = coordenar("quanto gastei esse mês?", IAFinancas(), Contexto(s=s, agora=AGORA))
    assert "📅 *Outubro até 27/10*: ganhos R$ 5.200,00 · gastos R$ 2.494,00" in r.resposta  # hoje incluído
    assert "outros R$ 999,00" in r.resposta


def test_pergunta_sobre_o_mes_sem_dados(s):
    class IAFinancas:
        def json_chat(self, sistema, usuario):
            return {"intencao": "financas"}

    assert "Ainda não tenho" in coordenar("quanto gastei?", IAFinancas(), Contexto(s=s, agora=AGORA)).resposta


def test_registro_guarda_mensagem_de_origem(s):
    m = Mensagem(wa_id="W1", direcao="entrada", texto="gastei 5")
    s.add(m)
    s.commit()
    ctx = Contexto(s=s, agora=AGORA, planilha=PlanilhaFake(), mensagem_id=m.id)
    coordenar("gastei 5", IA({"tipo": "gasto", "descricao": "bala", "valor": 5}), ctx)
    assert s.scalar(select(Registro)).mensagem_id == m.id
