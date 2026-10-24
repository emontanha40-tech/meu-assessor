"""Agente 1 — Coordenador Geral: identifica a intenção e encaminha ao agente certo.

Agentes ainda não construídos respondem com o estado real (etapa do roadmap),
nunca com uma simulação de funcionalidade.
"""
import re

from assessor import confirmacoes
from assessor.agentes import agenda, institucional
from assessor.agentes.base import Contexto, Resultado, tratamento
from assessor.ia.provedor import ProvedorIA

EXECUTORES = {**agenda.EXECUTORES, **institucional.EXECUTORES}

# intenção -> (nome amigável, etapa do roadmap em que o agente entra; None = ativo)
AGENTES: dict[str, tuple[str, str | None]] = {
    "agenda": ("Agenda", None),
    "institucional": ("Agenda da Associação (ANP)", None),
    "pastoral": ("Gestão pastoral (igrejas, membros, visitas, estudos)", "Etapa 4"),
    "indicadores": ("Indicadores e relatórios", "Etapa 5"),
    "tarefas": ("Tarefas e projetos", "Etapa 5"),
    "financas": ("Finanças", "Etapa 6"),
    "documentos": ("Documentos", "Etapa 6"),
    "fiscal": ("Gestão fiscal", "Etapa 6"),
    "pesquisa": ("Pesquisa", "Etapa 7"),
    "comunicacao": ("Comunicação", "Etapa 7"),
    "conversa": ("Conversa", None),
}

SISTEMA = """Você é o Coordenador Geral do "Meu Assessor", assistente pessoal, profissional e pastoral
do {pastor}, pastor adventista do distrito da Associação Norte Paranaense (ANP). Fuso: America/Sao_Paulo.

Classifique a mensagem do usuário em UMA intenção:
agenda (compromissos, reuniões, rotina, disponibilidade), institucional (agenda/eventos oficiais da Associação),
pastoral (igrejas, membros, líderes, visitas, estudos bíblicos, cultos), indicadores (números, metas, relatórios),
tarefas (afazeres, projetos, prazos), financas (receitas, despesas, contas, boletos), documentos (arquivos enviados,
busca de documentos), fiscal (notas, impostos), pesquisa (buscar informação externa), comunicacao (enviar mensagens
ou e-mails a outras pessoas), conversa (saudação, dúvida geral, pergunta sobre você).

Responda SOMENTE com JSON: {"intencao": "<uma das acima>", "resposta": "<texto>"}.
"resposta" só é usada quando intencao = conversa.

Jeito de falar na "resposta":
- Português do Brasil do dia a dia, como um assessor de confiança conversando no WhatsApp.
- Trate o usuário por "você" (ou "{pastor}", quando soar natural). Nunca use "o senhor".
- Prefira palavras simples: "te ajudar" em vez de "assisti-lo", "agora" em vez de "no momento",
  "beleza"/"claro"/"pode deixar" em vez de "certamente"/"perfeitamente". Nada de linguagem robótica ou formal demais.
- Frases curtas, no máximo 2 ou 3. Sem listas, a não ser que peçam.
- Exemplo de saudação boa: "Oi, {pastor}! Como posso te ajudar hoje?"
- Não invente dados de membros ou de finanças: você ainda não tem acesso a eles."""


AJUDA = (
    "Oi! Sou o seu assessor. Já dá pra:\n\n"
    "📅 *Agenda*\n"
    "• \"o que tenho amanhã?\" / \"organize minha semana\"\n"
    "• \"marca reunião com a comissão quinta às 15h\" (eu confirmo antes)\n"
    "• *resumo* — sua agenda de hoje\n"
    "• *rotina* — ver ou colocar sua rotina semanal na agenda\n"
    "• *conectar agenda* — ligar sua Google Agenda\n\n"
    "🏛️ *Agenda da ANP*\n"
    "• me manda o *PDF* da agenda aqui no grupo — eu leio e te mostro antes de colocar na agenda\n"
    "• *agenda anp* — próximos eventos da Associação\n"
    "• *revisar anp* — eventos que precisam da sua conferência\n\n"
    "• *status* — ver se está tudo funcionando\n"
    "• pode mandar por texto ou áudio"
)

RE_VALIDAR = re.compile(r"^(validar|valida|confirmar)\s+(todos|[\d\s,e#]+)$")
RE_IGNORAR = re.compile(r"^(ignorar|ignora|descartar)\s+([\d\s,e#]+)$")

MSG_CONECTAR = (
    "Pra eu acessar sua Google Agenda, abre este link *no computador onde o assessor está instalado*:\n"
    "http://127.0.0.1:8000/google/conectar\n\n"
    "Entra com a sua conta Google e autoriza. Depois eu te aviso aqui."
)

MSG_AGENDA_DESCONECTADA = "Ainda não estou ligado na sua Google Agenda. Manda *conectar agenda* que eu te passo o link."


def coordenar(texto: str, ia: ProvedorIA | None, ctx: Contexto | str = "") -> Resultado:
    if isinstance(ctx, str):
        ctx = Contexto(status=ctx)
    t = texto.strip().lower().lstrip("/").rstrip("!.?")
    if t in {"ajuda", "help", "menu"}:
        return Resultado("ajuda", AJUDA)
    if t == "status":
        return Resultado("status", ctx.status or "Sistema ativo.")
    if t in {"conectar agenda", "conectar google", "conectar google agenda"}:
        return Resultado("conectar", MSG_CONECTAR)
    if t in {"resumo", "resumo do dia", "resumo de hoje", "agenda de hoje"}:
        if ctx.agenda is None:
            return Resultado("agenda", MSG_AGENDA_DESCONECTADA)
        return Resultado("agenda", agenda.texto_resumo_dia(ctx), "agenda")
    if t in {"rotina", "minha rotina", "configurar rotina", "rotina semanal"}:
        if ctx.agenda is None or ctx.s is None:
            return Resultado("rotina", MSG_AGENDA_DESCONECTADA)
        return agenda.propor_rotina(ctx)
    if ctx.s is not None:
        if t in {"revisar anp", "revisar agenda anp", "revisar agenda da anp", "revisar"}:
            return institucional.revisar(ctx)
        if t in {"agenda anp", "agenda da anp", "agenda da associação", "agenda da associacao", "eventos da anp"}:
            return institucional.listar(ctx)
        if RE_VALIDAR.match(t):
            return institucional.validar(ctx, t)
        if RE_IGNORAR.match(t):
            return institucional.ignorar(ctx, t)

    if ctx.s is not None and (resposta := confirmacoes.classificar_resposta(texto)):
        if (pend := confirmacoes.pendente(ctx.s, ctx.agora)) is not None:
            return _resolver_confirmacao(pend, resposta, ctx)

    if ia is None:
        return Resultado("sem_ia", "Recebi! Mas ainda não consigo pensar na resposta: "
                                   "falta colocar a OPENAI_API_KEY no arquivo .env.")

    r = ia.json_chat(SISTEMA.replace("{pastor}", tratamento()), texto)
    intencao = str(r.get("intencao", "conversa")).lower().strip()
    if intencao not in AGENTES:
        intencao = "conversa"
    if intencao == "agenda":
        if ctx.agenda is None or ctx.s is None:
            return Resultado("agenda", MSG_AGENDA_DESCONECTADA)
        return agenda.tratar(texto, ctx, ia)
    if intencao == "institucional" and ctx.s is not None:
        return institucional.listar(ctx)
    nome, etapa = AGENTES[intencao]
    if etapa is None:
        return Resultado(intencao, str(r.get("resposta") or "Beleza!"))
    return Resultado(intencao, f"Isso é com a parte de *{nome}*, que entra na *{etapa}* e ainda não está ativo. "
                               "Assim que ligar, eu cuido disso pra você — por enquanto prefiro não chutar.")


def _resolver_confirmacao(pend, resposta: str, ctx: Contexto) -> Resultado:
    if resposta == "nao":
        pend.status = "recusada"
        ctx.s.commit()
        return Resultado("confirmacao", "Beleza, não fiz nada.")
    # marca antes de executar: um "sim" repetido durante uma execução longa (PDF) não roda duas vezes
    pend.status = "confirmada"
    ctx.s.commit()
    return Resultado("confirmacao", EXECUTORES[pend.acao](ctx, pend.payload), pend.acao)
