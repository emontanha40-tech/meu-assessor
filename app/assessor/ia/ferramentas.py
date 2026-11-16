"""Caixa de ferramentas da IA (etapa H2): cada ferramenta é uma consulta que o assessor já faz (`dados_*`).

A IA escolhe as ferramentas e cruza os resultados; os números vêm sempre do banco, nunca da IA. Só leitura:
nenhuma ferramenta altera dados (ações com confirmação ficam para a H3).

Ferramentas RESTRITAS (🔒: fidelidade de uma pessoa, Escola Sabatina de uma pessoa, detalhe de visita, finanças
pessoais) não devolvem o dado à IA: o resultado vai direto ao pastor e a IA recebe só "entregue". Decisão do
pastor (27/10/2026): acesso total e rápido, sem que esses dados saiam do computador.
"""
import json
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any, Callable

from sqlalchemy import distinct, select

from assessor import alertas, auditoria, automacoes
from assessor.agentes import acompanhamento, acompanhamento_whatsapp, agenda, itinerario, membros, registro
from assessor.agentes import registro_whatsapp
from assessor.agentes.base import Contexto
from assessor.comum import MARCA_RESTRITA, normalizar
from assessor.config import get_settings
from assessor.ia import custos
from assessor.indicadores import painel
from assessor.models import Igreja, Membro
from assessor.mordomia import fidelidade, fidelidade_whatsapp
from assessor.pastoral import aniversarios, escola_sabatina, escola_sabatina_whatsapp, liderancas, novos_na_fe
from assessor.planejamento import consulta

MAX_ITENS = 150  # listas maiores que isso vão cortadas, com aviso à IA (nunca em silêncio)


class ErroFerramenta(Exception):
    """Pedido que a ferramenta não consegue atender (ex.: igreja inexistente). Vira resposta de erro para a IA."""


@dataclass
class Ferramenta:
    nome: str
    descricao: str
    parametros: dict  # propriedades do JSON Schema
    obrigatorios: list[str]
    executar: Callable[[Contexto, dict], Any]
    restrita: bool = False  # 🔒: o texto vai direto ao pastor
    formatar: Callable[[Any], str] | None = None  # texto do WhatsApp para as restritas

    def definicao(self) -> dict:
        return {"name": self.nome, "description": self.descricao,
                "input_schema": {"type": "object", "properties": self.parametros, "required": self.obrigatorios,
                                 "additionalProperties": False}}


@dataclass
class Resultado:
    para_ia: str  # o que volta para a IA (JSON) — nunca dado restrito
    para_pastor: str = ""  # texto restrito entregue direto
    erro: bool = False
    extras: dict = field(default_factory=dict)
    restrito: bool = False


# ---------------- ajudantes ----------------

def _data(texto: str | None, padrao: date) -> date:
    try:
        return date.fromisoformat(texto) if texto else padrao
    except ValueError as e:
        raise ErroFerramenta(f"data inválida: {texto!r} (use AAAA-MM-DD)") from e


def _igreja(ctx: Contexto, nome: str | None) -> Igreja | None:
    """Nome, palavra própria ou apelido ("central"); vazio = distrito."""
    if not nome or normalizar(nome) in ("distrito", "todas", "todas as igrejas"):
        return None
    igreja, ambigua = liderancas.igreja_da_frase(ctx.s, nome)
    if igreja is None:
        nomes = [i.nome for i in ctx.s.scalars(select(Igreja).order_by(Igreja.nome))]
        raise ErroFerramenta(f"igreja {'ambígua' if ambigua else 'não encontrada'}: {nome!r}. "
                             f"Igrejas do distrito: {', '.join(nomes)}")
    return igreja


def _classificacao(ctx: Contexto, texto: str | None) -> str:
    """"frequentes" → "1. Frequente" (os valores exatos do ACMS)."""
    if not texto:
        return ""
    valores = [v for v in ctx.s.scalars(select(distinct(Membro.classificacao))) if v]
    alvo = normalizar(texto).rstrip("s")
    for v in valores:  # nome inteiro primeiro: "frequentes" é "1. Frequente", não "2. Não frequente"
        if alvo and alvo == normalizar(v.split(". ", 1)[-1]):
            return v
    for v in valores:
        if alvo and alvo in normalizar(v):
            return v
    raise ErroFerramenta(f"classificação não reconhecida: {texto!r}. Existentes: {', '.join(sorted(valores))}")


def _sexo(texto: str | None) -> str:
    t = normalizar(texto or "")
    return "M" if t.startswith(("m", "h")) and not t.startswith("mu") else "F" if t.startswith(("f", "mu")) else ""


def _cortar(lista: list, nome: str = "itens") -> dict:
    if len(lista) <= MAX_ITENS:
        return {nome: lista}
    return {nome: lista[:MAX_ITENS], "aviso": f"lista cortada: mostrando {MAX_ITENS} de {len(lista)}; "
                                              "peça um filtro (igreja, classificação) para ver o resto"}


def _restrito(acao: str):
    """Marca a consulta restrita na auditoria (como no WhatsApp e no app)."""
    def registrar(ctx: Contexto, escopo: str) -> None:
        auditoria.registrar(ctx.s, acao, escopo, "consulta pela IA (resultado direto ao pastor)")
    return registrar


# ---------------- execução de cada ferramenta ----------------

def _agenda(ctx: Contexto, a: dict) -> dict:
    if ctx.agenda is None:
        raise ErroFerramenta("a Google Agenda não está conectada")
    hoje = ctx.agora.date()
    ini = _data(a.get("inicio"), hoje)
    d = agenda.dados_consulta(ctx, ini, _data(a.get("fim"), ini), categoria=a.get("categoria") or None)
    eventos = [{**e, "data": dia["data"]} for dia in d["agenda"]["dias"] for e in dia["eventos"]]
    vezes = Counter(e["titulo"] for e in eventos)
    rotina = sorted(t for t, n in vezes.items() if n >= 3) if not a.get("incluir_rotina") else []
    eventos = [{k: e[k] for k in ("data", "titulo", "inicio", "fim", "dia_inteiro", "calendario")}
               for e in eventos if e["titulo"] not in rotina]
    pausas = [{"data": dia["data"], "motivo": dia["pausa"]} for dia in d["agenda"]["dias"] if dia["pausa"]]
    return {"periodo": [d["agenda"]["inicio"], d["agenda"]["fim"]], "pausas_da_rotina": pausas,
            "rotina_omitida": rotina, **_cortar(eventos, "eventos"), "fonte": "Google Agenda (consultada agora)"}


def _planejamento(ctx: Contexto, a: dict) -> dict:
    """Os PDFs lidos (itinerário, agenda da ANP, departamentais) de um ano, com o atendimento por igreja."""
    tipo = a.get("tipo") or "anp"
    if tipo not in consulta.TIPOS:
        raise ErroFerramenta(f"tipo desconhecido: {tipo!r} (use itinerario, anp ou departamentais)")
    hoje = ctx.agora.date()
    ano = int(a.get("ano") or hoje.year)
    d = consulta.dados_consulta(ctx.s, tipo, ano, hoje, _igreja(ctx, a.get("igreja")))
    eventos = d["eventos"]
    if mes := a.get("mes"):
        ini, fim = f"{ano}-{int(mes):02d}-01", f"{ano}-{int(mes):02d}-31"
        eventos = [e for e in eventos if e["inicio"] <= fim and e["fim"] >= ini]
    eventos = [{k: v for k, v in e.items() if v not in (None, "", False)} for e in eventos]
    fontes = "; ".join(f"{f['pdf']} (versão {f['versao']}, lido em {f['lido_em']})" for f in d["fontes"])
    return {"tipo": d["titulo"], "ano": ano, "anos_com_dados": d["anos"], **_cortar(eventos, "eventos"),
            **({"atendimento_por_igreja": d["por_igreja"]} if d["por_igreja"] is not None else {}),
            **({"falta": d["sem_fonte"]} if d["sem_fonte"] else {}), "fonte": fontes or "nenhum PDF desse ano"}


def _itinerario(ctx: Contexto, a: dict) -> dict:
    hoje = ctx.agora.date()
    ini = _data(a.get("inicio"), hoje)
    return {**itinerario.dados_itinerario(ctx, ini, _data(a.get("fim"), ini + timedelta(29))),
            "fonte": "itinerário em PDF + calendário Itinerário do Google"}


def _pessoa(ctx: Contexto, a: dict) -> dict:
    return membros.dados_pessoa(ctx.s, a["nome"], ctx.agora.date())


def _lideranca(ctx: Contexto, a: dict) -> dict:
    igreja = _igreja(ctx, a.get("igreja"))
    grupo = (a.get("grupo") or "").strip()
    pedido = liderancas.interpretar(grupo) if grupo else None
    if not grupo or (pedido and pedido["todos"]):
        d = membros.dados_por_cargo(ctx.s, [], [], igreja.id if igreja else None, todos=True)
    elif pedido is None:
        raise ErroFerramenta(f"grupo de liderança não reconhecido: {grupo!r} (ex.: anciãos, diáconos, "
                             "diaconisas, tesoureiro, secretária, diretor de jovens, professores da ES)")
    else:
        deptos = [d for c in pedido["categorias"] for d in c.departamentos]
        cargos = list(liderancas.CARGOS_DIRETOR) if pedido["so_diretor"] else []
        d = membros.dados_por_cargo(ctx.s, cargos, deptos, igreja.id if igreja else None,
                                    titulo=" e ".join(c.titulo for c in pedido["categorias"]))
    auditoria.registrar(ctx.s, "membros.lideranca", igreja.nome if igreja else "distrito", f"IA: {grupo or 'todos'}")
    return {**d, **_cortar(d["pessoas"], "pessoas"), "fonte": "cadastro do ACMS"}


def _contar(ctx: Contexto, a: dict) -> dict:
    ig = _igreja(ctx, a.get("igreja"))
    return membros.dados_contar(ctx.s, ig.id if ig else None, _classificacao(ctx, a.get("classificacao")),
                                _sexo(a.get("sexo")))


def _listar(ctx: Contexto, a: dict) -> dict:
    ig = _igreja(ctx, a.get("igreja"))
    d = membros.dados_listar(ctx.s, ig.id if ig else None, _classificacao(ctx, a.get("classificacao")),
                             _sexo(a.get("sexo")))
    return {**d, **_cortar(d["pessoas"], "pessoas")}


def _aniversarios(ctx: Contexto, a: dict) -> dict:
    hoje = ctx.agora.date()
    if a.get("proximos_dias"):
        return aniversarios.dados_semana(ctx.s, hoje, min(int(a["proximos_dias"]), 31))
    ig = _igreja(ctx, a.get("igreja"))
    return membros.dados_aniversarios_mes(ctx.s, int(a.get("mes") or hoje.month), int(a.get("ano") or hoje.year),
                                          ig.id if ig else None)


def _novos_na_fe(ctx: Contexto, a: dict) -> dict:
    ig = _igreja(ctx, a.get("igreja"))
    meses = novos_na_fe.JANELA_MESES if a.get("meses") is None else a["meses"]
    classificacao = _classificacao(ctx, a.get("classificacao"))  # valor EXATO do cadastro (ou erro com os existentes)
    try:
        d = novos_na_fe.dados_novos_na_fe(ctx.s, ctx.agora.date(), ig.id if ig else None, int(meses), classificacao)
    except (TypeError, ValueError) as e:
        raise ErroFerramenta(str(e)) from e
    if not ig and d["total"] > MAX_ITENS:  # distrito grande: totais por igreja; nomes só por igreja
        for linha in d["por_igreja"]:
            linha["pessoas"] = []
        d["aviso"] = f"{d['total']} nomes: mostrando só o total por igreja; peça uma igreja para ver os nomes"
    return d


def _igreja_ficha(ctx: Contexto, a: dict) -> dict:
    ig = _igreja(ctx, a["igreja"])
    if ig is None:
        return painel.dados_distrito(ctx.s, ctx.agora.date())
    return painel.dados_ficha_igreja(ctx.s, ig, ctx.agora.date())


def _distrito(ctx: Contexto, a: dict) -> dict:
    return painel.dados_distrito(ctx.s, ctx.agora.date())


def _indicador(ctx: Contexto, a: dict) -> dict:
    ig = _igreja(ctx, a.get("igreja"))
    if a.get("historico"):
        return painel.dados_historico(ctx.s, a["codigo"], ig)
    return painel.dados_indicador(ctx.s, a["codigo"], ig)


def _alertas(ctx: Contexto, a: dict) -> dict:
    return alertas.dados_alertas(ctx.s, ctx.agora, _igreja(ctx, a.get("igreja")))


def _visitas(ctx: Contexto, a: dict) -> dict:
    hoje = ctx.agora.date()
    tipo = a.get("tipo") or "periodo"
    if tipo == "sem_visita":
        ig = _igreja(ctx, a.get("igreja"))
        return acompanhamento.dados_sem_visita(ctx.s, ig.id if ig else None, hoje)
    if tipo == "estudos":
        return acompanhamento.dados_estudos(ctx.s)
    ini = _data(a.get("inicio"), hoje.replace(day=1))
    fim = _data(a.get("fim"), hoje)
    if tipo == "relatorio":
        return acompanhamento.dados_relatorio(ctx.s, ini, fim)
    return acompanhamento.dados_visitas_periodo(ctx.s, ini, fim)


def _escola_sabatina(ctx: Contexto, a: dict) -> dict:
    ig = _igreja(ctx, a.get("igreja"))
    return escola_sabatina.dados_resumo(ctx.s, ig.id if ig else None)


def _fidelidade_igreja(ctx: Contexto, a: dict) -> dict:
    ig = _igreja(ctx, a.get("igreja"))
    return fidelidade.dados_por_igreja(ctx.s, ig.id if ig else None, a.get("tipo") or "dizimo")


def _manual(ctx: Contexto, a: dict) -> dict:
    from assessor.conhecimento import manual
    if not manual.disponivel():
        raise ErroFerramenta("o Manual da Igreja ainda não foi indexado neste computador")
    trechos = manual.buscar(a["consulta"], 6)
    return {"fonte": "Manual da Igreja Adventista do Sétimo Dia, edição 2025 (CPB)", "trechos": trechos or [],
            "aviso": "" if trechos else "nada encontrado com esses termos; tente sinônimos (ex.: 'eleição', "
                                        "'nomeação', 'oficiais', 'disciplina', 'grupo organizado')"}


def _sistema(ctx: Contexto, a: dict) -> dict:
    return {"automacoes": automacoes.dados_painel(ctx.s, ctx.agora),
            "custo_ia": custos.dados_custos(ctx.s, ctx.agora, get_settings().dolar_brl)}


# restritas: o dado vai direto ao pastor
def _fid_pessoa(ctx: Contexto, a: dict) -> dict:
    _restrito("fidelidade.pessoa")(ctx, a["nome"])
    return fidelidade.dados_pessoa(ctx.s, a["nome"], a.get("tipo") or None)


def _es_pessoa(ctx: Contexto, a: dict) -> dict:
    _restrito("es.pessoa")(ctx, a["nome"])
    return escola_sabatina.dados_pessoa(ctx.s, a["nome"])


def _detalhe_visita(ctx: Contexto, a: dict) -> dict:
    _restrito("visita.detalhes")(ctx, str(a["numero"]))
    return acompanhamento.dados_detalhes_visita(ctx.s, int(a["numero"]))


def _financas(ctx: Contexto, a: dict) -> dict | None:
    _restrito("financas.mes")(ctx, "")
    return registro.dados_mes(ctx.s, ctx.agora.date(), maiores=5)


# ---------------- o catálogo ----------------

_IGREJA = {"type": "string", "description": "Nome da igreja (ou apelido, como 'central'). Vazio = distrito todo."}
_INI = {"type": "string", "description": "Data inicial AAAA-MM-DD"}
_FIM = {"type": "string", "description": "Data final AAAA-MM-DD"}
_NOME = {"type": "string", "description": "Nome da pessoa (pode ser parcial)"}


def _codigos() -> str:
    return ", ".join(f"{c} ({n})" for c, n in painel.nomes_indicadores().items())


FERRAMENTAS: list[Ferramenta] = [
    Ferramenta("agenda", "Compromissos da Google Agenda do pastor num período (até 31 dias), já com as pausas da "
               "rotina (viagens, férias). Por padrão omite o que se repete 3+ vezes (rotina diária).",
               {"inicio": _INI, "fim": _FIM,
                "categoria": {"type": "string", "description": "Opcional: anp, associacao, eventos, itinerario, "
                              "rotina, visitas, estudos, reunioes, pessoal, distritais"},
                "incluir_rotina": {"type": "boolean", "description": "true para incluir a rotina repetida"}},
               ["inicio"], _agenda),
    Ferramenta("itinerario", "Itinerário pastoral (cultos, santa ceia, comissões nas igrejas) num período.",
               {"inicio": _INI, "fim": _FIM}, ["inicio"], _itinerario),
    Ferramenta("pessoa", "Ficha de um membro: igreja, nascimento/idade, WhatsApp, e-mail, cargos, batismo. "
               "Se houver várias pessoas com o nome, devolve as opções.", {"nome": _NOME}, ["nome"], _pessoa),
    Ferramenta("lideranca", "Líderes e oficiais por igreja (cadastro do ACMS), com cargos e WhatsApp. 'grupo' em "
               "linguagem livre: 'anciãos', 'diáconos e diaconisas', 'tesoureiro', 'diretor de jovens', "
               "'professores da escola sabatina'; vazio = toda a liderança.",
               {"igreja": _IGREJA, "grupo": {"type": "string", "description": "Grupo pedido, em português"}},
               [], _lideranca),
    Ferramenta("contar_membros", "Quantos membros, por igreja, classificação (frequente, não frequente, a resgatar, "
               "a transferir) e sexo, com a divisão por classificação.",
               {"igreja": _IGREJA, "classificacao": {"type": "string"}, "sexo": {"type": "string",
                                                                                 "description": "homens/mulheres"}},
               [], _contar),
    Ferramenta("listar_membros", "Lista de membros (nome, igreja, classificação, contato) com os mesmos filtros.",
               {"igreja": _IGREJA, "classificacao": {"type": "string"}, "sexo": {"type": "string"}},
               [], _listar),
    Ferramenta("aniversarios", "Aniversariantes: de um mês (mes/ano/igreja) ou dos próximos N dias (proximos_dias).",
               {"mes": {"type": "integer"}, "ano": {"type": "integer"}, "igreja": _IGREJA,
                "proximos_dias": {"type": "integer"}}, [], _aniversarios),
    Ferramenta("novos_na_fe", "Novos na fé: membros batizados (batismo, rebatismo ou profissão de fé) nos últimos "
               "12 meses (ou `meses`), de uma igreja ou uma linha por igreja. Vem da Data de Batismo do cadastro do "
               "ACMS; informa membros sem essa data. Com `classificacao` (ex.: frequentes, a resgatar) filtra pelo valor "
               "exato do cadastro; sempre traz a contagem por classificação de cada igreja.",
               {"igreja": _IGREJA, "meses": {"type": "integer", "description": "janela em meses (padrão 12)"},
                "classificacao": {"type": "string", "description": "classificação GER (ex.: frequentes, a resgatar)"}},
               [], _novos_na_fe),
    Ferramenta("ficha_igreja", "Tudo de uma igreja: cadastro, 7Mount (C1S1 e Integrados), todos os indicadores do "
               "Power BI, fidelidade agregada, Escola Sabatina, cruzamentos ACMS×Power BI, visitas. Fontes incluídas.",
               {"igreja": _IGREJA}, ["igreja"], _igreja_ficha),
    Ferramenta("distrito", "Visão do distrito: totais e uma linha por igreja (membros, frequentes, C1S1, "
               "dizimistas, comunhão, presença na ES, dízimo regular).", {}, [], _distrito),
    Ferramenta("indicador", "Um indicador do Power BI (distrito ou igreja), nos boletins que o têm; "
               "historico=true para a evolução mês a mês. Códigos: " + _codigos(),
               {"codigo": {"type": "string"}, "igreja": _IGREJA, "historico": {"type": "boolean"}},
               ["codigo"], _indicador),
    Ferramenta("alertas", "Alertas ligados: metas, quedas, chamada da ES não lançada, dízimo, leituras atrasadas e "
               "falhas de automação, por igreja.", {"igreja": _IGREJA}, [], _alertas),
    Ferramenta("acompanhamento", "Visitas e estudos bíblicos registrados pelo pastor. tipo: 'periodo' (visitas "
               "entre inicio e fim), 'relatorio' (relatório pastoral do período), 'sem_visita' (há mais tempo sem "
               "visita, por igreja), 'estudos' (estudos em andamento).",
               {"tipo": {"type": "string", "enum": ["periodo", "relatorio", "sem_visita", "estudos"]},
                "inicio": _INI, "fim": _FIM, "igreja": _IGREJA}, ["tipo"], _visitas),
    Ferramenta("escola_sabatina", "Escola Sabatina por igreja ou distrito (Minha ES e Power BI): presença, "
               "participação, matriculados.", {"igreja": _IGREJA}, [], _escola_sabatina),
    Ferramenta("fidelidade_igreja", "Fidelidade AGREGADA (sem nomes, sem valores): quantos são recorrentes, "
               "sazonais, pontuais e sem registro, por igreja e classe.",
               {"igreja": _IGREJA, "tipo": {"type": "string", "enum": ["dizimo", "oferta"]}}, [], _fidelidade_igreja),
    Ferramenta("manual_da_igreja", "Busca no Manual da Igreja Adventista (edição 2025) os trechos sobre um "
               "assunto: organização de igrejas e grupos, membros, transferências, disciplina, oficiais e "
               "departamentos, eleições e comissão de nomeações, cerimônias, normas. Devolve trechos com capítulo e "
               "página. Busque de novo com outros termos se precisar.",
               {"consulta": {"type": "string", "description": "Assunto ou palavras-chave, em português"}},
               ["consulta"], _manual),
    Ferramenta("planejamento", "Agendas em PDF de um ANO inteiro (ou de um mês): 'anp' = agenda e calendário "
               "oficial da Associação (Missão Calebe, 10 Dias de Oração, Semana Santa, Semana da Primavera, "
               "concílios, eventos por departamento); 'itinerario' = itinerário do pastor, com o atendimento por "
               "igreja (quantos compromissos no ano, último e próximo, inclusive igrejas sem nenhum); "
               "'departamentais' = itinerário dos departamentais. Use para planejar o ano e o evangelismo. Se o ano "
               "não tiver PDF, o resultado diz o que falta.",
               {"tipo": {"type": "string", "enum": ["anp", "itinerario", "departamentais"]},
                "ano": {"type": "integer", "description": "Ano, ex.: 2027"},
                "mes": {"type": "integer", "description": "Opcional: 1 a 12"}, "igreja": _IGREJA},
               ["tipo", "ano"], _planejamento),
    Ferramenta("sistema", "Situação das automações do assessor e custo da IA.", {}, [], _sistema),
    # 🔒 restritas
    Ferramenta("fidelidade_pessoa", "🔒 Fidelidade (dízimo/oferta) de UMA pessoa. O resultado vai direto ao "
               "pastor; você recebe só a confirmação de entrega — não comente o dado.",
               {"nome": _NOME, "tipo": {"type": "string", "enum": ["dizimo", "oferta"]}}, ["nome"], _fid_pessoa,
               restrita=True, formatar=fidelidade_whatsapp.pessoa),
    Ferramenta("escola_sabatina_pessoa", "🔒 Presença de UMA pessoa na Escola Sabatina. Resultado direto ao pastor.",
               {"nome": _NOME}, ["nome"], _es_pessoa, restrita=True, formatar=escola_sabatina_whatsapp.pessoa),
    Ferramenta("detalhe_visita", "🔒 Detalhes sigilosos de uma visita (pelo número). Resultado direto ao pastor.",
               {"numero": {"type": "integer"}}, ["numero"], _detalhe_visita, restrita=True,
               formatar=acompanhamento_whatsapp.detalhes_visita),
    Ferramenta("financas_pessoais", "🔒 Ganhos e gastos pessoais do pastor no mês. Resultado direto ao pastor.",
               {}, [], _financas, restrita=True, formatar=registro_whatsapp.situacao_do_mes),
]
POR_NOME = {f.nome: f for f in FERRAMENTAS}


def definicoes(permitir_restritas: bool = False) -> list[dict]:
    """Lista estável (mesma ordem sempre: o cache da API depende disso)."""
    return [f.definicao() for f in FERRAMENTAS if permitir_restritas or not f.restrita]


def executar(ctx: Contexto, nome: str, entrada: dict) -> Resultado:
    f = POR_NOME.get(nome)
    if f is None:
        return Resultado(json.dumps({"erro": f"ferramenta desconhecida: {nome}"}), erro=True)
    if f.restrita and not ctx.permitir_restritas:
        return Resultado(json.dumps({"erro": "consulta restrita não autorizada neste canal"}), erro=True)
    if f.restrita:
        # Nem uma exceção da consulta/formatação pode devolver conteúdo restrito à IA ou aos logs.
        try:
            dados = f.executar(ctx, entrada or {})
            texto = f.formatar(dados) if f.formatar else str(dados)
        except Exception:
            return Resultado(json.dumps({"erro": "não foi possível concluir a consulta restrita"}), erro=True)
        if not texto.startswith(MARCA_RESTRITA):
            texto = f"{MARCA_RESTRITA} {texto}"
        return Resultado(json.dumps({"entregue": True, "aviso": "dado restrito entregue direto ao pastor; não "
                                     "repita nem comente o conteúdo"}, ensure_ascii=False),
                         para_pastor=texto, restrito=True)
    try:
        dados = f.executar(ctx, entrada or {})
    except ErroFerramenta as e:
        return Resultado(json.dumps({"erro": str(e)}, ensure_ascii=False), erro=True)
    except KeyError as e:
        return Resultado(json.dumps({"erro": f"faltou o parâmetro {e}"}, ensure_ascii=False), erro=True)
    return Resultado(json.dumps(dados, ensure_ascii=False, default=str))
