"""Meu Assessor unificado, fase 1: POST /api/v1/assistente usa o MESMO coordenador do WhatsApp, só leitura.

Cérebro simulado (sem gastar nada, sem sair do PC) e banco em memória. Prova: mesma resposta que o WhatsApp para o mesmo
roteiro do cérebro, sem a ferramenta de ações, dado restrito só com o código recente, conversa isolada por sessão e
apagada no logout, comandos que alteram dados recusados e nenhuma volta ao caminho antigo sem IA."""
from datetime import timedelta

import pytest

from assessor.agentes import coordenador
from assessor.agentes.base import Contexto
from assessor.api import conversas
from assessor.config import get_settings
from assessor.ia import cerebro
from assessor.models import LogAuditoria, SessaoApp
from tests.test_api import chave, cliente, entrar, fabrica, segredo  # noqa: F401 (fixtures da API)
from tests.test_cerebro import ClienteFalso, ferramenta, resp, texto


@pytest.fixture
def ia(monkeypatch, tmp_path, chave):  # noqa: F811
    monkeypatch.setenv("DADOS_DIR", str(tmp_path))
    monkeypatch.setenv("ANTHROPIC_API_KEY", "chave-de-teste")
    monkeypatch.setenv("TETO_IA_USD_MES", "20")
    get_settings.cache_clear()
    conversas.limpar()
    yield
    cerebro.fabrica_cliente = None
    conversas.limpar()
    get_settings.cache_clear()


def roteiro():
    """O mesmo "raciocínio" para os dois canais: consulta contar_membros e responde com o número da ferramenta."""
    return ClienteFalso([resp([ferramenta("contar_membros", {"igreja": "Sertaneja"})], "tool_use"),
                         resp([texto("Sertaneja tem 1 membro.")])])


def nomes_ferramentas(cli):
    return {t["name"] for t in cli.pedidos[0]["tools"]}


def perguntar(cliente, pergunta, **extra):  # noqa: F811
    return cliente.post("/api/v1/assistente", json={"pergunta": pergunta, **extra})


def test_exige_sessao_e_pergunta(cliente, segredo, ia):  # noqa: F811
    assert perguntar(cliente, "quantos membros tem Sertaneja?").status_code == 401
    assert entrar(cliente, segredo).status_code == 200
    assert perguntar(cliente, "a").status_code == 422


def test_mesma_resposta_que_o_whatsapp_e_sem_a_ferramenta_de_acoes(cliente, segredo, fabrica, ia):  # noqa: F811
    entrar(cliente, segredo)
    voz = roteiro()
    cerebro.fabrica_cliente = lambda chave: voz
    r = perguntar(cliente, "quantos membros tem Sertaneja?").json()
    zap = roteiro()
    cerebro.fabrica_cliente = lambda chave: zap
    with fabrica() as s:
        w = coordenador.coordenar("quantos membros tem Sertaneja?", None, Contexto(s=s, permitir_restritas=True))
    assert r["resposta"] == w.resposta == "Sertaneja tem 1 membro."
    assert r["disponivel"] and r["somente_leitura"] and r["intencao"] == "ia"
    # a mesma ferramenta, com o mesmo resultado, voltou ao cérebro nos dois canais
    assert voz.pedidos[1]["messages"][-1]["content"][0]["content"] == zap.pedidos[1]["messages"][-1]["content"][0]["content"]
    assert "acao" in nomes_ferramentas(zap) and "acao" not in nomes_ferramentas(voz)


def test_dado_restrito_so_com_o_codigo_recente(cliente, segredo, fabrica, ia):  # noqa: F811
    entrar(cliente, segredo)
    cli = ClienteFalso([resp([texto("ok")])])
    cerebro.fabrica_cliente = lambda chave: cli
    assert perguntar(cliente, "fidelidade da Ana").json()["restrito_liberado"] is True
    assert "fidelidade_pessoa" in nomes_ferramentas(cli)
    with fabrica() as s:
        for se in s.query(SessaoApp).all():
            se.confirmado_em = se.confirmado_em - timedelta(minutes=11)
        s.commit()
    cli2 = ClienteFalso([resp([texto("ok")])])
    cerebro.fabrica_cliente = lambda chave: cli2
    r = perguntar(cliente, "fidelidade da Ana").json()
    assert r["restrito_liberado"] is False
    assert "fidelidade_pessoa" not in nomes_ferramentas(cli2) and "escola_sabatina_pessoa" not in nomes_ferramentas(cli2)


def test_resposta_restrita_fica_fora_da_conversa_e_vai_para_a_auditoria(cliente, segredo, fabrica, ia):  # noqa: F811
    entrar(cliente, segredo)
    cerebro.fabrica_cliente = lambda chave: ClienteFalso([
        resp([ferramenta("fidelidade_pessoa", {"nome": "Ana"})], "tool_use"), resp([texto("Entreguei.")])])
    r = perguntar(cliente, "fidelidade da Ana").json()
    assert r["restrito"] is True
    sid = max(conversas._conversas)
    assert conversas.historico(sid)[-1] == ("Assessor", "[dado restrito]")
    with fabrica() as s:
        assert s.query(LogAuditoria).filter(LogAuditoria.acao == "app.assistente.restrito").count() == 1


def test_conversa_por_sessao_e_apagada_no_logout(cliente, segredo, ia):  # noqa: F811
    entrar(cliente, segredo)
    cerebro.fabrica_cliente = lambda chave: ClienteFalso([resp([texto("Sertaneja tem 1 membro.")])])
    perguntar(cliente, "quantos membros tem Sertaneja?")
    cli = ClienteFalso([resp([texto("Uraí não está cadastrada.")])])
    cerebro.fabrica_cliente = lambda chave: cli
    perguntar(cliente, "e em Uraí?")
    pedido = cli.pedidos[0]["messages"][0]["content"]
    assert "Pastor: quantos membros tem Sertaneja?" in pedido and "Sertaneja tem 1 membro." in pedido
    assert cliente.post("/api/v1/sair").status_code == 200
    assert conversas._conversas == {}
    entrar(cliente, segredo, deslocamento=1)
    cli3 = ClienteFalso([resp([texto("De qual assunto?")])])
    cerebro.fabrica_cliente = lambda chave: cli3
    perguntar(cliente, "e em Uraí?")
    assert "Sertaneja" not in cli3.pedidos[0]["messages"][0]["content"]          # novo login começa do zero


def test_conversas_de_sessoes_diferentes_nao_se_misturam():
    conversas.limpar()
    conversas.anotar(1, "membros de Sertaneja", "120", False, agora=0)
    assert conversas.historico(2, agora=1) == []
    assert conversas.historico(1, agora=conversas.VALIDADE_S + 10) == []           # vence sozinha


@pytest.mark.parametrize("pedido", ["desligar alerta de queda", "pausar rotina", "rotina", "sim", "validar 1",
                                    "pausar automação de alertas"])
def test_comandos_que_alteram_dados_sao_recusados(cliente, segredo, fabrica, ia, pedido):  # noqa: F811
    from datetime import datetime

    from assessor import confirmacoes
    from assessor.agentes.base import FUSO
    from assessor.models import Preferencia
    entrar(cliente, segredo)
    with fabrica() as s:
        confirmacoes.criar(s, "criar_rotina", {}, datetime.now(FUSO), minutos=60)
        antes = sorted((p.chave, p.valor) for p in s.query(Preferencia).all())
    cli = ClienteFalso([resp([texto("Só consulto por aqui.")])])
    cerebro.fabrica_cliente = lambda chave: cli
    r = perguntar(cliente, pedido).json()
    assert r["intencao"] in ("somente_leitura", "ia"), r
    if cli.pedidos:
        assert "acao" not in nomes_ferramentas(cli)                                # o cérebro nunca recebe a ferramenta de ações
    with fabrica() as s:
        assert confirmacoes.pendente(s, datetime.now(FUSO)) is not None           # o "sim" pela voz não confirmou nada
        assert sorted((p.chave, p.valor) for p in s.query(Preferencia).all()) == antes   # alertas, rotina e pausas intactos


def test_sem_ia_nao_chuta_nem_cai_no_caminho_antigo(cliente, segredo, ia, monkeypatch):  # noqa: F811
    entrar(cliente, segredo)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    get_settings.cache_clear()
    monkeypatch.setattr(coordenador, "_legado", lambda *a, **k: pytest.fail("o caminho antigo mistura ações"))
    r = perguntar(cliente, "quantos membros tem Sertaneja?").json()
    assert r["disponivel"] is False and "Não vou chutar" in r["resposta"]


def test_atalhos_de_consulta_respondem_igual_ao_whatsapp(cliente, segredo, fabrica, ia):  # noqa: F811
    entrar(cliente, segredo)
    r = perguntar(cliente, "ajuda").json()
    assert r["resposta"] == coordenador.AJUDA and r["disponivel"]


def test_whatsapp_continua_igual_sem_o_perfil_de_leitura(fabrica, ia):  # noqa: F811
    cli = roteiro()
    cerebro.fabrica_cliente = lambda chave: cli
    with fabrica() as s:
        r = coordenador.coordenar("quantos membros tem Sertaneja?", None, Contexto(s=s, permitir_restritas=True))
    assert r.resposta == "Sertaneja tem 1 membro." and "acao" in nomes_ferramentas(cli)


def test_nome_completo_da_igreja_vence_a_palavra_em_comum():
    """Correção encontrada na equivalência (13/11/2026): duas igrejas com uma palavra longa em comum ("Exemplo", "Cornélio")
    deixavam o NOME COMPLETO ambíguo, no WhatsApp e no Voice. Vale para qualquer lista de igrejas."""
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool

    from assessor.db import Base
    from assessor.models import Igreja
    from assessor.pastoral.liderancas import igreja_da_frase
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine)() as s:
        s.add_all([Igreja(nome=n) for n in ("Exemplo Central", "Exemplo Jardim", "Cornélio Procópio Central",
                                            "Cornélio Procópio Vila", "Central", "Sertaneja")])
        s.commit()
        nome = lambda frase: (igreja_da_frase(s, frase)[0] or Igreja(nome="?")).nome  # noqa: E731
        assert nome("quantos membros tem Exemplo Central?") == "Exemplo Central"
        assert nome("anciãos de Cornélio Procópio Central") == "Cornélio Procópio Central"   # "Central" está contido nele
        assert nome("como está Sertaneja") == "Sertaneja"
        assert igreja_da_frase(s, "membros de Exemplo") == (None, True)                       # palavra solta continua ambígua
        assert igreja_da_frase(s, "compare Sertaneja e Exemplo Jardim") == (None, True)       # duas igrejas: ambíguo, como antes


def test_filtro_de_sexo_da_api_segue_a_regra_do_cerebro(cliente, segredo, fabrica):  # noqa: F811
    """Correção 2 aprovada pelo pastor (13/11/2026): a API contava 0 para "masculino" porque o cadastro guarda "M"."""
    from assessor.models import Igreja, Membro
    with fabrica() as s:
        sert = s.query(Igreja).first()
        urai = Igreja(nome="Uraí")
        s.add(urai)
        s.flush()
        s.add_all([Membro(nome=f"Homem Fictício {i}", igreja_id=sert.id, classificacao="1. Frequente", sexo="M") for i in range(3)]
                  + [Membro(nome=f"Mulher Fictícia {i}", igreja_id=sert.id, classificacao="5. A resgatar", sexo="F") for i in range(2)]
                  + [Membro(nome="Homem Fictício de Uraí", igreja_id=urai.id, classificacao="1. Frequente", sexo="M"),
                     Membro(nome="Sem Informação Fictícia", igreja_id=urai.id, classificacao="1. Frequente", sexo="")])
        s.commit()
        conta = {(ig, sx): s.query(Membro).filter(Membro.igreja_id == ig, Membro.sexo == sx).count()
                 for ig in (sert.id, urai.id) for sx in ("M", "F", "")}
        ids = (sert.id, urai.id)
    assert cliente.get("/api/v1/membros/contagem?sexo=masculino").status_code == 401          # sem login, nada
    entrar(cliente, segredo)

    def total(q: str) -> int:
        r = cliente.get("/api/v1/membros/contagem" + q)
        assert r.status_code == 200, (q, r.status_code)
        return r.json()["total"]
    homens = sum(conta[(i, "M")] for i in ids)
    mulheres = sum(conta[(i, "F")] for i in ids)
    for valor, esperado in (("masculino", homens), ("homens", homens), ("M", homens), ("m", homens), ("Masculino", homens),
                            ("feminino", mulheres), ("mulheres", mulheres), ("F", mulheres), ("Mulheres", mulheres)):
        assert total(f"?sexo={valor}") == esperado, valor
    for ig in ids:                                                                            # por igreja
        h, m, sem = conta[(ig, "M")], conta[(ig, "F")], conta[(ig, "")]
        assert total(f"?igreja_id={ig}&sexo=homens") == h and total(f"?igreja_id={ig}&sexo=mulheres") == m
        assert total(f"?igreja_id={ig}") == h + m + sem                                       # nada some nem é inventado
    assert total("?sexo=homens&classificacao=1. Frequente") == 4                              # filtro combinado
    assert total("") == homens + mulheres + sum(conta[(i, "")] for i in ids)                  # total sem filtro intacto
    assert len(cliente.get("/api/v1/membros?sexo=masculino").json()["pessoas"]) == homens
    for invalido in ("xyz", "outro", "2"):                                                    # nunca vira "sem filtro"
        assert cliente.get(f"/api/v1/membros/contagem?sexo={invalido}").status_code == 422, invalido
        assert cliente.get(f"/api/v1/membros?sexo={invalido}").status_code == 422, invalido


def test_com_a_ia_desligada_pela_politica_nada_pago_e_chamado(cliente, segredo, ia, monkeypatch):  # noqa: F811
    """Nenhuma API paga sem autorização: sem IA_HABILITADA, nem o cérebro nem o Meu Secretário chamam o Claude (13/11/2026)."""
    from assessor.conhecimento import secretario
    entrar(cliente, segredo)
    monkeypatch.setenv("IA_HABILITADA", "false")
    get_settings.cache_clear()
    cerebro.fabrica_cliente = lambda chave: pytest.fail("API paga chamada com a IA desligada pela política")
    r = cliente.post("/api/v1/assistente", json={"pergunta": "quantos membros tem Sertaneja?"})
    assert r.status_code in (200, 503)
    if r.status_code == 200:
        assert r.json()["disponivel"] is False
    monkeypatch.setattr(secretario.manual, "disponivel", lambda: True)
    monkeypatch.setattr(secretario, "buscar_com_expansao", lambda pergunta, ia: [])
    d = secretario.responder("o mandato dos oficiais", None)
    assert d["motor"] != get_settings().claude_modelo
