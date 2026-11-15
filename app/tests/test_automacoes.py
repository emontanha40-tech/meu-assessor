import json
from datetime import datetime, timedelta

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from assessor import agendador, automacoes, automacoes_whatsapp
from assessor.agentes.base import FUSO, Contexto
from assessor.agentes.coordenador import coordenar
from assessor.db import Base
from assessor.models import ExecucaoAutomacao

MANHA = datetime(2026, 10, 26, 7, 0, tzinfo=FUSO)


@pytest.fixture
def fabrica():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    yield sessionmaker(bind=engine, expire_on_commit=False)
    automacoes.registrar(None, {}, None)


def execucoes(fabrica, codigo="resumo_diario"):
    with fabrica() as s:
        return list(s.scalars(select(ExecucaoAutomacao).where(ExecucaoAutomacao.codigo == codigo)
                              .order_by(ExecucaoAutomacao.id)))


def quebra():
    raise RuntimeError("Google fora do ar")


def test_sucesso_fica_registrado_e_checagem_vazia_nao(fabrica):
    assert automacoes.executar(fabrica, "resumo_diario", lambda: "enviado", MANHA) == "enviado"
    assert automacoes.executar(fabrica, "resumo_diario", lambda: "pulado:ja_enviado", MANHA) == "pulado:ja_enviado"
    ex = execucoes(fabrica)
    assert len(ex) == 1 and (ex[0].status, ex[0].resultado, ex[0].tentativa) == ("sucesso", "enviado", 1)


def test_falha_tenta_ate_tres_vezes_com_intervalo_e_avisa_uma_vez(fabrica):
    avisos = []
    rodar = lambda quando: automacoes.executar(fabrica, "resumo_diario", quebra, quando, avisar=avisos.append)
    assert rodar(MANHA) == "falha:RuntimeError: falha operacional"
    assert rodar(MANHA + timedelta(minutes=5)) == "pulado:aguardando_nova_tentativa"  # espera 10 min
    rodar(MANHA + timedelta(minutes=10))
    assert avisos == []
    rodar(MANHA + timedelta(minutes=20))  # terceira falha: desiste e avisa
    assert len(avisos) == 1 and "falhou 3 vezes hoje" in avisos[0] and "reexecutar resumo" in avisos[0]
    assert rodar(MANHA + timedelta(minutes=30)) == "pulado:limite_de_tentativas"
    ex = execucoes(fabrica)
    assert [e.tentativa for e in ex] == [1, 2, 3] and all(e.status == "falha" for e in ex)
    assert "RuntimeError" in ex[0].erro  # o detalhe do erro fica guardado
    assert len(avisos) == 1  # não repete o aviso
    # no dia seguinte volta a tentar normalmente
    assert automacoes.executar(fabrica, "resumo_diario", lambda: "enviado", MANHA + timedelta(days=1)) == "enviado"


def test_pausada_nao_roda_e_retomar_volta(fabrica):
    chamadas = []
    with fabrica() as s:
        assert "Pausei a automação *Resumo diário*" in automacoes.pausar(s, "resumo_diario", "férias")
    r = automacoes.executar(fabrica, "resumo_diario", lambda: chamadas.append(1) or "enviado", MANHA)
    assert r == "pulado:pausada" and chamadas == []
    with fabrica() as s:
        automacoes.retomar(s, "resumo_diario")
    assert automacoes.executar(fabrica, "resumo_diario", lambda: "enviado", MANHA) == "enviado"


def test_nao_roda_duas_vezes_ao_mesmo_tempo(fabrica):
    de_dentro = []

    def tarefa():  # enquanto roda, outra chamada (ex.: reexecutar do pastor) não pode começar
        de_dentro.append(automacoes.executar(fabrica, "resumo_diario", lambda: "enviado", MANHA, origem="manual"))
        return "enviado"
    assert automacoes.executar(fabrica, "resumo_diario", tarefa, MANHA) == "enviado"
    assert de_dentro == ["pulado:em_andamento"]
    assert [e.status for e in execucoes(fabrica)] == ["sucesso"]  # só uma execução gravada


def test_uma_automacao_com_erro_nao_impede_as_outras(fabrica):
    feitas = []
    lista = {"pausas_rotina": lambda forcar=False: quebra(),
             "resumo_diario": lambda forcar=False: feitas.append("resumo") or "enviado"}
    r = agendador.rodar_manha(fabrica, lista)
    assert r["pausas_rotina"].startswith("falha:") and r["resumo_diario"] == "enviado" and feitas == ["resumo"]


def test_painel_em_dados_e_no_grupo(fabrica):
    automacoes.executar(fabrica, "resumo_diario", lambda: "enviado", MANHA)
    automacoes.executar(fabrica, "aniversarios", quebra, MANHA)
    with fabrica() as s:
        automacoes.pausar(s, "lembrete_indicadores")
        d = automacoes.dados_painel(s, MANHA)
    json.dumps(d)  # o aplicativo recebe exatamente isto
    por = {a["codigo"]: a for a in d["automacoes"]}
    assert len(por) == len(automacoes.CATALOGO)
    assert por["resumo_diario"]["ultima"]["status"] == "sucesso" and por["aniversarios"]["falhas_hoje"] == 1
    assert por["lembrete_indicadores"]["ativa"] is False and por["copia_banco"]["ultima"] is None
    texto = automacoes_whatsapp.painel(d)
    assert "✅ *Resumo diário*" in texto and "última: hoje 07:00 · ok · enviado" in texto
    assert "❌ falhas hoje: 1 de 3" in texto and "⏸️ *Lembrete dos boletins do Power BI*" in texto


def test_identifica_a_automacao_citada():
    assert automacoes.identificar("resumo") == "resumo_diario"
    assert automacoes.identificar("aniversários") == "aniversarios"
    assert automacoes.identificar("lembrete do power bi") == "lembrete_indicadores"
    assert automacoes.identificar("cópia do banco") == "copia_banco"
    assert automacoes.identificar("rotina de 10 a 12") is None


def test_comandos_no_grupo(fabrica):
    feitas = []
    automacoes.registrar(fabrica, {"resumo_diario": lambda forcar=False: feitas.append(forcar) or "enviado"}, None)
    with fabrica() as s:
        ctx = Contexto(s=s, agora=MANHA)
        assert coordenar("automações", None, ctx).resposta.startswith("⚙️ *Automações*")
        assert "Pausei" in coordenar("pausar automação do resumo", None, ctx).resposta
        assert "voltou a rodar" in coordenar("Meu assessor, retomar automação resumo", None, ctx).resposta
        r = coordenar("reexecutar resumo", None, ctx).resposta
    assert r == "✅ Rodei *Resumo diário* agora. Resultado: enviado" and feitas == [True]  # forçado
    assert execucoes(fabrica)[-1].origem == "manual"


def test_confere_a_copia_do_banco(fabrica, tmp_path):
    with pytest.raises(RuntimeError, match="cópia de hoje não encontrada"):
        agendador.conferir_copia_banco(fabrica, MANHA, pasta=str(tmp_path))
    (tmp_path / "assessor-2026-10-26.sql.gz").write_bytes(b"x" * 5000)
    assert agendador.conferir_copia_banco(fabrica, MANHA, pasta=str(tmp_path)) == "conferida:4 KB"
    assert agendador.conferir_copia_banco(fabrica, MANHA, pasta=str(tmp_path)) == "pulado:ja_conferida"
