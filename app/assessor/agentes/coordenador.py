"""Agente 1 — Coordenador Geral: identifica a intenção e encaminha ao agente certo.

Agentes ainda não construídos respondem com o estado real (etapa do roadmap),
nunca com uma simulação de funcionalidade.
"""
import re

from sqlalchemy import select
from calendar import monthrange

from assessor import alertas, alertas_whatsapp, automacoes, automacoes_whatsapp, confirmacoes
from assessor.agenda import pausas
from assessor.agentes import (acompanhamento, agenda, comandos, comprovante, institucional, itinerario, membros,
                              registro, resumo)
from assessor.agentes.base import Contexto, Resultado, com_historico, tratamento
from assessor.comum import normalizar
from assessor.config import get_settings
from assessor.ia import cerebro, custos, custos_whatsapp
from assessor.ia.provedor import ProvedorIA
from assessor.indicadores import leituras
from assessor.pastoral import aniversarios, liderancas
from assessor.relatorios import pedido as pedido_relatorio

EXECUTORES = {**agenda.EXECUTORES, **institucional.EXECUTORES, **comandos.EXECUTORES, **pausas.EXECUTORES,
              **comprovante.EXECUTORES}

# intenção -> (nome amigável, etapa do roadmap em que o agente entra; None = ativo)
AGENTES: dict[str, tuple[str, str | None]] = {
    "agenda": ("Agenda", None),
    "institucional": ("Agenda da Associação (ANP)", None),
    "registro": ("Registros", None),
    "comando": ("Comandos", None),
    "ensinar": ("Instruções do pastor", None),
    "pastoral": ("Membros, cargos e igrejas", None),
    "acompanhamento": ("Visitas, estudos bíblicos e relatório", None),
    "indicadores": ("Indicadores oficiais", "Etapa 6"),
    "tarefas": ("Tarefas e projetos", "Etapa 5"),
    "financas": ("Finanças", "Etapa 6"),
    "documentos": ("Documentos", "Etapa 6"),
    "fiscal": ("Gestão fiscal", "Etapa 6"),
    "pesquisa": ("Pesquisa", "Etapa 7"),
    "comunicacao": ("Comunicação", "Etapa 7"),
    "conversa": ("Conversa", None),
}

SISTEMA = """Você é o Coordenador Geral do "Meu Assessor", assistente pessoal, profissional e pastoral
do {pastor}, pastor adventista do distrito de {distrito} ({associacao}). Fuso: America/Sao_Paulo.

Classifique a mensagem do usuário em UMA intenção:
registro (o usuário CONTA algo para anotar: um gasto, um dinheiro que recebeu, uma ideia ou uma tarefa —
ex.: "gastei 30 de gasolina", "paguei a luz, 180", "recebi o salário, 5 mil", "caiu o reembolso de 200",
"devolvi o dízimo, 500", "ideia: série sobre família", "tarefa: ligar pro ancião"),
agenda (consultar ou marcar compromissos: reuniões, rotina, disponibilidade — e também MARCAR/AGENDAR uma visita
pastoral ou um estudo bíblico, ex.: "marque uma visita pra família Silva sábado às 15h"),
institucional (agenda/eventos oficiais da Associação),
pastoral (perguntas sobre membros, igrejas, cargos e líderes: "telefone da Keila", "anciãos de Sertaneja",
"quantos frequentes em Uraí", "aniversariantes de novembro", "como estão as igrejas", "visão geral do distrito",
"como está Sertaneja", "me fala de Congonhas", "quantos dizimistas em Uraí", "como estão os batismos",
"fidelidade no dízimo por igreja", "fidelidade do João", "a Keila dizima?", "como está a Escola Sabatina",
"o Pedro vem à ES?", "quem devo reclassificar" — exceto
agendar, que é agenda),
acompanhamento (visita que o pastor JÁ FEZ — "visitei a irmã Keila hoje", "fui no hospital ver o seu João" —,
estudos bíblicos — "comecei estudo com o João", "o João está na lição 5", "meus estudos" —, "quem eu não visito
há mais tempo", "visitas do mês", "relatório do mês"/indicadores pastorais; marcar visita futura é agenda),
indicadores (números OFICIAIS da Associação: Power BI, 7Mount, pontos, monte, metas, boletins, dizimistas do distrito),
tarefas (perguntas sobre afazeres, projetos, prazos), financas (perguntas sobre receitas, despesas, contas,
boletos — não é anotar um gasto/ganho, isso é registro), documentos (arquivos enviados,
busca de documentos), fiscal (notas, impostos), pesquisa (buscar informação externa — NUNCA sobre as igrejas, membros ou indicadores do distrito: isso é pastoral), comunicacao (enviar mensagens
ou e-mails a outras pessoas), comando (AÇÃO sobre algo pendente ou atalho — ver abaixo), ensinar (o pastor
ensina como ele fala ou quer as coisas — ver abaixo), conversa (saudação, dúvida geral, pergunta sobre você).

Se a mensagem atual for continuação da conversa recente ("me refiro a hoje", "e amanhã?", "pode ser às 16h"),
classifique pela conversa (ex.: continuação de uma pergunta de agenda = agenda).

Responda SOMENTE com JSON. Formato geral: {"intencao": "<uma das intenções acima>", "resposta": "<texto>"}.
"intencao" tem de ser exatamente uma das intenções listadas (para ações, use "comando" e ponha a ação em
"comando"). "resposta" só é usada quando intencao = conversa ou no comando "esclarecer".
Perguntas sobre você estar funcionando ("tá funcionando?", "tá aí?", "tudo certo com o sistema?") são
comando "status" — NÃO são comunicacao. comunicacao é só pedir para enviar mensagem/e-mail a OUTRA pessoa
(que não seja felicitação de aniversário pendente, que é comando "enviar").

O que você JÁ faz: consultar e marcar compromissos na Google Agenda (com confirmação), rotina semanal, resumo
diário às 06:30, ler o PDF da agenda da ANP, anotar ganhos e gastos (texto ou áudio) na planilha, dizer quanto
entrou e saiu no mês, anotar ideias e tarefas, mostrar os aniversariantes (com o cadastro dos membros do ACMS)
e enviar a felicitação de aniversário a cada pessoa SÓ quando o pastor manda ("enviar 1"), responder perguntas
sobre membros, cargos e igrejas (telefone, cargos, contagens, listas), registrar visitas feitas (com sigilo nos
detalhes) e estudos bíblicos, dizer quem está há mais tempo sem visita, fazer o relatório pastoral do mês e gerar o relatório em PDF do
distrito ou de uma igreja ("relatório do distrito em PDF", "relatório de Sertaneja em PDF"), mostrar os alertas
(metas, quedas, chamada da ES, dízimo, leituras atrasadas e falhas: "alertas", "alertas de Uraí") e ligar ou
desligar cada tipo ("desligar alerta de queda").
O que você AINDA NÃO faz: enviar outras mensagens ou e-mails para outras pessoas, guardar outros documentos. Se perguntarem se você faz algo dessa lista ou que não está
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
    "🏠 *Acompanhamento pastoral*\n"
    "• \"visitei a irmã Keila hoje\" (detalhes sensíveis ficam com sigilo 🔒)\n"
    "• \"comecei estudo com o João, série Está Escrito\" / \"o João está na lição 5\"\n"
    "• *meus estudos* / *visitas do mês* / *relatório do mês* / \"quem eu não visito há mais tempo?\"\n"
    "• \"relatório do distrito em PDF\" / \"relatório de Sertaneja em PDF\" (arquivo para encaminhar)\n\n"
    "👥 *Membros*\n"
    "• \"telefone da Keila\" / \"anciãos de Sertaneja\" / \"diretor de jovens de Uraí\"\n"
    "• \"quantos frequentes em Uraí?\" / \"quem está a resgatar em Congonhas?\" / \"como estão as igrejas?\"\n\n"
    "🗂️ *Agendas por categoria*\n"
    "• *itinerário pastoral* — seus atendimentos nas igrejas locais\n"
    "• *agenda da associação* — agenda anual da ANP e da secretaria\n"
    "• *calendário de eventos* — atividades anuais da Associação e do distrito\n"
    "• *rotina* — sua rotina semanal, pessoal e particular\n"
    "• *pausar rotina* — eu acho férias e viagens e pauso a rotina nesses dias (ou \"pausa de 10 a 12/11\")\n"
    "• me manda o *PDF* (itinerário ou calendário de eventos) — eu leio, cruzo com o Google e te mostro antes\n"
    "• *revisar* — eventos dos PDFs que precisam da sua conferência\n\n"
    "• *status* — ver se está tudo funcionando\n"
    "• *automações* — o que roda sozinho, a última execução e as falhas "
    "(*pausar automação resumo* / *retomar automação resumo* / *reexecutar resumo*)\n"
    "• *custo da IA* — quanto a IA gastou hoje e no mês\n"
    "• 📘 *Meu secretário, …* — pergunte qualquer coisa do Manual da Igreja (resposta com a página)\n"
    "• 🗳️ *nomeações* / *nomeações de Sertaneja* — quadro da comissão de nomeações (vagos, acúmulos, Manual)\n"
    "• *manual comissão de nomeações* — só os trechos do Manual, grátis\n"
    "• *alertas* / *alertas de Sertaneja* — metas, quedas, chamada da ES, dízimo, leituras e falhas "
    "(*desligar alerta de queda* / *ligar alerta de queda*)\n\n"
    "🗣️ Pode falar do seu jeito, por texto ou áudio — os comandos acima são só exemplos.\n"
    "Quer me ensinar? \"*aprenda:* quando eu disser manda bala, é pra enviar todas\". "
    "Pra ver: \"o que você aprendeu?\""
)

RE_ENVIAR = re.compile(r"^(enviar|envia|manda|mandar)\s+(todos|[\d\s,e]+)$")
RE_PULAR = re.compile(r"^(pular|pula)\s+([\d\s,e]+)$")
RE_USAR = re.compile(r"^(usar|usa)\s+(\d+)\s*([a-d]|nenhum)$")
RE_MUDAR = re.compile(r"^\s*(mudar|muda|trocar)\s+(\d+)\s*[:\-]\s*(.+)$", re.IGNORECASE | re.DOTALL)
RE_VALIDAR = re.compile(r"^(validar|valida|confirmar)\s+(todos|[\d\s,e#]+)$")
RE_IGNORAR = re.compile(r"^(ignorar|ignora|descartar)\s+([\d\s,e#]+)$")
# controle das automações (texto já sem acento): "pausar automação resumo", "reexecutar resumo"
RE_PAUSAR_AUTO = re.compile(r"^(?P<acao>pausar|pausa|suspender|parar|retomar|reativar|religar)\s+(a\s+)?"
                            r"automac(ao|oes)\s+(d[aeo]s?\s+)?(?P<alvo>.+)$")
RE_REEXECUTAR = re.compile(r"^(reexecutar|reexecuta|re-executar|rodar de novo|roda de novo|executar de novo)\s+"
                           r"(a\s+)?(automacao\s+)?(d[aeo]s?\s+)?(?P<alvo>.+)$")

MSG_CONECTAR = (
    "Pra eu acessar sua Google Agenda, abre este link *no computador onde o assessor está instalado*:\n"
    "http://127.0.0.1:8000/google/conectar\n\n"
    "Entra com a sua conta Google e autoriza. Depois eu te aviso aqui."
)

MSG_AGENDA_DESCONECTADA = "Ainda não estou ligado na sua Google Agenda. Manda *conectar agenda* que eu te passo o link."


ATALHOS = {
    "ajuda": {"ajuda", "help", "menu"},
    "status": {"status"},
    "conectar_agenda": {"conectar agenda", "conectar google", "conectar google agenda"},
    "resumo": {"resumo", "resumo do dia", "resumo de hoje", "agenda de hoje"},
    "rotina": {"rotina", "minha rotina", "configurar rotina", "rotina semanal"},
    "revisar_anp": {"revisar anp", "revisar agenda anp", "revisar agenda da anp", "revisar"},
    "agenda_anp": {"agenda anp", "agenda da anp", "agenda da associação", "agenda da associacao",
                   "agenda da secretaria", "secretaria"},
    "calendario_eventos": {"calendário de eventos", "calendario de eventos", "eventos da anp", "eventos do ano",
                           "calendário anual", "calendario anual", "eventos anuais"},
    "meu_itinerario": {"meu itinerário", "meu itinerario", "itinerário", "itinerario", "meu roteiro",
                       "itinerário pastoral", "itinerario pastoral"},
    "aniversariantes": {"aniversariantes", "aniversarios", "aniversários", "aniversariantes de hoje"},
    "aniversariantes_semana": {"aniversariantes da semana", "aniversarios da semana", "aniversários da semana"},
    "pausar_rotina": {"pausar rotina", "pausar a rotina", "pausa na rotina", "pausar minha rotina"},
    "pausas_rotina": {"pausas da rotina", "minhas pausas", "pausas", "pausas na rotina"},
    "estudos": {"meus estudos", "estudos bíblicos", "estudos biblicos", "meus estudos bíblicos", "estudos"},
    "visitas_mes": {"visitas do mês", "visitas do mes", "minhas visitas"},
    "relatorio_mes": {"relatório do mês", "relatorio do mes", "relatório", "relatorio", "indicadores"},
    "custo_ia": {"custo da ia", "custos da ia", "gasto com a ia", "gastos com a ia", "quanto gastei com a ia",
                 "custo da openai", "gasto da ia", "custo do assessor"},
    "automacoes": {"automações", "automacoes", "automação", "automacao", "minhas automações",
                   "minhas automacoes", "rotinas automáticas", "rotinas automaticas"},
    "indicadores_oficiais": {"7mount", "7 mount", "pontos", "meus pontos", "pontos do 7mount", "boletim", "boletins",
                             "power bi", "indicadores do power bi", "indicadores oficiais"},
}
PRECISA_BANCO = {"revisar_anp", "agenda_anp", "calendario_eventos", "meu_itinerario", "aniversariantes",
                 "aniversariantes_semana", "pausar_rotina", "pausas_rotina", "estudos", "visitas_mes", "relatorio_mes",
                 "indicadores_oficiais", "automacoes", "custo_ia"}


def _atalho(nome: str, ctx: Contexto) -> Resultado:
    if nome in PRECISA_BANCO and ctx.s is None:
        return Resultado(nome, "Isso precisa do banco de dados, que não está disponível agora.")
    if nome == "ajuda":
        return Resultado("ajuda", AJUDA)
    if nome == "status":
        return Resultado("status", ctx.status or "Sistema ativo.")
    if nome == "conectar_agenda":
        return Resultado("conectar", MSG_CONECTAR)
    if nome == "resumo":
        texto_resumo = resumo.texto_resumo(ctx)
        return Resultado("resumo", texto_resumo, "agenda") if texto_resumo else Resultado("agenda",
                                                                                          MSG_AGENDA_DESCONECTADA)
    if nome == "rotina":
        if ctx.agenda is None or ctx.s is None:
            return Resultado("rotina", MSG_AGENDA_DESCONECTADA)
        return agenda.propor_rotina(ctx)
    if nome == "revisar_anp":
        return institucional.revisar(ctx)
    if nome == "agenda_anp":
        return institucional.listar_associacao(ctx)
    if nome == "calendario_eventos":
        return institucional.listar(ctx, "anp")
    if nome == "meu_itinerario":
        return itinerario.responder("itinerário", ctx)
    if nome in ("estudos", "visitas_mes", "relatorio_mes"):
        hoje = ctx.agora.date()
        ini, fim = hoje.replace(day=1), hoje.replace(day=monthrange(hoje.year, hoje.month)[1])
        texto = (acompanhamento.estudos(ctx.s) if nome == "estudos" else
                 acompanhamento.visitas_periodo(ctx.s, ini, fim) if nome == "visitas_mes" else
                 acompanhamento.relatorio(ctx.s, ini, fim))
        return Resultado("acompanhamento", texto, "acompanhamento")
    if nome == "indicadores_oficiais":
        return Resultado("indicadores", leituras.consultar(ctx.s), "indicadores")
    if nome == "custo_ia":
        return Resultado("custo_ia", custos_whatsapp.painel(custos.dados_custos(ctx.s, ctx.agora,
                                                                               get_settings().dolar_brl)))
    if nome == "automacoes":
        return Resultado("automacoes", automacoes_whatsapp.painel(automacoes.dados_painel(ctx.s, ctx.agora)))
    if nome == "pausar_rotina":
        return pausas.adaptar_agora(ctx)
    if nome == "pausas_rotina":
        return Resultado("rotina", pausas.listar(ctx), "agenda")
    if nome == "aniversariantes":
        return Resultado("aniversarios", aniversarios.propor(ctx.s, ctx.agora.date(), ctx.canal)
                         or "Ninguém faz aniversário hoje. 🙂", "pastoral")
    return Resultado("aniversarios", aniversarios.semana(ctx.s, ctx.agora.date()), "pastoral")


RE_ALERTAS = re.compile(r"^(ver |mostra |me mostra |quais (sao )?)?(os |meus )?alertas?( de hoje| do dia)?"
                        r"(\s+(de|da|do|em|na|no)\s+(?P<onde>.+?))?\s*\??$")
RE_MUDAR_ALERTA = re.compile(r"^(?P<acao>ligar|religar|ativar|desligar|desativar)\s+(o |os |a |as |todos (os )?)?"
                             r"alertas?\b(?P<resto>.*)$")


RE_MANUAL = re.compile(r"^(o que (o|diz o) )?manual( da igreja)?( diz)?( sobre)?[\s,:-]+(?P<assunto>.{3,})$")
RE_SECRETARIO = re.compile(r"^(meu\s+)?secretario\b[\s,:!-]*(?P<pergunta>.*)$")


def _comando_manual(texto: str, ia: ProvedorIA | None = None, s=None) -> Resultado | None:
    """Meu Secretário (especialista no Manual da Igreja): perguntas com "manual" ou "Meu secretário, …".
    "manual <assunto>" curto mostra só os trechos (grátis); o resto vai ao especialista (conhecimento/secretario.py),
    que usa a melhor IA disponível e confere as páginas citadas."""
    from assessor.conhecimento import manual, secretario
    t = texto.strip(" ?!.").lower()
    tn = normalizar(t)
    pede_secretario = RE_SECRETARIO.match(tn)
    if pede_secretario and len(pede_secretario["pergunta"]) >= 3:
        pergunta = texto.strip()
    elif re.search(r"\bmanual\b", tn) and len(re.sub(r"\b(o|que|diz|manual|da|igreja|sobre)\b", "", tn).strip()) >= 3:
        pergunta = texto.strip()
        m = RE_MANUAL.match(t) or RE_MANUAL.match(tn)
        if m and tn.startswith("manual "):  # "manual comissão de nomeações": só os trechos, sem IA
            if not manual.disponivel():
                return Resultado("manual", "O Manual da Igreja ainda não foi preparado neste computador.")
            trechos = manual.buscar(m["assunto"], 3)
            if not trechos:
                return Resultado("manual", "Não achei isso no Manual. Tente outras palavras (ex.: eleição, oficiais).")
            d = {"resposta": f"Trechos do Manual sobre *{m['assunto']}*:", "trechos": trechos, "motor": "",
                 "aviso": "", "paginas": []}
            return Resultado("manual", secretario.texto_whatsapp(d))
    else:
        return None
    return Resultado("manual", secretario.texto_whatsapp(secretario.responder(pergunta, ia, s)), "secretario")


RE_NOMEACOES = re.compile(r"^(quadro (de |das )?)?nomeac(ao|oes)( 20\d\d)?(\s+(de|da|do|em|na|no))?(\s+(?P<onde>.+))?$")


def _comando_nomeacoes(texto: str, ctx: Contexto) -> Resultado | None:
    """"nomeações de Sertaneja" / "nomeações": o quadro da comissão de nomeações, curto (sem IA)."""
    from assessor.models import Igreja
    from assessor.pastoral import nomeacoes
    t = normalizar(texto).strip(" ?!.")
    if not (m := RE_NOMEACOES.match(t)):
        return None
    if m["onde"] and m["onde"] not in ("distrito", "o distrito"):
        igreja, _ = liderancas.igreja_da_frase(ctx.s, m["onde"])
        if igreja is None:
            return Resultado("nomeacoes", "Não achei essa igreja. Ex.: *nomeações de Sertaneja* ou *nomeações*.")
        return Resultado("nomeacoes", nomeacoes.texto_quadro(nomeacoes.dados_quadro(ctx.s, igreja)), "membros")
    quadros = [nomeacoes.dados_quadro(ctx.s, i) for i in ctx.s.scalars(select(Igreja).order_by(Igreja.nome))]
    return Resultado("nomeacoes", nomeacoes.texto_distrito(quadros), "membros")


def _comando_comissao_intencional(texto: str, ctx: Contexto, envia_arquivo: bool = True) -> Resultado | None:
    """"comissão intencional de Sertaneja", "... de março", "... em PDF", "comissão intencional": a pauta da
    Comissão Intencional já preenchida com o que o assessor tem (sem IA)."""
    from assessor.models import Igreja
    from assessor.pastoral import comissao_intencional as ci
    from assessor.relatorios import pdf
    if ctx.s is None or (p := ci.entender(texto)) is None:
        return None
    hoje = ctx.agora.date()
    exemplo = ctx.s.scalar(select(Igreja.nome).order_by(Igreja.nome).limit(1)) or "Central"
    # a igreja citada (nome, palavra do nome ou apelido) decide de quem são os dados: só daquela igreja
    igreja, ambigua = liderancas.igreja_da_frase(ctx.s, p["onde"] or texto)
    if ambigua:
        return Resultado("comissao_intencional", "Citou mais de uma igreja. Peça uma por vez, por exemplo: "
                                                 f"*comissão intencional de {exemplo}*.")
    if igreja is None and p["onde"]:
        return Resultado("comissao_intencional", "Não achei essa igreja. Ex.: *comissão intencional de "
                                                 f"{exemplo}* ou *comissão intencional*.")
    if igreja is not None:
        d = ci.dados_pauta(ctx.s, igreja, hoje, p["mes"], p["todas"])
        if p["pdf"]:
            if not envia_arquivo:
                return Resultado("somente_leitura", "Por aqui eu não envio arquivos: baixe o PDF no app (aba "
                                                    "Comissão Intencional) ou peça pelo WhatsApp do Meu Assessor.")
            if ctx.enviar_arquivo is None:
                return Resultado("comissao_intencional", "Não consigo enviar arquivos agora: o WhatsApp não está "
                                                         "disponível.")
            nome = normalizar(igreja.nome).replace(" ", "-")
            ctx.enviar_arquivo(pdf.pdf_comissao_intencional(d), f"comissao-intencional-{nome}.pdf",
                               f"Comissão Intencional — {igreja.nome}")
            return Resultado("comissao_intencional", "📄 Pronto: a pauta da Comissão Intencional está no PDF acima, "
                                                     "com espaço para a comissão escrever. Traz nomes dos Novos na "
                                                     "Fé: documento interno.", "membros")
        return Resultado("comissao_intencional", ci.texto_pauta(d), "membros")
    pautas = [ci.dados_pauta(ctx.s, i, hoje, p["mes"], p["todas"])
              for i in ctx.s.scalars(select(Igreja).order_by(Igreja.nome))]
    return Resultado("comissao_intencional", ci.texto_distrito(pautas), "membros")


def _comando_alertas(texto: str, ctx: Contexto) -> Resultado | None:
    """"alertas", "alertas de Sertaneja", "desligar alerta de queda", "ligar todos os alertas" (sem IA)."""
    t = normalizar(texto).strip(" !.")
    if m := RE_MUDAR_ALERTA.match(t):
        codigos = alertas.identificar("todos" if re.search(r"\btod[oa]s\b", t) else m["resto"])
        if not codigos:
            return Resultado("alertas", "Qual alerta? Os tipos são: " + ", ".join(
                f"{x.icone} {x.nome.lower()}" for x in alertas.TIPOS) + ". Ex.: *desligar alerta de queda*.")
        ligar = m["acao"] in ("ligar", "religar", "ativar")
        alertas.mudar(ctx.s, codigos, ligar)
        nomes = ", ".join(alertas.POR_CODIGO[c].nome.lower() for c in codigos)
        return Resultado("alertas", f"{'🔔 Liguei' if ligar else '🔕 Desliguei'} o alerta de {nomes}. "
                                    + ("Ele volta a aparecer em *alertas* e no resumo da manhã." if ligar else
                                       "Ele não aparece mais em *alertas* nem no resumo da manhã até você mandar "
                                       "*ligar alerta de …*."))
    if m := RE_ALERTAS.match(t):
        igreja = None
        if m["onde"] and m["onde"] not in ("distrito", "o distrito", "hoje"):
            igreja, ambigua = liderancas.igreja_da_frase(ctx.s, m["onde"])
            if igreja is None:
                return Resultado("alertas", "Não achei essa igreja. Mande *alertas* para o distrito todo ou "
                                            "*alertas de Sertaneja*, por exemplo.")
        return Resultado("alertas", alertas_whatsapp.painel(alertas.dados_alertas(ctx.s, ctx.agora, igreja)))
    return None


def _comando_automacao(t: str, ctx: Contexto) -> Resultado | None:
    """Pausar, retomar ou reexecutar uma automação. Sem automação reconhecida, segue o fluxo normal."""
    if m := RE_PAUSAR_AUTO.match(t):
        if (codigo := automacoes.identificar(m["alvo"])) is None:
            return Resultado("automacoes", "Qual automação? As que existem estão em *automações*.")
        if m["acao"] in ("retomar", "reativar", "religar"):
            return Resultado("automacoes", automacoes.retomar(ctx.s, codigo))
        return Resultado("automacoes", automacoes.pausar(ctx.s, codigo, "pedido do pastor"))
    if (m := RE_REEXECUTAR.match(t)) and (codigo := automacoes.identificar(m["alvo"])) is not None:
        return Resultado("automacoes", automacoes.reexecutar(codigo))
    return None


def coordenar(texto: str, ia: ProvedorIA | None, ctx: Contexto | str = "", somente_leitura: bool = False) -> Resultado:
    if isinstance(ctx, str):
        ctx = Contexto(status=ctx)
    if somente_leitura:  # canais sem ações (Assessor Voice, app): o MESMO coordenador, sem nada que altere dados
        return _coordenar_leitura(texto, ia, ctx)
    t = comandos.normalizar(texto)
    # um PDF esperando o tipo vem antes dos atalhos: "itinerário" aqui é resposta, não consulta
    if ctx.s is not None and (pdf := _resposta_tipo_pdf(texto, ctx)) is not None:
        return pdf
    for nome, frases in ATALHOS.items():
        if t in frases:
            return _atalho(nome, ctx)
    if (r := _comando_manual(texto, ia, ctx.s)) is not None:  # Meu Secretário: o Manual da Igreja
        return r
    if ctx.s is not None:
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
        if m := RE_MUDAR.match(re.sub(r"^\s*(meu\s+)?assessor[\s,:!.-]*", "", texto, flags=re.IGNORECASE)):
            return Resultado("aniversarios", aniversarios.mudar(ctx.s, ctx.agora.date(), int(m.group(2)), m.group(3)),
                             "pastoral")
        if RE_VALIDAR.match(t):
            return institucional.validar(ctx, t)
        if RE_IGNORAR.match(t):
            return institucional.ignorar(ctx, t)
        if (r := _comando_automacao(comandos._sem_acento(t), ctx)) is not None:
            return r
        if (r := _comando_alertas(texto, ctx)) is not None:
            return r
        if (r := _comando_nomeacoes(texto, ctx)) is not None:  # quadro da comissão de nomeações (sem IA)
            return r
        if (r := _comando_comissao_intencional(texto, ctx)) is not None:  # pauta da comissão intencional (sem IA)
            return r
        # itinerário ("meu itinerário de novembro", "roteiro da semana que vem"): só o período pedido, sem IA
        if (r := itinerario.responder(texto, ctx)) is not None:
            return r
        # relatório em PDF ("relatório do distrito em PDF", "relatório de Uraí em PDF"): direto, sem IA
        if (relatorio := pedido_relatorio.responder(texto, ctx)) is not None:
            return relatorio
        # liderança ("anciãos da central", "quem são os diáconos", "liderança de Uraí"): direto, sem IA
        if (lideranca := liderancas.responder(ctx.s, texto)) is not None:
            return Resultado("pastoral", lideranca, "membros")

    if ctx.s is not None and (resposta := confirmacoes.classificar_resposta(texto)):
        if (pend := confirmacoes.pendente(ctx.s, ctx.agora)) is not None:
            return _resolver_confirmacao(pend, resposta, ctx)

    # cérebro novo (Claude com ferramentas, etapa H2): entende qualquer pedido e cruza os dados; sem chave, sem
    # saldo no teto do mês ou com falha na API, devolve None e segue o caminho de antes
    if ctx.s is not None and (r := cerebro.responder(texto, ctx, legado=lambda t: _legado(t, ia, ctx))) is not None:
        return r
    return _legado(texto, ia, ctx)


# ---------------- perfil SOMENTE LEITURA (Meu Assessor unificado, fase 1: Voice e app pela API /api/v1/assistente) -------------
# Mesmos atalhos, agentes, ferramentas e cérebro do WhatsApp; fica de fora tudo o que altera dados ou envia algo:
# enviar/pular/usar/mudar aniversários, validar/ignorar eventos, automações, ligar/desligar alertas, rotina, pausas,
# PDF pendente, relatório em arquivo, confirmações pendentes ("sim" pela voz nunca confirma ação do WhatsApp) e a
# ferramenta "acao" do cérebro. Sem cérebro disponível NÃO cai no caminho antigo (que mistura ações): diz que não há IA.
ATALHOS_LEITURA = {"ajuda", "status", "conectar_agenda", "resumo", "agenda_anp", "calendario_eventos", "meu_itinerario",
                   "aniversariantes_semana", "pausas_rotina", "estudos", "visitas_mes", "relatorio_mes", "custo_ia",
                   "automacoes", "indicadores_oficiais"}
ATALHOS_ALTERAM = {"rotina", "revisar_anp", "pausar_rotina"}
MSG_SO_LEITURA = ("Por aqui eu só consulto: não altero, não envio e não confirmo nada. Para isso, peça pelo WhatsApp "
                  "do Meu Assessor.")
MSG_SEM_CEREBRO = ("Não consegui responder agora: a inteligência do Meu Assessor (a mesma do WhatsApp) não está "
                   "disponível. Pode ser falta da chave da IA, o teto do mês ou uma falha da API. Não vou chutar.")


def _coordenar_leitura(texto: str, ia: ProvedorIA | None, ctx: Contexto) -> Resultado:
    t = comandos.normalizar(texto)
    for nome, frases in ATALHOS.items():
        if t in frases:
            if nome in ATALHOS_LEITURA:
                return _atalho(nome, ctx)
            if nome in ATALHOS_ALTERAM:
                return Resultado("somente_leitura", MSG_SO_LEITURA)
            break  # "aniversariantes" prepara envio no WhatsApp: aqui a pergunta segue para o cérebro (só consulta)
    if (r := _comando_manual(texto, ia, ctx.s)) is not None:
        return r
    if ctx.s is None:
        return Resultado("indisponivel", MSG_SEM_CEREBRO)
    sem_acento = comandos._sem_acento(t)
    if (RE_ENVIAR.match(t) or RE_PULAR.match(t) or RE_USAR.match(t) or RE_VALIDAR.match(t) or RE_IGNORAR.match(t)
            or RE_MUDAR.match(re.sub(r"^\s*(meu\s+)?assessor[\s,:!.-]*", "", texto, flags=re.IGNORECASE))
            or RE_PAUSAR_AUTO.match(sem_acento) or RE_REEXECUTAR.match(sem_acento)
            or RE_MUDAR_ALERTA.match(comandos.normalizar(texto).strip(" !."))):
        return Resultado("somente_leitura", MSG_SO_LEITURA)
    for consulta in (_comando_alertas, _comando_nomeacoes,
                     lambda t, c: _comando_comissao_intencional(t, c, envia_arquivo=False), itinerario.responder):
        if (r := consulta(texto, ctx)) is not None:
            return r
    if (lideranca := liderancas.responder(ctx.s, texto)) is not None:
        return Resultado("pastoral", lideranca, "membros")
    if (r := cerebro.responder(texto, ctx, legado=None)) is not None:  # legado=None: sem a ferramenta de ações
        return r
    return Resultado("indisponivel", MSG_SEM_CEREBRO)


def _legado(texto: str, ia: ProvedorIA | None, ctx: Contexto) -> Resultado:
    """O caminho de antes: a IA (OpenAI) classifica a intenção e cada agente responde. As ações (marcar,
    registrar, ensinar) passam por aqui também quando o cérebro novo as encaminha."""
    if ia is None:
        return Resultado("sem_ia", "Recebi! Mas ainda não consigo pensar na resposta: "
                                   "falta colocar a OPENAI_API_KEY no arquivo .env.")

    cfg = get_settings()
    sistema = (SISTEMA.replace("{pastor}", tratamento()).replace("{distrito}", cfg.distrito_nome)
               .replace("{associacao}", f"{cfg.associacao_nome}, {cfg.associacao_sigla}") + "\n" + comandos.INSTRUCOES_PROMPT + "\n\n"
               + comandos.estado_atual(ctx))
    r = ia.json_chat(sistema, com_historico(ctx, texto))
    intencao = str(r.get("intencao", "conversa")).lower().strip()
    if intencao in ATALHOS or (intencao in comandos.COMANDOS and intencao not in AGENTES):
        r["comando"], intencao = intencao, "comando"  # às vezes a IA põe o nome do comando na intenção
    if intencao not in AGENTES:
        intencao = "conversa"
    if intencao == "comando":
        return _executar_comando(r, ctx, texto)
    if intencao == "ensinar" and ctx.s is not None:
        return comandos.ensinar(ctx, str(r.get("instrucao") or ""))
    if intencao == "agenda":
        if ctx.agenda is None or ctx.s is None:
            return Resultado("agenda", MSG_AGENDA_DESCONECTADA)
        return agenda.tratar(texto, ctx, ia)
    if intencao == "registro" and ctx.s is not None:
        return registro.registrar(texto, ctx, ia)
    if intencao == "financas" and ctx.s is not None:
        return registro.situacao_do_mes(ctx)
    if intencao == "pastoral" and ctx.s is not None:
        return membros.responder(texto, ctx, ia)
    if intencao == "acompanhamento" and ctx.s is not None:
        return acompanhamento.responder(texto, ctx, ia)
    if intencao == "indicadores" and ctx.s is not None:  # a mesma consulta cruzada (igreja, índice ou boletim)
        return membros.responder(texto, ctx, ia)
    if intencao == "institucional" and ctx.s is not None:
        return institucional.listar(ctx)
    nome, etapa = AGENTES[intencao]
    if etapa is None:
        return Resultado(intencao, str(r.get("resposta") or "Beleza!"))
    return Resultado(intencao, f"Isso é com a parte de *{nome}*, que entra na *{etapa}* e ainda não está ativo. "
                               "Assim que ligar, eu cuido disso pra você — por enquanto prefiro não chutar.")


def _resposta_tipo_pdf(texto: str, ctx: Contexto, tipo: str | None = None) -> Resultado | None:
    """Com um PDF esperando, 'anp'/'itinerário' (ou frase com isso) diz o tipo e começa a leitura."""
    pend = confirmacoes.pendente(ctx.s, ctx.agora)
    if pend is None or pend.acao != "processar_pdf":
        return None
    tipo = tipo or institucional.tipo_da_resposta(texto)
    if tipo is None:
        if confirmacoes.classificar_resposta(texto) == "sim":
            return Resultado("documento", "Beleza! Só me diz: é o *calendário de eventos*, o *itinerário pastoral* ou "
                                          "um *comprovante*?")
        return None  # "não" e outras mensagens seguem o caminho normal
    if tipo == "comprovante":  # PDF de nota, boleto pago ou comprovante do banco: lê e pergunta antes de anotar
        if not confirmacoes.consumir(ctx.s, pend.id, ctx.agora):
            return Resultado("confirmacao", "Essa confirmação expirou ou já foi respondida.")
        return comprovante.ler_documento(ctx, pend.payload["documento_id"])
    pend.payload = {**pend.payload, "tipo": tipo}
    return _resolver_confirmacao(pend, "sim", ctx)


APELIDOS_COMANDO = {"relatorio": "relatorio_mes", "relatório": "relatorio_mes", "relatorio_mensal": "relatorio_mes",
                    "indicadores": "relatorio_mes", "visitas": "visitas_mes", "estudos_biblicos": "estudos",
                    "7mount": "indicadores_oficiais", "pontos": "indicadores_oficiais", "boletim": "indicadores_oficiais",
                    "meus_estudos": "estudos", "itinerario": "meu_itinerario", "agenda_associacao": "agenda_anp"}


def _executar_comando(r: dict, ctx: Contexto, texto: str = "") -> Resultado:
    """Comando entendido de frase livre/áudio. Números são conferidos contra o que existe de fato."""
    c = str(r.get("comando") or "")
    c = APELIDOS_COMANDO.get(c, c)  # nomes parecidos que a IA às vezes usa
    if c == "pausar_rotina" and ctx.s is not None and (ini := comandos.data_de(r.get("inicio"))) is not None:
        fim = comandos.data_de(r.get("fim")) or ini  # com datas é pausa direta; sem datas cai no atalho (proposta)
        return Resultado("rotina", pausas.pausar(ctx, ini, fim, str(r.get("motivo") or "")), "agenda")
    if c in ATALHOS:
        return _atalho(c, ctx)
    if c == "esclarecer" or c not in comandos.COMANDOS:
        return Resultado("comando", str(r.get("resposta") or "Não entendi direito. Pode falar de outro jeito?"))
    if ctx.s is None:
        return Resultado("comando", "Isso precisa do banco de dados, que não está disponível agora.")
    hoje, nums = ctx.agora.date(), comandos._numeros(r)
    if not nums and c in ("enviar", "pular", "usar", "mudar") and not r.get("todos"):
        nums = comandos.numeros_por_nome(ctx, texto, so_escolher=(c == "usar"))
        r["numeros"] = nums
    lista = " ".join(map(str, nums))
    if c == "enviar":
        return Resultado("aniversarios", comandos.propor_envio(ctx, r), "pastoral")
    if c == "pular":
        alvo = "todos" if r.get("todos") else lista
        if not alvo:
            return Resultado("aniversarios", "Qual felicitação é pra eu não enviar?")
        if alvo == "todos":
            alvo = " ".join(str(e.ordem) for e in aniversarios.propostas_do_dia(ctx.s, hoje) if e.status == "proposto")
        return Resultado("aniversarios", aniversarios.pular(ctx.s, hoje, f"pular {alvo}"), "pastoral")
    if c == "usar":
        letra = comandos.letra_de(r)
        if not nums or not letra:
            return Resultado("aniversarios", "Qual contato você escolheu? Fala o número da pessoa e a letra (ex.: 3a).")
        return Resultado("aniversarios", aniversarios.usar(ctx.s, hoje, nums[0], letra), "pastoral")
    if c == "mudar":
        novo = str(r.get("texto_novo") or "").strip()
        if not nums or not novo:
            return Resultado("aniversarios", "Pra mudar o texto, me diz de quem é e o texto novo.")
        return Resultado("aniversarios", aniversarios.mudar(ctx.s, hoje, nums[0], novo), "pastoral")
    if c == "retomar_rotina":
        return Resultado("rotina", pausas.remover(ctx, nums), "agenda")
    if c in ("pdf_anp", "pdf_itinerario"):
        tipo = "anp" if c == "pdf_anp" else "itinerario"
        return _resposta_tipo_pdf(texto, ctx, tipo) or Resultado("documento", "Não tem nenhum PDF esperando agora.")
    if c == "validar_anp":
        return institucional.validar(ctx, "validar todos" if r.get("todos") else f"validar {lista}")
    if c == "ignorar_anp":
        return institucional.ignorar(ctx, f"ignorar {lista}")
    if c in ("confirmar", "cancelar"):
        if (pend := confirmacoes.pendente(ctx.s, ctx.agora)) is None:
            return Resultado("confirmacao", "Não tem nada esperando confirmação agora.")
        return _resolver_confirmacao(pend, "sim" if c == "confirmar" else "nao", ctx)
    if c == "listar_instrucoes":
        return Resultado("ensinar", comandos.listar_instrucoes(ctx))
    return Resultado("ensinar", comandos.esquecer(ctx, nums))  # esquecer_instrucao


def _resolver_confirmacao(pend, resposta: str, ctx: Contexto) -> Resultado:
    if resposta not in ("sim", "nao"):
        return Resultado("confirmacao", "Responda *sim* ou *não* para esta confirmação.")
    if not confirmacoes.consumir(ctx.s, pend.id, ctx.agora, "recusada" if resposta == "nao" else "confirmada"):
        return Resultado("confirmacao", "Essa confirmação expirou ou já foi respondida.")
    if resposta == "nao":
        return Resultado("confirmacao", "Beleza, não fiz nada.")
    return Resultado("confirmacao", EXECUTORES[pend.acao](ctx, pend.payload), pend.acao)
