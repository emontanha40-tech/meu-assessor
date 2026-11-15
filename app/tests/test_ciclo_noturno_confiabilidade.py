"""Falhas e repetições inteiramente sintéticas; não habilita automações reais."""
from datetime import timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from assessor import automacoes, confirmacoes, processamento
from assessor.agentes import coordenador
from assessor.agentes.base import Contexto, Resultado
from assessor.models import ExecucaoAgente
from tests.test_automacoes import fabrica, MANHA, execucoes
from tests.test_processamento import s, cfg, CanalFake, IAFake, evento

SEGREDO = "CONTEUDO_CONFIDENCIAL_INTEIRAMENTE_FICTICIO"


def test_confirmacao_expira_exatamente_no_prazo(s):
    c = confirmacoes.criar(s, "acao_ficticia", {}, MANHA, minutos=1)
    assert confirmacoes.pendente(s, MANHA + timedelta(minutes=1)) is None
    s.refresh(c)
    assert c.status == "expirada"


def test_confirmacao_repetida_nao_executa_novamente(s, monkeypatch):
    chamadas = []
    monkeypatch.setitem(coordenador.EXECUTORES, "acao_ficticia", lambda ctx, payload: chamadas.append(1) or "feito")
    c = confirmacoes.criar(s, "acao_ficticia", {}, MANHA)
    ctx = Contexto(s=s, agora=MANHA)
    assert coordenador._resolver_confirmacao(c, "sim", ctx).resposta == "feito"
    coordenador._resolver_confirmacao(c, "sim", ctx)
    assert chamadas == [1]


def test_confirmacao_expirada_nao_executa_executor(s, monkeypatch):
    chamadas = []
    monkeypatch.setitem(coordenador.EXECUTORES, "acao_ficticia", lambda ctx, payload: chamadas.append(1) or "feito")
    c = confirmacoes.criar(s, "acao_ficticia", {}, MANHA, minutos=1)
    coordenador._resolver_confirmacao(c, "sim", Contexto(s=s, agora=MANHA + timedelta(minutes=2)))
    assert chamadas == []


def test_recusa_repetida_nao_vira_confirmacao(s, monkeypatch):
    chamadas = []
    monkeypatch.setitem(coordenador.EXECUTORES, "acao_ficticia", lambda ctx, payload: chamadas.append(1) or "feito")
    c = confirmacoes.criar(s, "acao_ficticia", {}, MANHA)
    ctx = Contexto(s=s, agora=MANHA)
    coordenador._resolver_confirmacao(c, "nao", ctx)
    coordenador._resolver_confirmacao(c, "sim", ctx)
    assert chamadas == []
    s.refresh(c)
    assert c.status == "recusada"


def test_confirmacao_com_objeto_antigo_de_outra_sessao_nao_repete(s, monkeypatch):
    chamadas = []
    monkeypatch.setitem(coordenador.EXECUTORES, "acao_ficticia", lambda ctx, payload: chamadas.append(1) or "feito")
    c = confirmacoes.criar(s, "acao_ficticia", {}, MANHA)
    from assessor.models import ConfirmacaoPendente
    with Session(s.get_bind(), expire_on_commit=False) as outra:
        antiga = outra.get(ConfirmacaoPendente, c.id)
        coordenador._resolver_confirmacao(c, "sim", Contexto(s=s, agora=MANHA))
        assert antiga.status == "pendente"  # snapshot em memória anterior ao consumo
        coordenador._resolver_confirmacao(antiga, "sim", Contexto(s=outra, agora=MANHA))
    assert chamadas == [1]


def test_resposta_ambigua_nao_consume_confirmacao(s, monkeypatch):
    chamadas = []
    monkeypatch.setitem(coordenador.EXECUTORES, "acao_ficticia", lambda ctx, payload: chamadas.append(1) or "feito")
    c = confirmacoes.criar(s, "acao_ficticia", {}, MANHA)
    coordenador._resolver_confirmacao(c, "talvez", Contexto(s=s, agora=MANHA))
    s.refresh(c)
    assert c.status == "pendente" and chamadas == []


def test_erro_do_provedor_nao_expoe_conteudo_no_diagnostico(s, cfg, monkeypatch, caplog):
    def falhar(*args):
        raise RuntimeError(SEGREDO)
    monkeypatch.setattr(processamento, "coordenar", falhar)
    canal = CanalFake()
    assert processamento.processar(evento("consulta fictícia"), s, canal, IAFake(), cfg) == "erro"
    ex = s.scalar(select(ExecucaoAgente))
    assert SEGREDO not in ex.erro + caplog.text + str(canal.enviadas)
    assert ex.status == "erro"


def test_falha_do_aviso_tambem_nao_expoe_excecao(s, cfg, monkeypatch, caplog):
    monkeypatch.setattr(processamento, "coordenar", lambda *a: Resultado("consulta", "resposta", restrito=True))
    class CanalQuebrado(CanalFake):
        def enviar_texto(self, *args):
            raise RuntimeError(SEGREDO)
    assert processamento.processar(evento(), s, CanalQuebrado(), IAFake(), cfg) == "erro"
    assert SEGREDO not in caplog.text + s.scalar(select(ExecucaoAgente)).erro


def test_automacao_nao_guarda_ou_envia_conteudo_da_excecao(fabrica, caplog):
    def falhar():
        raise RuntimeError(SEGREDO)
    avisos = []
    for minutos in (0, 10, 20):
        automacoes.executar(fabrica, "resumo_diario", falhar, MANHA + timedelta(minutes=minutos), avisar=avisos.append)
    registros = execucoes(fabrica)
    assert len(registros) == 3 and len(avisos) == 1
    assert SEGREDO not in str([(r.erro, r.resultado) for r in registros]) + str(avisos) + caplog.text


def test_falha_temporaria_de_automacao_recupera_no_intervalo(fabrica):
    chamadas = []
    def tarefa():
        chamadas.append(1)
        if len(chamadas) == 1:
            raise TimeoutError("falha temporária fictícia")
        return "concluida"
    assert automacoes.executar(fabrica, "resumo_diario", tarefa, MANHA).startswith("falha:")
    assert automacoes.executar(fabrica, "resumo_diario", tarefa, MANHA + timedelta(minutes=1)) == "pulado:aguardando_nova_tentativa"
    assert automacoes.executar(fabrica, "resumo_diario", tarefa, MANHA + timedelta(minutes=10)) == "concluida"
    assert [r.status for r in execucoes(fabrica)] == ["falha", "sucesso"]


def test_varios_webhooks_identicos_executam_so_uma_vez(s, cfg, monkeypatch):
    chamadas = []
    monkeypatch.setattr(processamento, "coordenar", lambda *a: chamadas.append(1) or Resultado("consulta", "resposta"))
    canal = CanalFake()
    for _ in range(5):
        processamento.processar(evento(wa_id="ficticio-repetido"), s, canal, IAFake(), cfg)
    assert chamadas == [1] and len(canal.enviadas) == 1


def test_caracteriza_interrupcao_sem_retomada_duravel(s, cfg, monkeypatch):
    # Evidência de lacuna existente, não teste de recuperação aprovada.
    class InterrupcaoSimulada(BaseException):
        pass
    def interromper(*args):
        raise InterrupcaoSimulada()
    monkeypatch.setattr(processamento, "coordenar", interromper)
    canal = CanalFake()
    with pytest.raises(InterrupcaoSimulada):
        processamento.processar(evento(wa_id="interrompido-ficticio"), s, canal, IAFake(), cfg)
    assert processamento.processar(evento(wa_id="interrompido-ficticio"), s, canal, IAFake(), cfg) == "ignorado:duplicada"
    assert s.scalar(select(ExecucaoAgente)) is None
    assert canal.enviadas == []
