"""Recuperação administrativa de acesso (redefinir senha / reinscrever autenticador / verificar), SÓ com banco de teste em memória,
cópias de segurança FALSAS em pasta temporária e senhas/segredos inventados. Nenhum banco real, nenhuma conta real, nenhuma rede."""
import gzip
import os
import time
from datetime import datetime, timedelta

import pytest
from cryptography.fernet import Fernet
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from assessor.agentes.base import FUSO
from assessor.api import acesso, recuperacao, usuario
from assessor.config import get_settings
from assessor.db import Base
from assessor.models import CredencialGoogle, Igreja, LogAuditoria, SessaoApp, UsuarioApp
from assessor.seguranca import decifrar

SENHA = "senha-antiga-de-teste-123"
NOVA = "senha-nova-de-teste-456"
AGORA = datetime(2026, 11, 13, 15, 0, tzinfo=FUSO)


@pytest.fixture(autouse=True)
def chave(monkeypatch):
    get_settings.cache_clear()
    monkeypatch.setenv("SECRET_KEY", Fernet.generate_key().decode())
    yield
    get_settings.cache_clear()


@pytest.fixture
def fab():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, expire_on_commit=False)


@pytest.fixture
def conta(fab):
    with fab() as s:
        u, seg = acesso.criar_usuario(s, "pastor", SENHA)
        u.ativo = True
        s.add(Igreja(nome="Sertaneja"))
        s.add(CredencialGoogle(conta_email="teste@exemplo.invalid", refresh_token_enc="x", access_token_enc="y", expira_em=AGORA, escopos="a"))
        s.commit()
        return {"id": u.id, "segredo": seg}


def totp(segredo, agora=AGORA, delta=0):
    return acesso.codigo_totp(segredo, int(agora.timestamp() // 30) + delta)


def copia(pasta, nome="assessor-2026-11-13.sql.gz", conta_id=1, usuario_nome="pastor", minutos=30, rodape=True, contas=True, tamanho=4000):
    """pg_dump FALSO no formato que a verificação lê (COPY public.usuario_app … \\. e o rodapé)."""
    linhas = ["-- PostgreSQL database dump", "SET statement_timeout = 0;", "-- " + os.urandom(tamanho).hex()]          # conteúdo pouco compressível: o tamanho do .gz acompanha o parâmetro
    if contas:
        linhas += ["COPY public.usuario_app (id, nome, senha_hash, totp_cifrado) FROM stdin;", f"{conta_id}\t{usuario_nome}\tHASH-FALSO\tSEGREDO-FALSO", "\\."]
    if rodape:
        linhas.append("-- PostgreSQL database dump complete")
    caminho = pasta / nome
    with gzip.open(caminho, "wb") as g:
        g.write(("\n".join(linhas) + "\n").encode())
    t = (AGORA - timedelta(minutes=minutos)).timestamp()
    os.utime(caminho, (t, t))
    return caminho


class Roteiro:
    """Entradas simuladas: `entrada` (texto visível) e `senha_oculta` (getpass). Registra os rótulos para provar o que foi pedido de forma oculta."""

    def __init__(self, visiveis, ocultas):
        self.visiveis, self.ocultas, self.perguntas, self.perguntas_ocultas, self.saida = list(visiveis), list(ocultas), [], [], []

    def entrada(self, rotulo=""):
        self.perguntas.append(rotulo)
        return self.visiveis.pop(0)

    def oculta(self, rotulo=""):
        self.perguntas_ocultas.append(rotulo)
        return self.ocultas.pop(0)

    def escrever(self, *a):
        self.saida.append(" ".join(map(str, a)))


def estado(fab, uid):
    with fab() as s:
        u = s.get(UsuarioApp, uid)
        return (u.senha_hash, u.totp_cifrado, u.ultimo_passo_totp, u.falhas, u.bloqueado_ate, u.ativo)


def redefinir(fab, pasta, visiveis, ocultas, agora=AGORA):
    r = Roteiro(visiveis, ocultas)
    with fab() as s:
        msg = recuperacao.redefinir_senha(s, r.entrada, r.oculta, pasta, agora, r.escrever)
    return msg, r


# ---------------------------------------------------------------------------------------------- cópia de segurança
def test_copia_valida_e_a_mais_recente_vence(fab, conta, tmp_path):
    copia(tmp_path, "assessor-2026-11-12.sql.gz", minutos=60 * 20)
    novo = copia(tmp_path, "assessor-antes-recuperacao-2026-11-13_144500.sql.gz", minutos=15)
    with fab() as s:
        c = recuperacao.verificar_copia(tmp_path, s.get(UsuarioApp, conta["id"]), AGORA)
    assert c.nome == novo.name and c.contas_na_copia == 1 and len(c.sha256_12) == 12 and c.idade_min == 15


@pytest.mark.parametrize("ajuste,trecho", [
    (dict(minutos=180), "tem 180 min"), (dict(rodape=False), "incompleta"), (dict(contas=False), "não contém esta conta"),
    (dict(conta_id=9), "não contém esta conta"), (dict(usuario_nome="outro"), "não contém esta conta"), (dict(tamanho=10), "pequena demais")])
def test_copia_invalida_nega_e_diz_como_criar_outra(fab, conta, tmp_path, ajuste, trecho):
    copia(tmp_path, **ajuste)
    with fab() as s, pytest.raises(recuperacao.RecuperacaoNegada) as e:
        recuperacao.verificar_copia(tmp_path, s.get(UsuarioApp, conta["id"]), AGORA)
    assert trecho in str(e.value)
    if "180" in trecho or "incompleta" in trecho:
        assert "pg_dump" in str(e.value)                                       # o comando exato para criar outra


def test_sem_copia_corrompida_ou_apenas_link_simbolico(fab, conta, tmp_path):
    with fab() as s:
        u = s.get(UsuarioApp, conta["id"])
        with pytest.raises(recuperacao.RecuperacaoNegada, match="Não há cópia"):
            recuperacao.verificar_copia(tmp_path, u, AGORA)
        ruim = tmp_path / "assessor-2026-11-13.sql.gz"
        ruim.write_bytes(b"isto nao e gzip " * 200)
        t = (AGORA - timedelta(minutes=5)).timestamp()
        os.utime(ruim, (t, t))
        with pytest.raises(recuperacao.RecuperacaoNegada, match="corrompida"):
            recuperacao.verificar_copia(tmp_path, u, AGORA)
        ruim.unlink()
        real = copia(tmp_path, "real.tmp.gz")
        (tmp_path / "assessor-link.sql.gz").symlink_to(real)
        with pytest.raises(recuperacao.RecuperacaoNegada, match="Não há cópia"):
            recuperacao.verificar_copia(tmp_path, u, AGORA)                      # link simbólico não conta


def test_mensagens_da_copia_nao_vazam_conteudo(fab, conta, tmp_path):
    copia(tmp_path, contas=False)
    with fab() as s, pytest.raises(recuperacao.RecuperacaoNegada) as e:
        recuperacao.verificar_copia(tmp_path, s.get(UsuarioApp, conta["id"]), AGORA)
    assert "HASH-FALSO" not in str(e.value) and "SEGREDO-FALSO" not in str(e.value)


# ---------------------------------------------------------------------------------------------- redefinir senha
def test_redefinir_senha_preserva_o_mfa_e_so_muda_a_senha(fab, conta, tmp_path):
    copia(tmp_path)
    with fab() as s:                                                          # uma sessão aberta antes (app/Voice)
        tok = acesso.login(s, "pastor", SENHA, totp(conta["segredo"], AGORA - timedelta(seconds=60)), AGORA - timedelta(seconds=60))
        assert acesso.sessao(s, tok, AGORA) is not None
    antes = estado(fab, conta["id"])
    msg, r = redefinir(fab, tmp_path, ["pastor", totp(conta["segredo"]), "REDEFINIR pastor"], [NOVA, NOVA])
    assert msg.startswith("Pronto: a senha de pastor foi redefinida.")
    assert "nova senha confere: sim" in msg and "autenticador preservado: sim" in msg and "sessões abertas: 0" in msg
    depois = estado(fab, conta["id"])
    assert depois[0] != antes[0]                                              # hash novo
    assert depois[1] == antes[1]                                              # segredo do autenticador: o MESMO texto cifrado
    assert depois[3:] == (0, None, True)
    with fab() as s:
        assert decifrar(s.get(UsuarioApp, conta["id"]).totp_cifrado) == conta["segredo"]
        assert acesso.sessao(s, tok, AGORA) is None                           # sessão antiga encerrada
        proximo = AGORA + timedelta(seconds=60)
        assert acesso.login(s, "pastor", SENHA, totp(conta["segredo"], proximo), proximo) is None        # senha antiga não entra
        assert acesso.login(s, "pastor", NOVA, totp(conta["segredo"], proximo, 1), proximo + timedelta(seconds=30)) is not None   # a nova entra, com o MESMO autenticador
        assert s.scalar(select(CredencialGoogle.conta_email)) == "teste@exemplo.invalid"               # Google intocado
        assert s.scalar(select(Igreja.nome)) == "Sertaneja"


def test_senhas_sao_pedidas_de_forma_oculta_e_nada_sensivel_aparece_na_saida(fab, conta, tmp_path):
    copia(tmp_path)
    msg, r = redefinir(fab, tmp_path, ["pastor", totp(conta["segredo"]), "REDEFINIR pastor"], [NOVA, NOVA])
    assert len(r.perguntas_ocultas) == 2 and all("senha" in p.lower() for p in r.perguntas_ocultas)
    assert not any("senha" in p.lower() and "mínimo" in p.lower() for p in r.perguntas)      # nenhuma senha foi pedida em campo visível
    tudo = "\n".join([msg] + r.saida + r.perguntas)
    for secreto in (NOVA, SENHA, conta["segredo"], totp(conta["segredo"]), "HASH-FALSO", "scrypt$"):
        assert secreto not in tudo
    with fab() as s:
        log = s.scalars(select(LogAuditoria).where(LogAuditoria.acao == "admin.redefinir_senha")).one()
        assert (log.canal, log.usuario, log.escopo) == ("admin", "pastor", "usuario_app")
        assert NOVA not in log.detalhe and "sessoes_encerradas=0" in log.detalhe and "assessor-2026-11-13.sql.gz" in log.detalhe


def test_sem_copia_valida_nada_e_pedido_nem_alterado(fab, conta, tmp_path):
    antes = estado(fab, conta["id"])
    msg, r = redefinir(fab, tmp_path, ["pastor"], [])
    assert "Não há cópia de segurança" in msg and "pg_dump" in msg
    assert r.perguntas == ["Nome de usuário da conta: "] and r.perguntas_ocultas == []        # nem chegou a pedir código ou senha
    assert estado(fab, conta["id"]) == antes
    copia(tmp_path, minutos=300)
    assert "tem 300 min" in redefinir(fab, tmp_path, ["pastor"], [])[0]
    assert estado(fab, conta["id"]) == antes


def test_codigo_errado_conta_falhas_bloqueia_no_quinto_e_nao_altera_a_senha(fab, conta, tmp_path):
    copia(tmp_path)
    antes = estado(fab, conta["id"])
    msg, _ = redefinir(fab, tmp_path, ["pastor", "000000", "000000", "000000"], [])
    assert msg == "Código não conferido. Nada foi alterado."
    depois = estado(fab, conta["id"])
    assert depois[0] == antes[0] and depois[1] == antes[1] and depois[3] == 3          # só contou as tentativas
    msg2, _ = redefinir(fab, tmp_path, ["pastor", "000000", "000000"], [])
    assert "bloqueada por 15 minutos" in msg2 and estado(fab, conta["id"])[4] is not None
    msg3, r3 = redefinir(fab, tmp_path, ["pastor"], [])
    assert "bloqueada até" in msg3 and r3.perguntas_ocultas == []
    assert estado(fab, conta["id"])[0] == antes[0]


def test_codigo_ja_usado_nao_vale_de_novo(fab, conta, tmp_path):
    copia(tmp_path)
    with fab() as s:
        acesso.login(s, "pastor", SENHA, totp(conta["segredo"]), AGORA)       # gasta o código deste passo (como num login normal)
    msg, _ = redefinir(fab, tmp_path, ["pastor", totp(conta["segredo"]), totp(conta["segredo"]), totp(conta["segredo"])], [])
    assert msg == "Código não conferido. Nada foi alterado."
    msg2, _ = redefinir(fab, tmp_path, ["pastor", totp(conta["segredo"], delta=1), "REDEFINIR pastor"], [NOVA, NOVA])     # o PRÓXIMO código vale
    assert msg2.startswith("Pronto")


@pytest.mark.parametrize("visiveis_fim,ocultas,trecho", [
    (["REDEFINIR outro"], [NOVA, NOVA], "Confirmação não conferiu"),
    (["redefinir pastor"], [NOVA, NOVA], "Confirmação não conferiu"),
    (["REDEFINIR pastor"], [NOVA, NOVA + "x"], "não conferem"),
    (["REDEFINIR pastor"], ["curta", "curta"], "pelo menos 10"),
    (["REDEFINIR pastor"], [SENHA, SENHA], "diferente da atual")])
def test_confirmacoes_e_regras_da_senha_antes_de_gravar(fab, conta, tmp_path, visiveis_fim, ocultas, trecho):
    copia(tmp_path)
    antes = estado(fab, conta["id"])
    msg, _ = redefinir(fab, tmp_path, ["pastor", totp(conta["segredo"])] + visiveis_fim, ocultas)
    assert trecho in msg and "Nada foi alterado" in msg
    depois = estado(fab, conta["id"])
    assert depois[0] == antes[0] and depois[1] == antes[1]                     # senha e autenticador intactos (só o passo do código foi gasto)


def test_conta_inexistente_ou_inativa_e_segredo_ilegivel(fab, conta, tmp_path, monkeypatch):
    copia(tmp_path)
    assert "Não existe uma conta ATIVA" in redefinir(fab, tmp_path, ["fantasma"], [])[0]
    with fab() as s:
        s.get(UsuarioApp, conta["id"]).ativo = False
        s.commit()
    assert "Não existe uma conta ATIVA" in redefinir(fab, tmp_path, ["pastor"], [])[0]
    with fab() as s:
        s.get(UsuarioApp, conta["id"]).ativo = True
        s.commit()
    monkeypatch.setenv("SECRET_KEY", Fernet.generate_key().decode())            # SECRET_KEY diferente: o segredo não abre
    get_settings.cache_clear()
    antes = estado(fab, conta["id"])
    msg, r = redefinir(fab, tmp_path, ["pastor"], [])
    assert "não pôde ser lido" in msg and "reinscrever-autenticador" in msg and r.perguntas_ocultas == []
    assert estado(fab, conta["id"]) == antes


def test_so_a_conta_indicada_muda_outra_conta_fica_igual(fab, conta, tmp_path):
    with fab() as s:
        o, _ = acesso.criar_usuario(s, "outra", "outra-senha-de-teste-1")
        o.ativo = True
        s.commit()
        oid, hash_o = o.id, o.senha_hash
    copia(tmp_path)
    msg, _ = redefinir(fab, tmp_path, ["pastor", totp(conta["segredo"]), "REDEFINIR pastor"], [NOVA, NOVA])
    assert msg.startswith("Pronto")
    assert estado(fab, oid)[0] == hash_o


def test_falha_na_gravacao_desfaz_tudo(fab, conta, tmp_path, monkeypatch):
    copia(tmp_path)
    antes = estado(fab, conta["id"])
    monkeypatch.setattr(recuperacao, "_auditar", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("falha simulada")))
    msg, _ = redefinir(fab, tmp_path, ["pastor", totp(conta["segredo"]), "REDEFINIR pastor"], [NOVA, NOVA])
    assert msg == "Falhou (RuntimeError); nada foi alterado."
    depois = estado(fab, conta["id"])
    assert depois[0] == antes[0] and depois[1] == antes[1]


# ---------------------------------------------------------------------------------------------- reinscrever autenticador
def reinscrever(fab, pasta, visiveis, ocultas, agora=AGORA, novo_segredo=None, monkeypatch=None):
    r = Roteiro(visiveis, ocultas)
    with fab() as s:
        msg = recuperacao.reinscrever_autenticador(s, r.entrada, r.oculta, pasta, agora, r.escrever)
    return msg, r


def test_reinscrever_exige_a_senha_atual_e_a_prova_do_aparelho_novo(fab, conta, tmp_path, monkeypatch):
    copia(tmp_path)
    novo = acesso.novo_segredo_totp()
    monkeypatch.setattr(acesso, "novo_segredo_totp", lambda: novo)
    antes = estado(fab, conta["id"])
    msg, r = reinscrever(fab, tmp_path, ["pastor", "REINSCREVER pastor", totp(novo)], [SENHA])
    assert msg.startswith("Pronto: o autenticador de pastor foi reinscrito.") and "senha preservada: sim" in msg
    depois = estado(fab, conta["id"])
    assert depois[0] == antes[0] and depois[1] != antes[1]                      # senha igual; segredo novo
    assert " ".join(novo[i:i + 4] for i in range(0, len(novo), 4)) in "\n".join(r.saida)     # a chave nova aparece só na tela do terminal
    assert novo not in msg and SENHA not in msg and SENHA not in "\n".join(r.saida)
    proximo = AGORA + timedelta(seconds=60)
    with fab() as s:
        assert acesso.login(s, "pastor", SENHA, totp(conta["segredo"], proximo), proximo) is None            # o aparelho ANTIGO deixa de valer
        assert acesso.login(s, "pastor", SENHA, totp(novo, proximo, 1), proximo + timedelta(seconds=30)) is not None   # o NOVO entra


def test_reinscrever_senha_errada_ou_aparelho_novo_nao_confirmado_nao_altera(fab, conta, tmp_path):
    copia(tmp_path)
    antes = estado(fab, conta["id"])
    msg, _ = reinscrever(fab, tmp_path, ["pastor"], ["errada-1", "errada-2", "errada-3"])
    assert msg == "Senha não conferida. Nada foi alterado."
    depois = estado(fab, conta["id"])
    assert depois[0] == antes[0] and depois[1] == antes[1] and depois[3] == 3
    msg, _ = reinscrever(fab, tmp_path, ["pastor", "REINSCREVER pastor", "000000", "000000", "000000"], [SENHA])
    assert msg == "O novo autenticador não foi confirmado. Nada foi alterado."
    assert estado(fab, conta["id"])[1] == antes[1]
    msg, _ = reinscrever(fab, tmp_path, ["pastor", "REINSCREVER outro"], [SENHA])
    assert "Confirmação não conferiu" in msg
    assert estado(fab, conta["id"])[1] == antes[1]


def test_reinscrever_tambem_exige_copia_verificada_e_cobre_segredo_ilegivel(fab, conta, tmp_path, monkeypatch):
    assert "Não há cópia" in reinscrever(fab, tmp_path, ["pastor"], [])[0]
    copia(tmp_path)
    monkeypatch.setenv("SECRET_KEY", Fernet.generate_key().decode())            # segredo antigo ilegível: justamente o caso de reinscrever
    get_settings.cache_clear()
    novo = acesso.novo_segredo_totp()
    monkeypatch.setattr(acesso, "novo_segredo_totp", lambda: novo)
    msg, _ = reinscrever(fab, tmp_path, ["pastor", "REINSCREVER pastor", totp(novo)], [SENHA])
    assert msg.startswith("Pronto")


# ---------------------------------------------------------------------------------------------- verificação (somente leitura)
def verificar(fab, pasta, nome="pastor"):
    r = Roteiro([nome], [])
    with fab() as s:
        return recuperacao.verificar(s, r.entrada, pasta, AGORA)


def test_verificar_diz_pronto_ou_o_que_falta_e_nao_altera_nada(fab, conta, tmp_path):
    antes = estado(fab, conta["id"])
    with fab() as s:
        n_log = len(s.scalars(select(LogAuditoria)).all())
    ruim = verificar(fab, tmp_path)
    assert "NÃO PRONTO" in ruim and "cópia de segurança" in ruim
    copia(tmp_path)
    ok = verificar(fab, tmp_path)
    assert ok.endswith("PRONTO para a recuperação.") and "[ok] exatamente 1 conta ativa" in ok and "sessões abertas desta conta: 0" in ok
    assert "HASH-FALSO" not in ok and conta["segredo"] not in ok
    assert "NÃO PRONTO" in verificar(fab, tmp_path, "fantasma")
    assert estado(fab, conta["id"]) == antes
    with fab() as s:
        assert len(s.scalars(select(LogAuditoria)).all()) == n_log               # nem auditoria: leitura pura


def test_verificar_aponta_duas_contas_ativas_e_conta_bloqueada(fab, conta, tmp_path):
    copia(tmp_path)
    with fab() as s:
        o, _ = acesso.criar_usuario(s, "outra", "outra-senha-de-teste-1")
        o.ativo = True
        s.get(UsuarioApp, conta["id"]).bloqueado_ate = AGORA + timedelta(minutes=10)
        s.commit()
    v = verificar(fab, tmp_path)
    assert "[FALTA] exatamente 1 conta ativa" in v and "há 2" in v and "[FALTA] conta não está bloqueada" in v


# ---------------------------------------------------------------------------------------------- terminal
def test_comandos_que_alteram_so_rodam_em_terminal_interativo(monkeypatch):
    monkeypatch.setattr("sys.stdin", type("S", (), {"isatty": lambda self: False})())
    with pytest.raises(SystemExit) as e:
        recuperacao.exigir_terminal()
    assert "terminal interativo" in str(e.value)
    with pytest.raises(SystemExit) as e2:
        usuario.main(["comando-inexistente"])
    assert "redefinir-senha" in str(e2.value) and "reinscrever-autenticador" in str(e2.value)


def test_nenhuma_dependencia_de_rede_nem_leitura_do_env_no_modulo():
    import inspect
    fonte = inspect.getsource(recuperacao)
    for proibido in ("httpx", "requests", "socket", "urllib", "subprocess", "os.environ", "getenv", ".env", "print(senha", "print(nova"):
        assert proibido not in fonte, proibido
