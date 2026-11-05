"""Cérebro novo (Claude com ferramentas): testado com um cliente simulado, sem gastar nada nem sair do PC."""
import json
from datetime import datetime
from decimal import Decimal
from types import SimpleNamespace as NS

import anthropic
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from assessor.agentes.base import FUSO, Contexto, Resultado
from assessor.agentes.coordenador import coordenar
from assessor.comum import MARCA_RESTRITA
from assessor.config import get_settings
from assessor.db import Base
from assessor.ia import cerebro
from assessor.models import FidelidadeMembro, Igreja, Lider, Membro, Preferencia, UsoIA

AGORA = datetime(2026, 10, 27, 9, 0, tzinfo=FUSO)


def uso(entrada=1000, saida=200, cache=0):
    return NS(input_tokens=entrada, output_tokens=saida, cache_read_input_tokens=cache,
              cache_creation_input_tokens=0, server_tool_use=None)


def texto(t):
    return NS(type="text", text=t)


def ferramenta(nome, entrada, id_="t1"):
    return NS(type="tool_use", name=nome, input=entrada, id=id_)


class ClienteFalso:
    """Devolve as respostas programadas e guarda cada pedido para conferência."""

    def __init__(self, respostas):
        self.respostas = list(respostas)
        self.pedidos = []
        self.beta = NS(messages=NS(create=self._criar))

    def _criar(self, **kw):
        self.pedidos.append(kw)
        r = self.respostas.pop(0)
        if isinstance(r, Exception):
            raise r
        return r


def resp(conteudo, parada="end_turn", u=None):
    return NS(content=conteudo, stop_reason=parada, usage=u or uso())


@pytest.fixture
def s(monkeypatch, tmp_path):
    get_settings.cache_clear()
    monkeypatch.setenv("DADOS_DIR", str(tmp_path))  # nunca a pasta real de dados
    monkeypatch.setenv("ANTHROPIC_API_KEY", "chave-de-teste")
    monkeypatch.setenv("TETO_IA_USD_MES", "20")
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine, expire_on_commit=False)() as sessao:
        cp = Igreja(nome="Cornélio Procópio")
        sessao.add(cp)
        sessao.flush()
        ana = Membro(nome="Ana Teste", igreja_id=cp.id, e_membro=True, classificacao="1. Frequente")
        sessao.add(ana)
        sessao.flush()
        sessao.add_all([Lider(membro_id=ana.id, nome=ana.nome, igreja_id=cp.id, cargo="Ancião(a)",
                              departamento="Ancionato/Diretoria"),
                        FidelidadeMembro(membro_id=ana.id, periodo="2026-09", tipo="dizimo", meses=11),
                        Preferencia(chave="apelido_igreja:central", valor="Cornélio Procópio", origem="pastor")])
        sessao.commit()
        yield sessao
    cerebro.fabrica_cliente = None
    get_settings.cache_clear()


def usar(cliente):
    cerebro.fabrica_cliente = lambda chave: cliente


def test_sem_chave_segue_o_caminho_de_antes(s, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    get_settings.cache_clear()
    usar(ClienteFalso([]))
    assert cerebro.responder("quem são os anciãos?", Contexto(s=s, agora=AGORA)) is None


def test_usa_a_ferramenta_e_responde_com_os_dados_do_banco(s):
    c = ClienteFalso([resp([ferramenta("lideranca", {"igreja": "central", "grupo": "anciãos"})], "tool_use"),
                      resp([texto("*Anciãos — Cornélio Procópio*: Ana Teste (ACMS)")])])
    usar(c)
    r = cerebro.responder("quem cuida da central como ancião?", Contexto(s=s, agora=AGORA))
    assert r.agente == "cerebro" and "Ana Teste" in r.resposta
    resultado = c.pedidos[1]["messages"][-1]["content"][0]
    assert resultado["type"] == "tool_result" and "Ana Teste" in resultado["content"]  # o dado veio do banco
    p = c.pedidos[0]
    assert p["model"] == "claude-opus-5-5" and p["fallbacks"] == "default" and p["betas"] == cerebro.BETAS
    assert p["system"][0]["cache_control"] == {"type": "ephemeral"} and "Cornélio Procópio" in p["system"][0]["text"]
    assert "central = Cornélio Procópio" in p["system"][0]["text"]
    nomes = [t.get("name") for t in p["tools"]]
    assert {"lideranca", "agenda", "web_search"} <= set(nomes)
    assert "acao" not in nomes  # sem executor autorizado, a ferramenta não é oferecida
    assert "terça, 27/10/2026 09:00" in p["messages"][0]["content"]
    gasto = s.scalar(select(UsoIA))
    assert gasto.operacao == "cerebro" and gasto.custo_usd == Decimal("0.016")  # 2000×$4/M + 400×$20/M
    import json
    from pathlib import Path
    linha = Path(get_settings().dados_dir, "uso_cerebro.jsonl").read_text(encoding="utf-8")
    anot = json.loads(linha)
    assert anot["ferramentas"] == ["lideranca"] and anot["voltas"] == 2 and anot["custo_usd"] == 0.016
    assert "ancião" not in linha and "central" not in linha  # para o ajuste: só números, nunca a pergunta


def test_dado_restrito_vai_direto_ao_pastor_e_a_ia_nao_ve(s):
    c = ClienteFalso([resp([ferramenta("fidelidade_pessoa", {"nome": "Ana Teste"})], "tool_use"),
                      resp([texto("Está aí em cima.")])])
    usar(c)
    r = cerebro.responder("a Ana é fiel no dízimo?", Contexto(s=s, agora=AGORA, permitir_restritas=True))
    assert r.resposta.startswith(MARCA_RESTRITA) and "Ana Teste" in r.resposta
    para_ia = c.pedidos[1]["messages"][-1]["content"][0]["content"]
    assert "entregue" in para_ia and "11" not in para_ia and "Ana" not in para_ia


def test_acao_passa_pelo_caminho_de_antes(s):
    c = ClienteFalso([resp([ferramenta("acao", {"pedido": "marcar reunião quinta às 15h"})], "tool_use"),
                      resp([texto("")])])
    usar(c)
    pedidos = []
    legado = lambda t: (pedidos.append(t), Resultado("agenda", "Confirma: reunião quinta 15h? (sim/não)"))[1]
    r = cerebro.responder("marca uma reunião quinta às 15h", Contexto(s=s, agora=AGORA), legado=legado)
    assert pedidos == ["marcar reunião quinta às 15h"] and r.resposta == "Confirma: reunião quinta 15h? (sim/não)"


def test_teto_do_mes_pausa_o_cerebro_e_avisa_uma_vez(s):
    s.add(UsoIA(quando=AGORA, modelo="claude-opus-5-5", operacao="cerebro", tokens_entrada=0, tokens_saida=0,
                segundos_audio=0, custo_usd=Decimal("20.5")))
    s.commit()
    avisos = []
    usar(ClienteFalso([]))
    ctx = Contexto(s=s, agora=AGORA, avisar=avisos.append)
    assert cerebro.responder("oi", ctx) is None and cerebro.responder("oi", ctx) is None
    assert len(avisos) == 1 and "teto do mês" in avisos[0]


def test_falha_na_api_segue_o_caminho_de_antes(s):
    erro = anthropic.APIConnectionError(request=NS(method="POST", url="https://api.anthropic.com"))
    usar(ClienteFalso([erro]))
    assert cerebro.responder("oi", Contexto(s=s, agora=AGORA)) is None


def test_coordenador_usa_o_cerebro_depois_dos_atalhos(s):
    usar(ClienteFalso([resp([texto("Bom dia, pastor! Como posso ajudar?")])]))

    class SemIA:
        def json_chat(self, *a):
            raise AssertionError("com o cérebro ligado, a IA antiga não é chamada")

    r = coordenar("bom dia, tudo certo por aí?", SemIA(), Contexto(s=s, agora=AGORA))
    assert r.agente == "cerebro" and r.resposta.startswith("Bom dia")
    r = coordenar("alertas", SemIA(), Contexto(s=s, agora=AGORA))  # atalho continua sem IA (grátis)
    assert r.intencao == "alertas"


def test_lembra_o_que_o_pastor_ensinou_e_o_distrito_vem_da_configuracao(s, monkeypatch):
    from assessor.agentes.comandos import PREFIXO_INSTRUCAO
    monkeypatch.setenv("DISTRITO_NOME", "Distrito Novo")
    monkeypatch.setenv("CIDADE", "Cidade Nova")
    get_settings.cache_clear()
    s.add(Preferencia(chave=f"{PREFIXO_INSTRUCAO}1", valor="quando eu disser 'culto jovem', é o JA de sábado",
                      origem="pastor"))
    s.commit()
    c = ClienteFalso([resp([texto("Certo!")])])
    usar(c)
    cerebro.responder("oi", Contexto(s=s, agora=AGORA))
    sistema = c.pedidos[0]["system"][0]["text"]
    assert "distrito de Distrito Novo" in sistema and "Cornélio Procópio" in sistema  # igreja do banco, não fixa
    assert "(1) quando eu disser 'culto jovem', é o JA de sábado" in sistema
    assert "💡" in sistema and "Nunca mude nada sozinho" in sistema  # busca melhorias, sem passar das regras
    busca = next(t for t in c.pedidos[0]["tools"] if t.get("name") == "web_search")
    assert busca["user_location"]["city"] == "Cidade Nova"


# ---------------- Assessor de Planejamento (papel do cérebro, 28/10/2026) ----------------

def test_planejador_usa_o_mesmo_cerebro_com_o_papel_e_le_a_agenda_da_anp(s):
    from tests.test_planejamento import pdf
    pdf(s, "anp", 1, [("Semana Santa", datetime(2027, 3, 21).date(), datetime(2027, 3, 27).date(), "")])
    cli = ClienteFalso([resp([ferramenta("planejamento", {"tipo": "anp", "ano": 2027})], "tool_use"),
                        resp([texto("*Plano 2027*\n• Semana Santa de 21 a 27/03")])])
    cerebro.fabrica_cliente = lambda chave: cli
    r = cerebro.responder("monte meu plano de evangelismo de 2027", Contexto(s=s, agora=AGORA), papel="planejamento")
    assert r.resposta == "*Plano 2027*\n• Semana Santa de 21 a 27/03"
    sistema = cli.pedidos[0]["system"]
    assert len(sistema) == 2 and "ASSESSOR DE PLANEJAMENTO PASTORAL" in sistema[1]["text"]
    assert "cache_control" in sistema[0] and "cache_control" not in sistema[1]  # o prompt principal segue em cache
    resultado = cli.pedidos[1]["messages"][-1]["content"][0]["content"]
    assert "Semana Santa" in resultado and "2027-03-21" in resultado


def test_planejador_no_app_nao_faz_acoes(s):
    cli = ClienteFalso([resp([ferramenta("acao", {"pedido": "marcar culto em Uraí dia 9"})], "tool_use"),
                        resp([texto("Para marcar, peça no grupo do WhatsApp.")])])
    cerebro.fabrica_cliente = lambda chave: cli
    r = cerebro.responder("marca culto em Uraí", Contexto(s=s, agora=AGORA), legado=None, papel="planejamento")
    erro = cli.pedidos[1]["messages"][-1]["content"][0]
    assert erro["is_error"] and "não consigo" in json.loads(erro["content"])["erro"]
    assert r.resposta == "Para marcar, peça no grupo do WhatsApp."


def test_ferramenta_planejamento_diz_o_que_falta(s):
    from assessor.ia import ferramentas
    r = ferramentas.executar(Contexto(s=s, agora=AGORA), "planejamento", {"tipo": "anp", "ano": 2027})
    assert "agenda da ANP de 2027" in r.para_ia and not r.erro
    assert ferramentas.executar(Contexto(s=s, agora=AGORA), "planejamento", {"tipo": "outro", "ano": 2027}).erro


@pytest.mark.parametrize("nome", ["fidelidade_pessoa", "escola_sabatina_pessoa", "detalhe_visita", "financas_pessoais"])
def test_restrita_negada_antes_da_consulta_e_da_auditoria(s, monkeypatch, nome):
    from dataclasses import replace
    from assessor.ia import ferramentas
    from assessor.models import LogAuditoria

    def proibida(*args):
        pytest.fail("consulta restrita não autorizada chegou ao banco")

    monkeypatch.setitem(ferramentas.POR_NOME, nome, replace(ferramentas.POR_NOME[nome], executar=proibida))
    r = ferramentas.executar(Contexto(s=s), nome, {})
    assert r.erro and not r.para_pastor
    assert "não autorizada" in json.loads(r.para_ia)["erro"]
    assert s.scalar(select(LogAuditoria)) is None


def test_erro_de_ferramenta_restrita_nao_expoe_conteudo(s, monkeypatch, caplog):
    from dataclasses import replace
    from assessor.ia import ferramentas

    def falhar(*args):
        raise ValueError("SEGREDO_FICTICIO_RESTRITO")

    f = ferramentas.POR_NOME["financas_pessoais"]
    monkeypatch.setitem(ferramentas.POR_NOME, f.nome, replace(f, executar=falhar))
    r = ferramentas.executar(Contexto(s=s, permitir_restritas=True), f.nome, {})
    assert r.erro and not r.para_pastor
    assert "SEGREDO_FICTICIO_RESTRITO" not in r.para_ia + caplog.text


@pytest.mark.parametrize("marca", ["", "🔒 "])
def test_acao_nao_devolve_resposta_legada_ao_prompt(s, marca, caplog):
    segredo = "SEGREDO_FICTICIO_DA_ACAO"
    cli = ClienteFalso([resp([ferramenta("acao", {"pedido": "consultar"})], "tool_use"), resp([texto("")])])
    usar(cli)
    r = cerebro.responder("consulte", Contexto(s=s, agora=AGORA),
                          legado=lambda _: Resultado("financas", marca + segredo))
    assert r.restrito and segredo in r.resposta
    retorno = cli.pedidos[1]["messages"][-1]["content"]
    assert segredo not in json.dumps(retorno) + caplog.text
    assert "entregue" in json.dumps(retorno)


def test_resposta_composta_propaga_restricao_mesmo_sem_marca(s, monkeypatch):
    from assessor.ia import ferramentas

    def executar(ctx, nome, entrada):
        return ferramentas.Resultado('{"entregue": true}', "CONTEUDO_FICTICIO", restrito=True)

    monkeypatch.setattr(ferramentas, "executar", executar)
    cli = ClienteFalso([resp([ferramenta("consulta", {})], "tool_use"), resp([texto("Resumo comum")])])
    usar(cli)
    r = cerebro.responder("consulte", Contexto(s=s, agora=AGORA))
    assert r.restrito and "CONTEUDO_FICTICIO" in r.resposta and "Resumo comum" in r.resposta


def test_erro_da_acao_nao_vai_ao_prompt_ou_log(s, caplog):
    def legado(_):
        raise RuntimeError("SEGREDO_FICTICIO_NO_ERRO")

    r = cerebro._acao({"pedido": "consulte"}, legado)
    assert r.erro and "SEGREDO_FICTICIO_NO_ERRO" not in r.para_ia + caplog.text
