"""API do aplicativo (Pastor One): login com senha + código de 6 dígitos, só leitura, 🔒 com reconfirmação."""
import base64
import json
import time
from datetime import datetime, timedelta

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from assessor import main
from assessor.agentes.base import FUSO
from assessor.api import acesso, rotas, usuario
from assessor.config import get_settings
from assessor.db import Base
from assessor.indicadores import leituras, painel
from assessor.models import FidelidadeMembro, Igreja, LogAuditoria, Membro, SessaoApp, UsuarioApp

SENHA = "senha-de-teste-123"


@pytest.fixture(autouse=True)
def chave(monkeypatch):
    get_settings.cache_clear()
    monkeypatch.setenv("SECRET_KEY", Fernet.generate_key().decode())
    yield
    get_settings.cache_clear()


@pytest.fixture
def fabrica():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    fab = sessionmaker(bind=engine, expire_on_commit=False)
    with fab() as s:
        sert = Igreja(nome="Sertaneja")
        s.add(sert)
        s.flush()
        ana = Membro(nome="Ana Lima", igreja_id=sert.id, classificacao="1. Frequente")
        s.add(ana)
        s.flush()
        s.add(FidelidadeMembro(membro_id=ana.id, periodo="2026-09", tipo="dizimo", meses=10))
        s.commit()
        leituras.gravar(s, {"periodo": "2026-09", "boletim": "bim", "origem": "Power BI, atualizado em 16/10/2026",
                            "distrito": {"geral": {"pontos": 530, "monte": "Monte Moriá"}},
                            "igrejas": [{"nome": "Sertaneja", "indicadores": {"dizimistas": {"valor": 46}}}]})
    return fab


@pytest.fixture
def segredo(fabrica):
    with fabrica() as s:
        u, seg = acesso.criar_usuario(s, "pastor", SENHA)
        u.ativo = True
        s.commit()
    return seg


@pytest.fixture
def cliente(fabrica):
    main.app.dependency_overrides[rotas.obter_sessao_factory] = lambda: fabrica
    main.app.dependency_overrides[rotas.obter_agenda_factory] = lambda: (lambda s: None)
    yield TestClient(main.app)
    main.app.dependency_overrides.clear()


def codigo(seg: str, deslocamento: int = 0) -> str:
    return acesso.codigo_totp(seg, int(time.time() // acesso.PASSO_TOTP) + deslocamento)


def entrar(cliente, seg, deslocamento=0):
    return cliente.post("/api/v1/entrar", json={"usuario": "pastor", "senha": SENHA,
                                                "codigo": codigo(seg, deslocamento)})


# ---------------- segurança ----------------

def test_codigo_de_6_digitos_segue_o_padrao_rfc_6238():
    seg = base64.b32encode(b"12345678901234567890").decode()  # vetor de teste oficial
    assert acesso.codigo_totp(seg, 59 // 30) == "287082"
    assert acesso.codigo_totp(seg, 1111111109 // 30) == "081804"
    assert acesso.codigo_totp(seg, 1234567890 // 30) == "005924"
    assert acesso.passo_do_codigo(seg, "287082", agora=59) == 1
    assert acesso.passo_do_codigo(seg, "287082", agora=59 + 90) is None  # fora da janela de 30 s


def test_senha_so_como_hash():
    h = acesso.hash_senha(SENHA)
    assert SENHA not in h and h.startswith("scrypt$")
    assert acesso.senha_confere(SENHA, h) and not acesso.senha_confere("outra-senha-123", h)
    assert acesso.hash_senha(SENHA) != h  # sal diferente a cada vez
    with pytest.raises(ValueError):
        acesso.criar_usuario(None, "x", "curta")


def test_sem_login_nada_aparece(cliente, segredo):
    for rota in ("/api/v1/eu", "/api/v1/distrito", "/api/v1/igrejas", "/api/v1/fidelidade", "/api/v1/membros",
                 "/api/v1/agenda", "/api/v1/status", "/api/v1/custos"):
        assert cliente.get(rota).status_code == 401, rota


def test_login_cookie_seguro_e_sair(cliente, segredo, fabrica):
    r = entrar(cliente, segredo)
    assert r.status_code == 200
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie and "path=/api" in cookie
    assert cliente.get("/api/v1/eu").json() == {"usuario": "pastor", "restrito_liberado": True, "demo": False}
    with fabrica() as s:
        token_guardado = s.scalar(select(SessaoApp.token_hash))
    assert rotas.COOKIE not in token_guardado and len(token_guardado) == 64  # só o hash do token
    assert cliente.post("/api/v1/sair").status_code == 200
    assert cliente.get("/api/v1/eu").status_code == 401


def test_codigo_nao_vale_duas_vezes_e_senha_errada_nao_entra(cliente, segredo):
    payload = {"usuario": "pastor", "senha": SENHA, "codigo": codigo(segredo)}
    assert cliente.post("/api/v1/entrar", json=payload).status_code == 200
    assert cliente.post("/api/v1/entrar", json=payload).status_code == 401  # exatamente o mesmo código
    r = cliente.post("/api/v1/entrar", json={"usuario": "pastor", "senha": "senha-errada-1",
                                             "codigo": codigo(segredo, 1)})
    assert r.status_code == 401


def test_cinco_erros_bloqueiam_por_15_minutos(cliente, segredo, fabrica):
    for _ in range(5):
        cliente.post("/api/v1/entrar", json={"usuario": "pastor", "senha": "senha-errada-1", "codigo": "000000"})
    assert entrar(cliente, segredo).status_code == 401  # mesmo com tudo certo, está bloqueado
    with fabrica() as s:
        u = s.scalar(select(UsuarioApp))
        assert u.bloqueado_ate is not None
        assert usuario.desbloquear(s, entrada=lambda _: "pastor") == "Desbloqueado: pastor."
    assert entrar(cliente, segredo, 1).status_code == 200
    with fabrica() as s:
        assert [l.detalhe for l in s.scalars(select(LogAuditoria).where(LogAuditoria.acao == "app.entrar"))
                ].count("recusado") == 6


def test_sessao_expira_sem_uso(fabrica, segredo):
    agora = datetime.now(FUSO)
    with fabrica() as s:
        token = acesso.login(s, "pastor", SENHA, codigo(segredo), agora)
        assert acesso.sessao(s, token, agora + timedelta(hours=1)) is not None
        assert acesso.sessao(s, token, agora + timedelta(hours=3, minutes=30)) is None  # 2 h sem uso


def test_dado_restrito_pede_o_codigo_de_novo_e_fica_na_auditoria(cliente, segredo, fabrica):
    entrar(cliente, segredo)
    assert cliente.get("/api/v1/fidelidade").status_code == 200  # acabou de entrar: liberado
    with fabrica() as s:
        se = s.scalar(select(SessaoApp))
        se.confirmado_em = datetime.now(FUSO) - timedelta(minutes=11)
        s.commit()
    r = cliente.get("/api/v1/fidelidade/pessoa", params={"nome": "Ana"})
    assert r.status_code == 403 and r.json()["detail"]["precisa_confirmar"] is True
    assert cliente.post("/api/v1/confirmar", json={"codigo": codigo(segredo, 1)}).status_code == 200
    r = cliente.get("/api/v1/fidelidade/pessoa", params={"nome": "Ana Lima"})
    assert r.status_code == 200 and r.json()["registros"][0]["meses"] == 10
    with fabrica() as s:
        acoes = [(l.acao, l.canal) for l in s.scalars(select(LogAuditoria))]
    assert ("app.fidelidade.pessoa", "app") in acoes and ("app.fidelidade", "app") in acoes


# ---------------- contrato: o mesmo dado do WhatsApp ----------------

def test_rotas_devolvem_os_mesmos_dados_do_assessor(cliente, segredo, fabrica):
    entrar(cliente, segredo)
    with fabrica() as s:
        sert = s.scalar(select(Igreja))
        hoje = datetime.now(FUSO).date()
        esperado_distrito = json.loads(json.dumps(painel.dados_distrito(s, hoje)))
        esperado_ficha = json.loads(json.dumps(painel.dados_ficha_igreja(s, sert, hoje)))
    assert cliente.get("/api/v1/distrito").json() == esperado_distrito
    assert cliente.get(f"/api/v1/igrejas/{sert.id}").json() == esperado_ficha
    assert cliente.get("/api/v1/igrejas").json() == [{"id": sert.id, "nome": "Sertaneja"}]
    assert cliente.get("/api/v1/igrejas/999").status_code == 404
    assert cliente.get("/api/v1/boletins/bim").json()["geral"]["pontos"] == 530
    r = cliente.get("/api/v1/indicadores/dizimistas", params={"igreja_id": sert.id})
    assert r.json()["fontes"][0]["valor"] == 46
    assert cliente.get("/api/v1/agenda").status_code == 503  # Google não conectado no teste
    for rota in ("/api/v1/membros", "/api/v1/lideres", "/api/v1/aniversarios/hoje", "/api/v1/estudos",
                 "/api/v1/visitas", "/api/v1/sem-visita", "/api/v1/financas/mes", "/api/v1/automacoes",
                 "/api/v1/custos", "/api/v1/leituras", "/api/v1/fontes", "/api/v1/escola-sabatina"):
        assert cliente.get(rota).status_code == 200, rota


def test_api_e_so_leitura():
    escrita = [(r.path, m) for r in rotas.router.routes for m in r.methods if m not in ("GET", "HEAD")]
    # /secretario é POST só para a pergunta ir no corpo; não altera dados (só registra o custo da IA)
    # /secretario, /planejador e /fidelidade/pessoa são POST só para o texto (pergunta, nome) ir no corpo, fora do
    # endereço e dos registros do servidor; não alteram dados (o planejador só propõe: sem a ferramenta de ações)
    # /assistente (Meu Assessor unificado) é o coordenador do WhatsApp no perfil SOMENTE LEITURA: sem ações nem envios
    # /transcrever (15/11/2026): o áudio vai no corpo e volta só o texto; não guarda nada nem altera dados.
    # /comando e /comando/confirmar (15/11/2026, autorizado pelo pastor): as ÚNICAS rotas que alteram dados, sempre
    # em dois passos (propor → confirmar, com uso único) e sem envio de WhatsApp; ver tests/test_api_ia.py.
    assert sorted(escrita) == [("/api/v1/assistente", "POST"), ("/api/v1/comando", "POST"),
                               ("/api/v1/comando/confirmar", "POST"), ("/api/v1/confirmar", "POST"),
                               ("/api/v1/entrar", "POST"), ("/api/v1/fidelidade/pessoa", "POST"),
                               ("/api/v1/planejador", "POST"), ("/api/v1/sair", "POST"), ("/api/v1/secretario", "POST"),
                               ("/api/v1/transcrever", "POST")]


# ---------------- o pastor cria o próprio acesso ----------------

def test_pastor_cria_o_acesso_no_terminal(fabrica, capsys):
    respostas = iter(["eduardo"])
    guardado = {}

    def entrada(pergunta):
        if "código" in pergunta:
            with fabrica() as s:
                u = s.scalar(select(UsuarioApp).where(UsuarioApp.nome == "eduardo"))
                from assessor.seguranca import decifrar
                return acesso.codigo_totp(decifrar(u.totp_cifrado), int(time.time() // 30))
        return next(respostas)

    with fabrica() as s:
        r = usuario.criar(s, entrada=entrada, senha_oculta=lambda _: guardado.setdefault("s", SENHA))
        u = s.scalar(select(UsuarioApp).where(UsuarioApp.nome == "eduardo"))
    assert r == "Pronto! O acesso de eduardo está ativo." and u.ativo and SENHA not in u.senha_hash
    assert "Chave:" in capsys.readouterr().out
    with fabrica() as s:
        assert usuario.criar(s, entrada=lambda _: "eduardo") == "Já existe o usuário eduardo."


def test_codigo_errado_no_terminal_nao_cria_o_acesso(fabrica):
    with fabrica() as s:
        r = usuario.criar(s, entrada=lambda p: "000000" if "código" in p else "joao", senha_oculta=lambda _: SENHA)
        assert "não foi criado" in r and s.scalar(select(UsuarioApp).where(UsuarioApp.nome == "joao")) is None


def test_sessoes_podem_ser_todas_encerradas(fabrica, segredo):
    with fabrica() as s:
        acesso.login(s, "pastor", SENHA, codigo(segredo), datetime.now(FUSO))
        assert usuario.sair_de_tudo(s) == "1 sessões encerradas. Será preciso entrar de novo no aplicativo."


def test_relatorio_em_pdf_e_restrito_e_fica_na_auditoria(cliente, segredo, fabrica):
    assert cliente.get("/api/v1/relatorios/distrito.pdf").status_code == 401  # sem login
    entrar(cliente, segredo)
    r = cliente.get("/api/v1/relatorios/distrito.pdf")
    assert r.status_code == 200 and r.headers["content-type"] == "application/pdf" and r.content.startswith(b"%PDF")
    assert 'filename="relatorio-distrito-' in r.headers["content-disposition"]
    with fabrica() as s:
        sert = s.scalar(select(Igreja))
    r = cliente.get(f"/api/v1/relatorios/igreja/{sert.id}.pdf")
    assert r.status_code == 200 and 'filename="relatorio-sertaneja-' in r.headers["content-disposition"]
    assert cliente.get("/api/v1/relatorios/igreja/999.pdf").status_code == 404
    with fabrica() as s:
        se = s.scalar(select(SessaoApp))
        se.confirmado_em = datetime.now(FUSO) - timedelta(minutes=11)
        s.commit()
    assert cliente.get("/api/v1/relatorios/distrito.pdf").status_code == 403  # pede o código de novo
    with fabrica() as s:
        acoes = {l.acao for l in s.scalars(select(LogAuditoria))}
    assert {"app.relatorio.distrito", "app.relatorio.igreja"} <= acoes


def test_alertas_no_aplicativo(cliente, segredo):
    assert cliente.get("/api/v1/alertas").status_code == 401
    entrar(cliente, segredo)
    r = cliente.get("/api/v1/alertas")
    assert r.status_code == 200 and {t["codigo"] for t in r.json()["tipos"]} >= {"meta", "queda", "dizimo"}
    assert cliente.get("/api/v1/alertas", params={"igreja_id": 999}).status_code == 404


def test_meu_secretario_no_aplicativo(cliente, segredo, monkeypatch, tmp_path):
    from assessor import main as principal
    from assessor.conhecimento import manual
    monkeypatch.setenv("DADOS_DIR", str(tmp_path))
    get_settings.cache_clear()
    monkeypatch.setattr(principal, "obter_ia", lambda: None)
    assert cliente.post("/api/v1/secretario", json={"pergunta": "grupo pode ter diaconisa?"}).status_code == 401
    entrar(cliente, segredo)
    r = cliente.post("/api/v1/secretario", json={"pergunta": "grupo pode ter diaconisa?"})
    assert r.status_code == 200 and "ainda não foi preparado" in r.json()["resposta"]  # sem o Manual neste teste
    assert cliente.post("/api/v1/secretario", json={"pergunta": "a"}).status_code == 422
    manual._carregar.cache_clear()


def test_nomeacoes_no_aplicativo(cliente, segredo, fabrica):
    with fabrica() as s:
        sert = s.scalar(select(Igreja))
    assert cliente.get(f"/api/v1/nomeacoes/{sert.id}").status_code == 401
    entrar(cliente, segredo)
    r = cliente.get(f"/api/v1/nomeacoes/{sert.id}")
    assert r.status_code == 200 and r.json()["igreja"]["nome"] == "Sertaneja" and r.json()["total"] > 0
    pdf_r = cliente.get(f"/api/v1/relatorios/nomeacoes/{sert.id}.pdf")
    assert pdf_r.status_code == 200 and pdf_r.content.startswith(b"%PDF")
    assert cliente.get(f"/api/v1/nomeacoes/{sert.id}/fidelidade").status_code == 200  # acabou de entrar
    with fabrica() as s:
        se = s.scalar(select(SessaoApp))
        se.confirmado_em = datetime.now(FUSO) - timedelta(minutes=11)
        s.commit()
    assert cliente.get(f"/api/v1/nomeacoes/{sert.id}/fidelidade").status_code == 403  # 🔒 pede o código
    with fabrica() as s:
        assert "app.nomeacoes.fidelidade" in {l.acao for l in s.scalars(select(LogAuditoria))}


def test_comissao_intencional_no_aplicativo(cliente, segredo, fabrica):
    with fabrica() as s:
        sert = s.scalar(select(Igreja))
    assert cliente.get(f"/api/v1/comissao-intencional/{sert.id}").status_code == 401
    entrar(cliente, segredo)
    r = cliente.get(f"/api/v1/comissao-intencional/{sert.id}?mes=12")
    assert r.status_code == 200 and [p["codigo"] for p in r.json()["pautas"]] == ["dizimistas", "ofertantes"]
    assert len(cliente.get(f"/api/v1/comissao-intencional/{sert.id}?mes=todas").json()["pautas"]) == 7
    assert cliente.get(f"/api/v1/comissao-intencional/{sert.id}?mes=13").status_code == 422
    pdf_r = cliente.get(f"/api/v1/relatorios/comissao-intencional/{sert.id}.pdf?mes=3")
    assert pdf_r.status_code == 200 and pdf_r.content.startswith(b"%PDF")


def test_fidelidade_pessoa_pelo_corpo_do_pedido(cliente, segredo, fabrica):
    entrar(cliente, segredo)
    r = cliente.post("/api/v1/fidelidade/pessoa", json={"nome": "Ana Lima"})
    assert r.status_code == 200 and r.json()["registros"][0]["meses"] == 10 and r.json()["registros"][0]["mensal"] == []
    with fabrica() as s:
        se = s.scalar(select(SessaoApp))
        se.confirmado_em = datetime.now(FUSO) - timedelta(minutes=11)
        s.commit()
    assert cliente.post("/api/v1/fidelidade/pessoa", json={"nome": "Ana Lima"}).status_code == 403  # 🔒 código
