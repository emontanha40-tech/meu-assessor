"""Controle operacional das automações: catálogo, registro das execuções, novas tentativas, pausa e reexecução.

Cada rotina do agendador passa por `executar`, que:
- não roda se a automação estiver pausada;
- grava a execução (início, fim, situação, resultado, erro, tentativa); as checagens que não tinham nada a fazer
  ("fora do horário", "já feito hoje") não são gravadas;
- não deixa a mesma automação rodar duas vezes ao mesmo tempo;
- em falha, tenta de novo no máximo MAX_TENTATIVAS vezes por dia, com INTERVALO_TENTATIVA entre elas, e avisa
  o grupo uma vez quando desiste (até o dia seguinte ou até o pastor mandar "reexecutar").

Nenhuma automação nova roda sem aprovação: só entra aqui o que já foi aprovado pelo pastor.
A matriz completa (objetivo, fonte, frequência, permissões…) está em docs/AUTOMACOES.md.
"""

from assessor.politica_operacional import Efeito, exigir_efeito
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from assessor.agentes.base import FUSO
from assessor.comum import normalizar
from assessor.models import Automacao, ExecucaoAutomacao
from assessor.seguranca import descrever_falha

MAX_TENTATIVAS = 3
INTERVALO_TENTATIVA = timedelta(minutes=10)
EM_ANDAMENTO_MAX = timedelta(minutes=30)  # passou disso, uma execução "em andamento" é considerada travada


@dataclass(frozen=True)
class Definicao:
    codigo: str
    nome: str
    objetivo: str
    fonte: str
    frequencia: str
    apelidos: tuple[str, ...]  # palavras que o pastor usa nos comandos ("reexecutar resumo")


CATALOGO = (
    Definicao("pausas_rotina", "Pausas da rotina",
              "Adaptar a rotina semanal ao itinerário e às viagens (pausas automáticas)",
              "Google Agenda e itinerário pastoral", "1 vez por dia, de manhã",
              ("pausas", "pausas da rotina", "pausas automaticas")),
    Definicao("resumo_diario", "Resumo diário",
              "Agenda de hoje e fechamento de ontem no grupo",
              "Google Agenda, registros e finanças", "1 vez por dia, a partir da hora do resumo (até 14h)",
              ("resumo", "resumo diario", "resumo da manha")),
    Definicao("aniversarios", "Aniversariantes do dia",
              "Propor no grupo as felicitações do dia (o envio depende do pastor)",
              "Cadastro do ACMS e contatos", "1 vez por dia, a partir da hora do resumo (até 14h)",
              ("aniversarios", "aniversariantes", "aniversario")),
    Definicao("lembrete_indicadores", "Lembrete dos boletins do Power BI",
              "Avisar no dia em que cada boletim costuma atualizar, até a leitura ser gravada",
              "Calendário dos boletins (C1S1 ~dia 9, Integrados ~dia 16)", "nos dias de atualização, a cada 2 dias",
              ("lembrete", "lembretes", "indicadores", "boletim", "boletins", "power bi")),
    Definicao("copia_banco", "Conferência da cópia do banco",
              "Conferir se a cópia de segurança de hoje foi feita",
              "Pasta app/dados/backups (serviço backup)", "1 vez por dia, de manhã",
              ("copia", "copia do banco", "backup", "copia de seguranca")),
)
POR_CODIGO = {d.codigo: d for d in CATALOGO}

# Preenchido pelo agendador ao iniciar: o que cada automação executa (forcar=True ignora horário e "já feito hoje")
TAREFAS: dict[str, Callable[[bool], str]] = {}
SESSAO_FACTORY = None
AVISAR: Callable[[str], None] | None = None


def registrar(sessao_factory, tarefas: dict[str, Callable[[bool], str]], avisar: Callable[[str], None] | None) -> None:
    global SESSAO_FACTORY, AVISAR
    SESSAO_FACTORY, AVISAR = sessao_factory, avisar
    TAREFAS.clear()
    TAREFAS.update(tarefas)


def _local(d: datetime) -> datetime:
    """Datas do banco: o Postgres devolve com fuso; o SQLite (testes), sem. Sem fuso = horário de Brasília."""
    return d.replace(tzinfo=FUSO) if d.tzinfo is None else d.astimezone(FUSO)


def garantir(s: Session, codigo: str) -> Automacao:
    auto = s.scalar(select(Automacao).where(Automacao.codigo == codigo))
    if auto is None:
        auto = Automacao(codigo=codigo, ativa=True, motivo_pausa="")
        s.add(auto)
        s.flush()
    return auto


def _do_dia(s: Session, codigo: str, chave: str, status: str) -> list[ExecucaoAutomacao]:
    return list(s.scalars(select(ExecucaoAutomacao).where(
        ExecucaoAutomacao.codigo == codigo, ExecucaoAutomacao.chave == chave, ExecucaoAutomacao.status == status)
        .order_by(ExecucaoAutomacao.inicio)))


def executar(sessao_factory, codigo: str, tarefa: Callable[[], str], agora: datetime | None = None,
             origem: str = "agendador", avisar: Callable[[str], None] | None = None) -> str:
    """Roda uma automação com registro, limite de tentativas e proteção contra execução dupla."""
    exigir_efeito(Efeito.ROTINA)
    relogio = (lambda: agora) if agora is not None else (lambda: datetime.now(FUSO))
    inicio = relogio()
    chave = inicio.date().isoformat()
    with sessao_factory() as s:
        ativa = garantir(s, codigo).ativa
        s.commit()  # a automação passa a constar no painel desde a primeira checagem
        falhas = _do_dia(s, codigo, chave, "falha")
        if origem == "agendador":
            if not ativa:
                return "pulado:pausada"
            if len(falhas) >= MAX_TENTATIVAS:
                return "pulado:limite_de_tentativas"
            if falhas and inicio - _local(falhas[-1].inicio) < INTERVALO_TENTATIVA:
                return "pulado:aguardando_nova_tentativa"
        andamento = s.scalar(select(ExecucaoAutomacao).where(
            ExecucaoAutomacao.codigo == codigo, ExecucaoAutomacao.status == "em_andamento")
            .order_by(ExecucaoAutomacao.inicio.desc()).limit(1))
        if andamento is not None and inicio - _local(andamento.inicio) < EM_ANDAMENTO_MAX:
            return "pulado:em_andamento"
        ex = ExecucaoAutomacao(codigo=codigo, chave=chave, origem=origem, status="em_andamento", inicio=inicio,
                               tentativa=len(falhas) + 1, resultado="", erro="")
        s.add(ex)
        s.commit()
        ex_id = ex.id
    try:
        r = tarefa()
    except Exception as e:  # noqa: BLE001 — registra qualquer falha; as outras automações seguem
        with sessao_factory() as s:
            ex = s.get(ExecucaoAutomacao, ex_id)
            ex.status, ex.fim = "falha", relogio()
            ex.resultado = descrever_falha(e)
            ex.erro = ex.resultado
            desistiu = origem == "agendador" and ex.tentativa >= MAX_TENTATIVAS
            resultado = ex.resultado
            s.commit()
        aviso = avisar or AVISAR
        if desistiu and aviso is not None:
            d = POR_CODIGO.get(codigo)
            nome = d.nome if d else codigo
            apelido = d.apelidos[0] if d else codigo
            aviso(f"⚠️ A automação *{nome}* falhou {MAX_TENTATIVAS} vezes hoje e ficou parada até amanhã.\n"
                  f"Último erro: {resultado}\nPara tentar de novo agora: *reexecutar {apelido}*")
        return f"falha:{resultado}"
    with sessao_factory() as s:
        ex = s.get(ExecucaoAutomacao, ex_id)
        if r.startswith("pulado:") and origem == "agendador":
            s.delete(ex)  # checagem sem nada a fazer: não vale um registro
        else:
            ex.status, ex.fim, ex.resultado = "sucesso", relogio(), r[:200]
        s.commit()
    return r


# ---------------- comandos do pastor ----------------

def identificar(texto: str) -> str | None:
    """Qual automação o pastor citou ("resumo", "aniversários", "lembrete"…)."""
    t = f" {normalizar(texto)} "
    achados = [d.codigo for d in CATALOGO if any(f" {normalizar(a)} " in t for a in d.apelidos)]
    return achados[0] if len(achados) == 1 else None


def pausar(s: Session, codigo: str, motivo: str = "") -> str:
    auto = garantir(s, codigo)
    auto.ativa, auto.motivo_pausa = False, motivo[:160]
    s.commit()
    return (f"⏸️ Pausei a automação *{POR_CODIGO[codigo].nome}*. Ela não roda até você mandar "
            f"*retomar automação {POR_CODIGO[codigo].apelidos[0]}*.")


def retomar(s: Session, codigo: str) -> str:
    auto = garantir(s, codigo)
    auto.ativa, auto.motivo_pausa = True, ""
    s.commit()
    return f"▶️ A automação *{POR_CODIGO[codigo].nome}* voltou a rodar normalmente."


def reexecutar(codigo: str) -> str:
    """Roda agora, mesmo fora do horário ou já feita hoje (pedido do pastor)."""
    exigir_efeito(Efeito.ROTINA)
    tarefa = TAREFAS.get(codigo)
    if tarefa is None or SESSAO_FACTORY is None:
        return "O agendador não está ativo agora, então não consigo rodar essa automação."
    r = executar(SESSAO_FACTORY, codigo, lambda: tarefa(True), origem="manual")
    nome = POR_CODIGO[codigo].nome
    if r.startswith("falha:"):
        return f"❌ Rodei *{nome}*, mas deu erro: {r.removeprefix('falha:')}"
    if r == "pulado:em_andamento":
        return f"A automação *{nome}* já está rodando agora. Espere um pouco e confira em *automações*."
    return f"✅ Rodei *{nome}* agora. Resultado: {r}"


# ---------------- painel ----------------

def dados_painel(s: Session, agora: datetime | None = None) -> dict:
    """Situação de cada automação, só dados (para o grupo e para o aplicativo)."""
    agora = agora or datetime.now(FUSO)
    chave = agora.date().isoformat()
    itens = []
    for d in CATALOGO:
        auto = s.scalar(select(Automacao).where(Automacao.codigo == d.codigo))
        ultima = s.scalar(select(ExecucaoAutomacao).where(ExecucaoAutomacao.codigo == d.codigo)
                          .order_by(ExecucaoAutomacao.inicio.desc()).limit(1))
        itens.append({
            "codigo": d.codigo, "nome": d.nome, "objetivo": d.objetivo, "fonte": d.fonte, "frequencia": d.frequencia,
            "comando": d.apelidos[0], "ativa": auto.ativa if auto else True,
            "motivo_pausa": auto.motivo_pausa if auto else "",
            "falhas_hoje": len(_do_dia(s, d.codigo, chave, "falha")),
            "ultima": {"status": ultima.status, "origem": ultima.origem, "inicio": _local(ultima.inicio).isoformat(),
                       "resultado": ultima.resultado} if ultima else None,
        })
    return {"agora": agora.isoformat(), "max_tentativas": MAX_TENTATIVAS, "automacoes": itens}
