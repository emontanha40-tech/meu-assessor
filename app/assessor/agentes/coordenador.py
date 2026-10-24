"""Agente 1 — Coordenador Geral: identifica a intenção e encaminha ao agente certo.

Agentes ainda não construídos respondem com o estado real (etapa do roadmap),
nunca com uma simulação de funcionalidade.
"""
import re

from assessor import confirmacoes
from assessor.agentes import agenda, institucional, registro, resumo
from assessor.agentes.base import Contexto, Resultado, com_historico, tratamento
from assessor.ia.provedor import ProvedorIA
from assessor.pastoral import aniversarios

EXECUTORES = {**agenda.EXECUTORES, **institucional.EXECUTORES}

# intenção -> (nome amigável, etapa do roadmap em que o agente entra; None = ativo)
AGENTES: dict[str, tuple[str, str | None]] = {
    "agenda": ("Agenda", None),
    "institucional": ("Agenda da Associação (ANP)", None),
    "registro": ("Registros", None),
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
registro (o usuário CONTA algo para anotar: um gasto, um dinheiro que recebeu, uma ideia ou uma tarefa —
ex.: "gastei 30 de gasolina", "paguei a luz, 180", "recebi o salário, 5 mil", "caiu o reembolso de 200",
"devolvi o dízimo, 500", "ideia: série sobre família", "tarefa: ligar pro ancião"),
agenda (consultar ou marcar compromissos: reuniões, rotina, disponibilidade — e também MARCAR/AGENDAR uma visita
pastoral ou um estudo bíblico, ex.: "marque uma visita pra família Silva sábado às 15h"),
institucional (agenda/eventos oficiais da Associação),
pastoral (cadastro de igrejas, membros, líderes; histórico de visitas e estudos; cultos — exceto agendar, que é agenda),
indicadores (números, metas, relatórios),
tarefas (perguntas sobre afazeres, projetos, prazos), financas (perguntas sobre receitas, despesas, contas,
boletos — não é anotar um gasto/ganho, isso é registro), documentos (arquivos enviados,
busca de documentos), fiscal (notas, impostos), pesquisa (buscar informação externa), comunicacao (enviar mensagens
ou e-mails a outras pessoas), conversa (saudação, dúvida geral, pergunta sobre você).

Se a mensagem atual for continuação da conversa recente ("me refiro a hoje", "e amanhã?", "pode ser às 16h"),
classifique pela conversa (ex.: continuação de uma pergunta de agenda = agenda).

Responda SOMENTE com JSON: {"intencao": "<uma das acima>", "resposta": "<texto>"}.
"resposta" só é usada quando intencao = conversa.

O que você JÁ faz: consultar e marcar compromissos na Google Agenda (com confirmação), rotina semanal, resumo
diário às 06:30, ler o PDF da agenda da ANP, anotar ganhos e gastos (texto ou áudio) na planilha, dizer quanto
entrou e saiu no mês, anotar ideias e tarefas, mostrar os aniversariantes (com o cadastro dos membros do ACMS)
e enviar a felicitação de aniversário a cada pessoa SÓ quando o pastor manda ("enviar 1").
O que você AINDA NÃO faz: enviar outras mensagens ou e-mails para outras pessoas, responder perguntas sobre
membros e cargos, relatórios de indicadores, guardar outros documentos. Se perguntarem se você faz algo dessa lista ou que não está
em nenhuma das duas, diga com clareza que ainda não faz — nunca diga que faz algo que não está em "JÁ faz".

Jeito de falar na "resposta":
- Português do Brasil do dia a dia, como um assessor de confiança conversando no WhatsApp.
- Trate o usuário por "você" (ou "{pastor}", quando soar natural). Nunca use "o senhor".
- Prefira palavras simples: "te ajudar" em vez de "assisti-lo", "agora" em vez de "no momento",
  "beleza"/"claro"/"pode deixar" em vez de "certamente"/"perfeitamente". Nada de linguagem robótica ou formal demais.
- Frases curtas, no máximo 2 ou 3. Sem listas, a não ser que peçam.
- Exemplo de saudação boa: "Oi, {pastor}! Como posso te ajudar hoje?"
- Não invente dados de membros, agenda ou finanças."""


AJUDA = (
    "Oi! Sou o seu assessor. Já dá pra:\n\n"
    "💵 *Finanças* (texto ou áudio)\n"
    "• \"gastei 30 de gasolina\" / \"paguei a luz, 180\"\n"
    "• \"recebi o salário, 5 mil\" / \"caiu o reembolso de 200\"\n"
    "• \"ideia: …\" / \"tarefa: …\"\n"
    "Vai pra planilha, e o resumo da manhã traz o que entrou e saiu ontem e o saldo do mês.\n\n"
    "📅 *Agenda*\n"
    "• \"o que tenho amanhã?\" / \"organize minha semana\"\n"
    "• \"marca reunião com a comissão quinta às 15h\" (eu confirmo antes)\n"
    "• *resumo* — sua agenda de hoje\n"
    "• *rotina* — ver ou colocar sua rotina semanal na agenda\n"
    "• *conectar agenda* — ligar sua Google Agenda\n\n"
    "🎂 *Aniversários*\n"
    "• toda manhã eu mostro os aniversariantes com a mensagem pronta — só envio quando você mandar\n"
    "• *enviar 1 2* / *enviar todos* / *pular 2* / *mudar 1: seu texto*\n"
    "• quando eu não achar o WhatsApp, mostro seus contatos parecidos: *usar 3a* (ou *usar 3 nenhum*)\n"
    "• *aniversariantes* (hoje) / *aniversariantes da semana*\n\n"
    "🏛️ *Agenda da ANP*\n"
    "• me manda o *PDF* da agenda aqui no grupo — eu leio e te mostro antes de colocar na agenda\n"
    "• *agenda anp* — próximos eventos da Associação\n"
    "• *revisar anp* — eventos que precisam da sua conferência\n\n"
    "• *status* — ver se está tudo funcionando\n"
    "• pode mandar por texto ou áudio"
)

RE_ENVIAR = re.compile(r"^(enviar|envia|manda|mandar)\s+(todos|[\d\s,e]+)$")
RE_PULAR = re.compile(r"^(pular|pula)\s+([\d\s,e]+)$")
RE_USAR = re.compile(r"^(usar|usa)\s+(\d+)\s*([a-d]|nenhum)$")
RE_MUDAR = re.compile(r"^\s*(mudar|muda|trocar)\s+(\d+)\s*[:\-]\s*(.+)$", re.IGNORECASE | re.DOTALL)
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
        texto_resumo = resumo.texto_resumo(ctx)
        if texto_resumo is None:
            return Resultado("agenda", MSG_AGENDA_DESCONECTADA)
        return Resultado("resumo", texto_resumo, "agenda")
    if t in {"rotina", "minha rotina", "configurar rotina", "rotina semanal"}:
        if ctx.agenda is None or ctx.s is None:
            return Resultado("rotina", MSG_AGENDA_DESCONECTADA)
        return agenda.propor_rotina(ctx)
    if ctx.s is not None:
        if t in {"revisar anp", "revisar agenda anp", "revisar agenda da anp", "revisar"}:
            return institucional.revisar(ctx)
        if t in {"agenda anp", "agenda da anp", "agenda da associação", "agenda da associacao", "eventos da anp"}:
            return institucional.listar(ctx)
        if t in {"aniversariantes", "aniversarios", "aniversários", "aniversariantes de hoje"}:
            return Resultado("aniversarios", aniversarios.propor(ctx.s, ctx.agora.date(), ctx.canal)
                             or "Ninguém faz aniversário hoje. 🙂", "pastoral")
        if t in {"aniversariantes da semana", "aniversarios da semana", "aniversários da semana"}:
            return Resultado("aniversarios", aniversarios.semana(ctx.s, ctx.agora.date()), "pastoral")
        if RE_ENVIAR.match(t):
            if ctx.canal is None:
                return Resultado("aniversarios", "Não consigo enviar agora: o WhatsApp não está disponível.")
            return Resultado("aniversarios", aniversarios.enviar(ctx.s, ctx.canal, ctx.agora.date(), t, ctx.avisar),
                             "pastoral")
        if RE_PULAR.match(t):
            return Resultado("aniversarios", aniversarios.pular(ctx.s, ctx.agora.date(), t), "pastoral")
        if m := RE_USAR.match(t):
            return Resultado("aniversarios", aniversarios.usar(ctx.s, ctx.agora.date(), int(m.group(2)), m.group(3)),
                             "pastoral")
        if m := RE_MUDAR.match(texto):
            return Resultado("aniversarios", aniversarios.mudar(ctx.s, ctx.agora.date(), int(m.group(2)), m.group(3)),
                             "pastoral")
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

    r = ia.json_chat(SISTEMA.replace("{pastor}", tratamento()), com_historico(ctx, texto))
    intencao = str(r.get("intencao", "conversa")).lower().strip()
    if intencao not in AGENTES:
        intencao = "conversa"
    if intencao == "agenda":
        if ctx.agenda is None or ctx.s is None:
            return Resultado("agenda", MSG_AGENDA_DESCONECTADA)
        return agenda.tratar(texto, ctx, ia)
    if intencao == "registro" and ctx.s is not None:
        return registro.registrar(texto, ctx, ia)
    if intencao == "financas" and ctx.s is not None:
        return registro.situacao_do_mes(ctx)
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
