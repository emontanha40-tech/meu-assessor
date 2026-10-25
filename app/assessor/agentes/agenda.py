"""Agente 2 — Agenda Inteligente: consulta, organiza a semana e cria compromissos (com confirmação)."""
from datetime import date, datetime, timedelta

from assessor import confirmacoes
from assessor.agenda import agenda_whatsapp, pausas, servico
from assessor.agenda.rotina_padrao import CALENDARIOS, DIAS
from assessor.agentes.base import FUSO, Contexto, Resultado, calendario_referencia, com_historico
from assessor.ia.provedor import ProvedorIA

# Calendários onde o usuário pode criar pelo WhatsApp. ANP só recebe eventos do PDF oficial;
# a rotina só muda pela própria rotina.
CAL_CRIAVEIS = {"reunioes", "visitas", "estudos", "distritais", "pessoal"}
MAX_DIAS_CONSULTA = 31

PROMPT = """Você interpreta pedidos de agenda de um pastor. Agora é {agora} ({dia}). Fuso America/Sao_Paulo.

Calendário de referência — use estas datas, não calcule dia da semana por conta própria:
{calendario}

Se a mensagem atual for continuação da conversa ("e amanhã?", "me refiro a hoje", "e na quinta?"),
use a conversa recente para entender o pedido.

Responda SOMENTE com JSON:
{{"acao": "consultar|criar|organizar_semana|outro", "inicio": "", "fim": "", "titulo": "", "local": "",
"calendario": "reunioes|visitas|estudos|distritais|pessoal", "categoria": "", "dia_inteiro": false}}

Regras:
- consultar: inicio e fim são DATAS AAAA-MM-DD do período pedido (fim inclusive).
  "hoje" = hoje; "amanhã" = amanhã; "esta semana" = hoje até o domingo; "próxima semana" = segunda a domingo seguintes.
  "este mês" = hoje até o fim do mês; um mês citado ("novembro") = mês inteiro.
- categoria (só em consultar): vazio = tudo. itinerario (itinerário pastoral: atendimentos nas igrejas locais),
  associacao (agenda anual da ANP e da secretaria), eventos (calendário de eventos: atividades anuais da
  Associação e do distrito), anp (associação + eventos juntos), rotina (rotina semanal, pessoal e particular),
  visitas, estudos, reunioes, pessoal (família), distritais. Ex.: "o que tem da ANP em novembro?" → anp.
  Se o pastor usar a palavra da categoria, preencha SEMPRE: "rotina" → rotina; "ANP" → anp;
  "associação"/"secretaria" → associacao; "calendário de eventos" → eventos; "itinerário" → itinerario;
  "visitas" → visitas; "família" → pessoal.
  "Minha agenda", "o que tenho" (sem citar categoria) → categoria vazia.
- organizar_semana: pedidos como "organize minha semana"; inicio = hoje, fim = domingo desta semana.
- criar: inicio e fim em AAAA-MM-DDTHH:MM. Se não disser a duração, fim = inicio + 1 hora.
  Se não disser o horário, coloque só a data em inicio (AAAA-MM-DD) e deixe fim vazio. Nunca invente horário.
  dia_inteiro = true só se o usuário disser "o dia todo".
- calendario: visitas (visita pastoral), estudos (estudo bíblico), distritais (compromisso do distrito/igrejas),
  pessoal (família, pessoal, médico), reunioes (reunião, comissão — padrão).
- titulo: curto, com a primeira letra maiúscula. local: só se o usuário disser."""


def _data(v: str | None, padrao: date) -> date:
    try:
        return date.fromisoformat(str(v)[:10])
    except (TypeError, ValueError):
        return padrao


def _inicio_dia(d: date) -> datetime:
    return datetime.combine(d, datetime.min.time(), FUSO)


NOMES_CATEGORIA = {"anp": "ANP (associação + eventos)", "associacao": "Agenda da Associação",
                   "eventos": "Calendário de eventos", "itinerario": "Itinerário pastoral",
                   "rotina": "Rotina semanal", "visitas": "Visitas",
                   "estudos": "Estudos bíblicos", "reunioes": "Reuniões e comissões", "pessoal": "Pessoal e família",
                   "distritais": "Compromissos distritais"}


_PALAVRAS_CATEGORIA = [("rotina", "rotina"), ("itinerario", "itinerario"), ("secretaria", "associacao"),
                       ("associacao", "associacao"), ("anp", "anp"),
                       ("visita", "visitas"), ("estudo", "estudos"), ("reuni", "reunioes"), ("comiss", "reunioes"),
                       ("familia", "pessoal"), ("distrit", "distritais")]


def categoria_por_palavra(texto: str) -> str | None:
    """Garantia caso a IA não marque: a palavra da categoria na pergunta define o filtro."""
    t = servico._norm(texto)
    return next((cat for palavra, cat in _PALAVRAS_CATEGORIA if palavra in t.split() or
                 any(p.startswith(palavra) for p in t.split())), None)


def _com_pausas(ctx: Contexto, eventos, inicio: date, fim: date):
    """A rotina se adapta ao itinerário: some nos dias fora e o culto mostra a igreja do dia."""
    if ctx.s is None:
        return eventos, {}
    return pausas.adaptar(ctx.s, eventos, inicio, fim)


def dados_consulta(ctx: Contexto, inicio: date, fim: date, titulo: str = "", categoria: str | None = None) -> dict:
    """A agenda de um período (ou de uma categoria), já adaptada às pausas e ao itinerário. Só dados."""
    fim = min(max(fim, inicio), inicio + timedelta(MAX_DIAS_CONSULTA - 1))
    categoria = categoria if categoria in servico.CATEGORIAS else None
    eventos = servico.eventos_periodo(ctx.agenda, _inicio_dia(inicio), _inicio_dia(fim + timedelta(1)), categoria)
    eventos, avisos = _com_pausas(ctx, eventos, inicio, fim)
    return {"titulo": titulo, "categoria": categoria,
            "nome_categoria": NOMES_CATEGORIA[categoria] if categoria else None,
            "vazio": not eventos and not avisos, "agenda": servico.dados_por_dia(eventos, inicio, fim, avisos)}


def consultar(ctx: Contexto, inicio: date, fim: date, titulo: str = "", categoria: str | None = None) -> str:
    return agenda_whatsapp.consulta(dados_consulta(ctx, inicio, fim, titulo, categoria))


def dados_resumo_dia(ctx: Contexto) -> dict:
    hoje = ctx.agora.date()
    eventos = servico.eventos_periodo(ctx.agenda, _inicio_dia(hoje), _inicio_dia(hoje + timedelta(1)))
    eventos, avisos = _com_pausas(ctx, eventos, hoje, hoje)
    return {"hoje": hoje.isoformat(), "livre": not eventos and not avisos,
            "agenda": servico.dados_por_dia(eventos, hoje, hoje, avisos)}


def texto_resumo_dia(ctx: Contexto) -> str:
    return agenda_whatsapp.resumo_dia(dados_resumo_dia(ctx))


def tratar(texto: str, ctx: Contexto, ia: ProvedorIA) -> Resultado:
    hoje = ctx.agora.date()
    sistema = PROMPT.format(agora=ctx.agora.strftime("%Y-%m-%d %H:%M"), dia=DIAS[hoje.weekday()],
                            calendario=calendario_referencia(ctx.agora))
    r = ia.json_chat(sistema, com_historico(ctx, texto))
    acao = str(r.get("acao", "outro"))

    if acao == "consultar":
        ini = _data(r.get("inicio"), hoje)
        categoria = r.get("categoria") or categoria_por_palavra(texto)
        return Resultado("agenda", consultar(ctx, ini, _data(r.get("fim"), ini), categoria=categoria), "agenda")
    if acao == "organizar_semana":
        fim = hoje + timedelta(6 - hoje.weekday())
        return Resultado("agenda", consultar(ctx, hoje, _data(r.get("fim"), fim), "Sua semana:"), "agenda")
    if acao == "criar":
        return _propor_criacao(r, ctx)
    return Resultado("agenda", "Não entendi direito o que fazer na agenda. Tenta assim: "
                               "\"o que tenho amanhã?\" ou \"marca reunião quinta às 15h\".", "agenda")


def _propor_criacao(r: dict, ctx: Contexto) -> Resultado:
    titulo = str(r.get("titulo") or "").strip()
    inicio_txt = str(r.get("inicio") or "")
    dia_inteiro = bool(r.get("dia_inteiro"))
    if not titulo:
        return Resultado("agenda", "Qual é o compromisso? Me diz o nome, o dia e o horário.", "agenda")
    if not inicio_txt or (len(inicio_txt) <= 10 and not dia_inteiro):
        return Resultado("agenda", f"Que dia e horário eu marco *{titulo}*?", "agenda")

    calendario = r.get("calendario") if r.get("calendario") in CAL_CRIAVEIS else "reunioes"
    local = str(r.get("local") or "").strip()
    if dia_inteiro:
        d = _data(inicio_txt, ctx.agora.date())
        ini, fim = _inicio_dia(d), _inicio_dia(d + timedelta(1))
        corpo_tempo = {"start": {"date": d.isoformat()}, "end": {"date": (d + timedelta(1)).isoformat()}}
        quando = f"{servico.nome_dia(d).lower()}, dia todo"
    else:
        ini = datetime.fromisoformat(inicio_txt[:16]).replace(tzinfo=FUSO)
        try:
            fim = datetime.fromisoformat(str(r.get("fim"))[:16]).replace(tzinfo=FUSO)
        except ValueError:
            fim = ini + timedelta(hours=1)
        if fim <= ini:
            fim = ini + timedelta(hours=1)
        corpo_tempo = {"start": {"dateTime": ini.isoformat(), "timeZone": FUSO.key},
                       "end": {"dateTime": fim.isoformat(), "timeZone": FUSO.key}}
        quando = f"{servico.nome_dia(ini.date()).lower()}, {ini:%H:%M}–{fim:%H:%M}"

    if ini < ctx.agora - timedelta(minutes=5):
        return Resultado("agenda", f"Esse horário ({quando}) já passou. Qual data você quis dizer?", "agenda")

    corpo = {"summary": titulo, **corpo_tempo,
             "extendedProperties": {"private": {"origem": "meu-assessor"}}}
    if local:
        corpo["location"] = local
    resumo = f"*{titulo}* — {quando}" + (f", em {local}" if local else "") + f" ({CALENDARIOS[calendario]})"

    msg = f"Vou marcar: {resumo}."
    if not dia_inteiro:
        existentes = servico.eventos_periodo(ctx.agenda, ini, fim)
        choques = [e for e in existentes if not e.dia_inteiro and e.ocupado and e.inicio < fim and ini < e.fim]
        if choques:
            msg += "\n⚠️ Bate com: " + "; ".join(f"{e.titulo} ({e.inicio:%H:%M}–{e.fim:%H:%M})" for e in choques)
    confirmacoes.criar(ctx.s, "criar_evento", {"calendario": calendario, "corpo": corpo, "resumo": resumo}, ctx.agora)
    return Resultado("agenda", msg + "\n\nPosso marcar? Responde *sim* ou *não*.", "agenda")


def propor_rotina(ctx: Contexto) -> Resultado:
    servico.garantir_rotina(ctx.s)
    pendentes = servico.rotina_pendente(ctx.s)
    if not pendentes:
        return Resultado("rotina", "Sua rotina semanal já está toda na agenda. ✅\n\n" + servico.descrever_rotina(ctx.s),
                         "agenda")
    confirmacoes.criar(ctx.s, "criar_rotina", {}, ctx.agora, minutos=24 * 60)
    return Resultado("rotina", (
        "Esta é a sua rotina semanal:\n\n" + servico.descrever_rotina(ctx.s) +
        f"\n\nPosso colocar na Google Agenda? Viram *{len(pendentes)} compromissos que se repetem toda semana*, "
        "cada um no calendário certo. Os que só acontecem às vezes eu não fixo.\n"
        "⚠️ Terça e quinta, a *mentoria (19:30)* bate com as *visitas (até 20:00)*. Vou manter os dois e te "
        "avisar. Se quiser mudar algum horário, é só me falar.\n\n"
        "Responde *sim* ou *não*."), "agenda")


# ---------- Executores das confirmações ----------

MSG_DESCONECTADA = "A Google Agenda se desconectou. Manda *conectar agenda* e depois me pede de novo."


def _exec_criar_evento(ctx: Contexto, payload: dict) -> str:
    if ctx.agenda is None:
        return MSG_DESCONECTADA
    ids = servico.garantir_calendarios(ctx.s, ctx.agenda)
    ctx.agenda.criar_evento(ids[payload["calendario"]], payload["corpo"])
    return f"Pronto, marquei: {payload['resumo']}. ✅"


def _exec_criar_rotina(ctx: Contexto, payload: dict) -> str:
    if ctx.agenda is None:
        return MSG_DESCONECTADA
    ids = servico.garantir_calendarios(ctx.s, ctx.agenda)
    n = servico.criar_rotina(ctx.s, ctx.agenda, ids, ctx.agora.date())
    return (f"Pronto! Coloquei {n} compromissos da sua rotina na Google Agenda, repetindo toda semana. ✅\n"
            "Pode ajustar qualquer um direto no Google, que eu respeito o que estiver lá.")


EXECUTORES = {"criar_evento": _exec_criar_evento, "criar_rotina": _exec_criar_rotina}
