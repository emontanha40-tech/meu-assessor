"""Integração com PostgreSQL descartável. Nunca aceita uma URL de banco real."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import os

from cryptography.fernet import Fernet
import pytest
from sqlalchemy import create_engine, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from assessor import confirmacoes, processamento
from assessor.agentes.base import Contexto, Resultado
from assessor.api import acesso
from assessor.config import get_settings
from assessor.db import Base
from assessor.ia import ferramentas
from assessor.models import ContribuicaoMensal, ExecucaoAgente, FidelidadeMembro, Igreja, LogAuditoria, Membro, Mensagem
from tests.executar_isolado import URL_POSTGRES_TESTE
from tests.test_processamento import CanalFake, IAFake, evento


@pytest.fixture
def banco_postgres(monkeypatch):
    url = os.environ.get("ASSESSOR_TESTES_POSTGRES_URL")
    if not url:
        pytest.skip("PostgreSQL descartável não solicitado")
    if url != URL_POSTGRES_TESTE or not os.path.isfile("/.dockerenv"):
        pytest.fail("banco não autorizado: use scripts/validar-python314.py")
    monkeypatch.setenv("SECRET_KEY", Fernet.generate_key().decode())
    get_settings.cache_clear()
    engine = create_engine(url, connect_args={"connect_timeout": 5})
    try:
        # Criação direta apenas neste banco descartável; nenhuma migração é executada.
        Base.metadata.create_all(engine)
        with engine.connect() as conexao, conexao.begin():
            with Session(bind=conexao, expire_on_commit=False, join_transaction_mode="create_savepoint") as s:
                yield s
            # A transação externa será revertida inclusive quando o código testado chamar commit.
            conexao.rollback()
    finally:
        engine.dispose()
        get_settings.cache_clear()


def test_modelos_e_restricao_unica_no_postgres(banco_postgres):
    s = banco_postgres
    assert s.scalar(text("SELECT current_database()")) == "assessor_testes"
    assert s.scalar(text("SHOW server_version_num")).startswith("16")
    s.add(Mensagem(wa_id="mensagem-ficticia", direcao="entrada", texto="teste"))
    s.commit()
    with pytest.raises(IntegrityError):
        with s.begin_nested():
            s.add(Mensagem(wa_id="mensagem-ficticia", direcao="entrada", texto="duplicada"))
            s.flush()
    assert len(s.scalars(select(Mensagem)).all()) == 1


def test_confirmacao_json_e_fuso_no_postgres(banco_postgres):
    s = banco_postgres
    agora = datetime.now(timezone.utc)
    c = confirmacoes.criar(s, "acao_ficticia", {"opcao": [1, 2]}, agora)
    s.expire_all()
    pendente = confirmacoes.pendente(s, agora)
    assert pendente.id == c.id and pendente.payload == {"opcao": [1, 2]}
    assert pendente.expira_em.utcoffset() is not None
    assert confirmacoes.pendente(s, agora + timedelta(hours=1)) is None


def test_login_e_expiracao_no_postgres(banco_postgres):
    s = banco_postgres
    u, segredo = acesso.criar_usuario(s, "usuario-ficticio", "senha-apenas-de-teste")
    u.ativo = True
    s.commit()
    agora = datetime.now(timezone.utc)
    codigo = acesso.codigo_totp(segredo, int(agora.timestamp() // acesso.PASSO_TOTP))
    token = acesso.login(s, u.nome, "senha-apenas-de-teste", codigo, agora)
    assert token
    se = acesso.sessao(s, token, agora)
    assert acesso.confirmado_recentemente(se, agora)
    assert not acesso.confirmado_recentemente(se, agora + timedelta(minutes=11))
    assert acesso.sessao(s, token, agora + timedelta(hours=13)) is None


def test_ferramenta_restrita_e_auditoria_no_postgres(banco_postgres, caplog):
    s = banco_postgres
    igreja = Igreja(nome="Igreja Fictícia de Teste")
    s.add(igreja)
    s.flush()
    membro = Membro(nome="Pessoa Fictícia", igreja_id=igreja.id)
    s.add(membro)
    s.flush()
    s.add(FidelidadeMembro(membro_id=membro.id, periodo="2026-10", tipo="dizimo", meses=11))
    s.commit()
    negado = ferramentas.executar(Contexto(s=s), "fidelidade_pessoa", {"nome": membro.nome})
    assert negado.erro and s.scalar(select(LogAuditoria)) is None
    permitido = ferramentas.executar(Contexto(s=s, permitir_restritas=True), "fidelidade_pessoa", {"nome": membro.nome})
    assert permitido.restrito and membro.nome in permitido.para_pastor
    assert membro.nome not in permitido.para_ia + caplog.text
    assert s.scalar(select(LogAuditoria)).acao == "fidelidade.pessoa"


def test_resposta_restrita_fora_do_historico_no_postgres(banco_postgres, monkeypatch, caplog):
    from assessor.config import Settings
    s = banco_postgres
    monkeypatch.setattr(processamento, "coordenar", lambda *a: Resultado("consulta", "CONTEUDO_FICTICIO", restrito=True))
    canal = CanalFake()
    cfg = Settings(grupo_id="120363000000000000@g.us", database_url="sqlite://")
    assert processamento.processar(evento("consulta"), s, canal, IAFake(), cfg) == "respondido:consulta"
    assert "CONTEUDO_FICTICIO" in canal.enviadas[0][1]
    saida = s.scalar(select(Mensagem).where(Mensagem.direcao == "saida"))
    assert saida.texto == "[dado restrito]"
    assert s.scalar(select(ExecucaoAgente)).saida == "[dado restrito]"
    assert "CONTEUDO_FICTICIO" not in str(processamento.historico_recente(s, 999999)) + caplog.text


def test_contribuicao_ficticia_cifrada_no_postgres(banco_postgres):
    from assessor.mordomia import contribuicoes
    s = banco_postgres
    membro = Membro(nome="Contribuinte Fictício")
    s.add(membro)
    s.commit()
    gravados, sem_par = contribuicoes.importar(s, [{"nome": membro.nome, "nascimento": None,
                                                  "periodo": "2026-10", "tipo": "dizimo",
                                                  "valor": Decimal("12.34")}])
    assert gravados == 1 and not sem_par
    reg = s.scalar(select(ContribuicaoMensal))
    assert reg.valor_cifrado != "12.34"
    assert contribuicoes.mensal(s, membro.id, "dizimo")[-1]["valor"] == Decimal("12.34")
