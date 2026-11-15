"""Contratos novos preparados para o PostgreSQL descartável, sem migrações."""
from datetime import timedelta

from sqlalchemy import select

from assessor import confirmacoes
from assessor.api import acesso
from assessor.models import SessaoApp
from tests.integracao.test_autorizacao_postgres import pastores_postgres
from tests.integracao.test_postgres import banco_postgres


def test_consumo_de_confirmacao_uma_vez_no_postgres(banco_postgres):
    from datetime import datetime, timezone
    agora = datetime.now(timezone.utc)
    c = confirmacoes.criar(banco_postgres, "acao_ficticia", {}, agora)
    assert confirmacoes.consumir(banco_postgres, c.id, agora)
    assert not confirmacoes.consumir(banco_postgres, c.id, agora)


def test_confirmacao_no_prazo_exato_expirada_no_postgres(banco_postgres):
    from datetime import datetime, timezone
    agora = datetime.now(timezone.utc)
    c = confirmacoes.criar(banco_postgres, "acao_ficticia", {}, agora, minutos=1)
    assert not confirmacoes.consumir(banco_postgres, c.id, agora + timedelta(minutes=1))
    banco_postgres.refresh(c)
    assert c.status == "expirada"


def test_sessao_no_prazo_exato_expirada_no_postgres(pastores_postgres):
    s, dados, agora = pastores_postgres
    se = s.get(SessaoApp, dados["a"]["sessao_id"])
    se.ultimo_uso = agora - acesso.SESSAO_OCIOSA
    s.commit()
    assert acesso.sessao(s, dados["a"]["token"], agora) is None
