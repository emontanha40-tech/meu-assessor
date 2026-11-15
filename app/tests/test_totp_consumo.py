"""Reprodução determinística: relógio controlado e banco SQLite descartável."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import threading

import pytest
from sqlalchemy import create_engine, select, func
from sqlalchemy.orm import sessionmaker

from assessor.api import acesso, rotas
from assessor.agentes.base import FUSO
from assessor.db import Base
from assessor.models import UsuarioApp, SessaoApp
from assessor.seguranca import cifrar
from tests.test_api import chave, cliente, fabrica, SENHA, entrar  # noqa: F401


@pytest.fixture
def segredo(fabrica):
    # Vetor público sintético fixo: evita coincidência aleatória de códigos adjacentes.
    seg = 'GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ'
    with fabrica() as s:
        u, _ = acesso.criar_usuario(s, 'pastor', SENHA)
        u.totp_cifrado = cifrar(seg)
        u.ativo = True
        s.commit()
    return seg


def test_virada_de_janela_helper_envia_outro_codigo(cliente, segredo, monkeypatch):
    # Reproduz por que dois helpers podem retornar 200 sem reutilizar código.
    passo = 60000000
    class Relogio(datetime):
        instante = passo * 30 + 29
        @classmethod
        def now(cls, tz=None):
            return datetime.fromtimestamp(cls.instante, tz=tz)
    monkeypatch.setattr(acesso, 'datetime', Relogio)
    monkeypatch.setattr(rotas, 'datetime', Relogio)
    monkeypatch.setattr(acesso.time, 'time', lambda: Relogio.instante)
    assert acesso.codigo_totp(segredo, passo) != acesso.codigo_totp(segredo, passo + 1)
    assert entrar(cliente, segredo).status_code == 200
    Relogio.instante += 1
    assert entrar(cliente, segredo).status_code == 200  # código novo, não replay


def test_mesmo_codigo_consumido_e_rejeitado_apos_virada(cliente, segredo, fabrica, monkeypatch):
    passo = 60000000
    class Relogio(datetime):
        instante = passo * 30 + 29
        @classmethod
        def now(cls, tz=None):return datetime.fromtimestamp(cls.instante, tz=tz)
    monkeypatch.setattr(acesso, 'datetime', Relogio)
    monkeypatch.setattr(rotas, 'datetime', Relogio)
    payload = {'usuario':'pastor', 'senha':SENHA, 'codigo':acesso.codigo_totp(segredo, passo)}
    assert cliente.post('/api/v1/entrar', json=payload).status_code == 200
    Relogio.instante += 1
    assert cliente.post('/api/v1/entrar', json=payload).status_code == 401
    with fabrica() as s:
        assert s.scalar(select(UsuarioApp.ultimo_passo_totp)) == passo
        assert s.scalar(select(func.count()).select_from(SessaoApp)) == 1


def test_login_concorrente_mesmo_codigo_uma_sessao(tmp_path, chave, monkeypatch):  # noqa: F811
    engine = create_engine('sqlite:///' + str(tmp_path / 'sintetico.sqlite'), connect_args={'timeout':10})
    Base.metadata.create_all(engine)
    fab = sessionmaker(engine, expire_on_commit=False)
    agora = datetime.fromtimestamp(1800000005, FUSO)
    with fab() as s:
        u, seg = acesso.criar_usuario(s, 'pastor', SENHA)
        u.ativo = True; s.commit()
    codigo = acesso.codigo_totp(seg, int(agora.timestamp() // 30))
    barreira = threading.Barrier(2)
    original = acesso.senha_confere
    def sincronizar(senha, hash):
        resultado = original(senha, hash)
        barreira.wait(timeout=10)  # ambos já leram o mesmo estado ORM
        return resultado
    monkeypatch.setattr(acesso, 'senha_confere', sincronizar)
    def login(_):
        with fab() as s:return acesso.login(s, 'pastor', SENHA, codigo, agora)
    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            tokens = list(executor.map(login, range(2)))
        assert sum(t is not None for t in tokens) == 1
        with fab() as s:
            assert s.scalar(select(func.count()).select_from(SessaoApp)) == 1
            assert s.scalar(select(UsuarioApp.ultimo_passo_totp)) == int(agora.timestamp() // 30)
    finally:engine.dispose()


def test_cache_orm_antigo_nao_reutiliza_codigo(fabrica, segredo):
    agora = datetime.now(FUSO)
    codigo = acesso.codigo_totp(segredo, int(agora.timestamp() // 30))
    with fabrica() as antiga:
        u = antiga.scalar(select(UsuarioApp))
        with fabrica() as nova:
            assert acesso.login(nova, 'pastor', SENHA, codigo, agora) is not None
        assert u.ultimo_passo_totp == 0  # cache deliberadamente anterior ao consumo
        assert acesso.codigo_valido(u, codigo, agora) is False


def test_consumo_participa_da_transacao_e_rollback(fabrica, segredo):
    agora = datetime.now(FUSO)
    codigo = acesso.codigo_totp(segredo, int(agora.timestamp() // 30))
    with fabrica() as s:
        assert acesso.codigo_valido(s.scalar(select(UsuarioApp)), codigo, agora)
        s.rollback()  # nenhum consumo foi confirmado
    with fabrica() as s:
        assert acesso.login(s, 'pastor', SENHA, codigo, agora) is not None
    with fabrica() as s:
        assert acesso.login(s, 'pastor', SENHA, codigo, agora) is None
