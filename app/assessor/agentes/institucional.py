"""Agente 11 — agendas em PDF: a agenda oficial da ANP e o itinerário do pastor.

Fluxo: PDF no grupo → "é a ANP ou o seu itinerário?" → leitura → cruzamento com os calendários do Google
(o que já existe não é duplicado; choques de horário são avisados) → resumo + comparação com a versão
anterior → "sim" coloca os eventos confiáveis no calendário certo → os incertos esperam revisão.
"""
import base64
import hashlib
import re
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from assessor import confirmacoes
from assessor.agenda import servico
from assessor.agenda.rotina_padrao import CALENDARIOS
from assessor.agentes.base import FUSO, Contexto, Resultado
from assessor.anp import extracao, sincronizacao
from assessor.anp.versoes import Comparacao, comparar
from assessor.canais.base import Canal, MensagemRecebida
from assessor.config import get_settings
from assessor.models import AgendaFonte, Documento, EventoAnp

MSG_DESCONECTADA = "Pra colocar no calendário eu preciso da Google Agenda ligada. Manda *conectar agenda*."
MAX_LISTA = 15
JANELA_OUTRA_DATA = 45  # dias para procurar o mesmo evento marcado noutra data
TIPOS = {
    "anp": {"rotulo": "calendário de eventos da ANP", "de": "do calendário de eventos da ANP",
            "titulo": "Calendário de eventos — ANP e distrito", "comando": "calendário de eventos",
            "categoria": "eventos"},
    "itinerario": {"rotulo": "itinerário pastoral", "de": "do seu itinerário pastoral",
                   "titulo": "Itinerário pastoral", "comando": "itinerário pastoral", "categoria": "itinerario"},
}


def _eh_pdf(msg: MensagemRecebida) -> bool:
    return "pdf" in msg.mimetype.lower() or msg.nome_arquivo.lower().endswith(".pdf")


def _quando(ev: EventoAnp) -> str:
    q = f"{ev.data_inicio:%d/%m}" + (f"–{ev.data_fim:%d/%m}" if ev.data_fim else "")
    if ev.hora_inicio:
        q += f" {ev.hora_inicio:%H:%M}" + (f"–{ev.hora_fim:%H:%M}" if ev.hora_fim else "")
    return q


def tipo_da_resposta(texto: str) -> str | None:
    """'é a agenda da associação' → anp; 'meu itinerário' → itinerario; 'é um cupom' → comprovante; senão None."""
    t = extracao.normalizar_titulo(texto)
    if re.search(r"\b(comprovante|cupom|recibo|nota fiscal|gasto|despesa|boleto)\b", t):
        return "comprovante"
    if "itinerario" in t or "roteiro" in t or "atendimento" in t:
        return "itinerario"
    if re.search(r"\banp\b", t) or any(p in t for p in ("associacao", "oficial", "evento", "calendario", "anual")):
        return "anp"
    return None


# ---------------- recebimento ----------------

def receber_documento(s: Session, canal: Canal, msg: MensagemRecebida, agora: datetime) -> Resultado:
    if not _eh_pdf(msg):
        return Resultado("documento", "Recebi o arquivo! Por enquanto eu só leio PDF (agenda da ANP ou itinerário).")
    conteudo = base64.b64decode(canal.baixar_midia_base64(msg))
    sha = hashlib.sha256(conteudo).hexdigest()
    doc = s.scalar(select(Documento).where(Documento.sha256 == sha))
    if doc is None:
        pasta = Path(get_settings().dados_dir) / "documentos"
        pasta.mkdir(parents=True, exist_ok=True)
        caminho = pasta / f"{sha}.pdf"
        caminho.write_bytes(conteudo)  # o original é guardado como chegou e nunca é alterado
        doc = Documento(nome=msg.nome_arquivo or "documento.pdf", mimetype=msg.mimetype, sha256=sha,
                        caminho=str(caminho))
        s.add(doc)
        s.commit()
    else:
        fonte = s.scalar(select(AgendaFonte).where(AgendaFonte.documento_id == doc.id,
                                                   AgendaFonte.status == "processada"))
        if fonte is not None:
            info = TIPOS[fonte.tipo]
            return Resultado("documento", f"Esse PDF eu já li (é a versão {fonte.versao} {info['de']}). "
                                          f"Manda *{info['comando']}* pra ver os eventos.")
    confirmacoes.criar(s, "processar_pdf", {"documento_id": doc.id}, agora, minutos=60)
    return Resultado("documento", f"Recebi *{doc.nome}*. É o *calendário de eventos da ANP* ou o seu "
                                  "*itinerário pastoral*? Ou um *comprovante de gasto*?\nResponde *eventos*, "
                                  "*itinerário* ou *comprovante* (ou *não* pra deixar quieto). Eu leio e te mostro "
                                  "tudo *antes* de colocar qualquer coisa na agenda ou nas finanças.",
                     "institucional")


# ---------------- leitura ----------------

def _a_validar_no_sim(s: Session, ev: EventoAnp) -> bool:
    if ev.status != "extraido":
        return False
    if ev.confianca == "alta":
        return True
    if ev.mudanca == "igual" and ev.anterior_id:  # já aprovado numa versão anterior e não mudou
        ant = s.get(EventoAnp, ev.anterior_id)
        return bool(ant and ant.status == "sincronizado")
    return False


def processar(ctx: Contexto, documento_id: int, tipo: str) -> str:
    if ctx.ia is None:
        return "Pra ler o PDF eu preciso da OPENAI_API_KEY no arquivo .env."
    s = ctx.s
    doc = s.get(Documento, documento_id)
    if ctx.avisar:
        ctx.avisar(f"Lendo o PDF ({TIPOS[tipo]['rotulo']}) página por página… pode levar alguns minutos. 📄")
    versao = (s.scalar(select(func.max(AgendaFonte.versao)).where(AgendaFonte.tipo == tipo)) or 0) + 1
    fonte = AgendaFonte(documento_id=doc.id, versao=versao, tipo=tipo)
    s.add(fonte)
    s.commit()
    try:
        paginas = extracao.ler_pdf(Path(doc.caminho).read_bytes())
        ano = extracao.detectar_ano([p.texto for p in paginas], doc.nome)
        falhas: list[int] = []
        lidos = extracao.extrair_eventos(paginas, ctx.ia, ano, tipo, falhas)
    except Exception as e:
        fonte.status, fonte.erro = "erro", repr(e)[:2000]
        s.commit()
        raise

    eventos = [EventoAnp(fonte_id=fonte.id, chave=e.chave, titulo=e.titulo, data_inicio=e.data_inicio,
                         data_fim=e.data_fim, hora_inicio=e.hora_inicio, hora_fim=e.hora_fim, local=e.local,
                         departamento=e.departamento, pagina=e.pagina, confianca=e.confianca, duvida=e.duvida)
               for e in lidos]
    s.add_all(eventos)
    s.flush()
    remover_repetidos(eventos)
    eventos = [e for e in eventos if e.status != "ignorado"]
    anterior = sincronizacao.ultima_fonte(s, exceto_id=fonte.id, tipo=tipo)
    antigos = []
    if anterior and eventos:
        # só o período que o PDF novo cobre: a agenda de 2027 não "some" com a de 2026, nem o itinerário de um
        # trimestre com o do trimestre anterior
        ini = min(e.data_inicio for e in eventos)
        fim = max(e.data_fim or e.data_inicio for e in eventos)
        antigos = list(s.scalars(select(EventoAnp).where(EventoAnp.fonte_id == anterior.id,
                                                         EventoAnp.status != "ignorado",
                                                         EventoAnp.data_inicio >= ini, EventoAnp.data_inicio <= fim)))
    if antigos:
        comp = comparar(eventos, antigos)
    else:
        anterior = None  # nada em comum com o PDF anterior: é um período novo, não uma versão nova
        comp = Comparacao(novos=eventos)
    if ctx.agenda is not None:
        cruzar_com_google(ctx, eventos, tipo)
    fonte.status, fonte.paginas, fonte.ano_referencia = "processada", len(paginas), ano
    fonte.processado_em = datetime.now(UTC)
    fonte.erro = f"páginas não lidas: {', '.join(map(str, falhas))}" if falhas else ""
    s.commit()
    resumo = _resumo_leitura(s, fonte, eventos, comp, anterior, ctx)
    if falhas:
        resumo += (f"\n\n⚠️ Não consegui ler {len(falhas)} página(s): {', '.join(map(str, falhas))}. "
                   "Se tiverem eventos, me fala que eu tento de novo ou você confere no PDF.")
    return resumo


def remover_repetidos(eventos: list[EventoAnp]) -> int:
    """O mesmo evento escrito duas vezes no PDF (título parecido e datas que se cruzam) fica uma vez só;
    a repetição é marcada como ignorada. Devolve quantas foram tiradas."""
    mantidos: list[EventoAnp] = []
    tirados = 0
    for e in sorted(eventos, key=lambda x: (x.data_inicio, x.id or 0)):
        fim = e.data_fim or e.data_inicio
        repetido = next((m for m in mantidos if m.data_inicio <= fim and e.data_inicio <= (m.data_fim or m.data_inicio)
                         and (e.hora_inicio is None or m.hora_inicio is None or e.hora_inicio == m.hora_inicio)
                         and servico.titulos_parecidos(m.titulo, e.titulo)
                         and (not e.local or not m.local or servico.titulos_parecidos(m.local, e.local))), None)
        if repetido is not None and e.status != "sincronizado":
            e.status, e.duvida = "ignorado", f"repetido no PDF (#{repetido.id or '?'})"
            tirados += 1
        else:
            mantidos.append(e)
    return tirados


def _intervalo(ev: EventoAnp) -> tuple[datetime, datetime]:
    """Período do evento para comparar com o Google (evento sem hora = dias inteiros)."""
    ultimo = ev.data_fim or ev.data_inicio
    if ev.hora_inicio:
        ini = datetime.combine(ev.data_inicio, ev.hora_inicio, FUSO)
        fim = datetime.combine(ultimo, ev.hora_fim or ev.hora_inicio, FUSO)
        return ini, max(fim, ini + timedelta(minutes=1))
    return datetime.combine(ev.data_inicio, datetime.min.time(), FUSO), datetime.combine(
        ultimo + timedelta(1), datetime.min.time(), FUSO)


def cruzar_com_google(ctx: Contexto, eventos: list[EventoAnp], tipo: str) -> None:
    """Marca o que já existe em outro calendário (não será duplicado) e os choques de horário."""
    if not eventos:
        return
    proprio = CALENDARIOS[tipo]
    ini = min(_intervalo(e)[0] for e in eventos) - timedelta(days=JANELA_OUTRA_DATA)
    fim = max(_intervalo(e)[1] for e in eventos) + timedelta(days=JANELA_OUTRA_DATA)
    google = [g for g in servico.eventos_periodo(ctx.agenda, ini, fim) if g.calendario != proprio]
    por_dia: dict[date, list] = {}
    for g in google:
        d = g.inicio.date()
        while True:
            por_dia.setdefault(d, []).append(g)
            d += timedelta(1)
            if d >= g.fim.date() or not g.dia_inteiro:
                break
    for ev in eventos:
        e_ini, e_fim = _intervalo(ev)
        candidatos = por_dia.get(ev.data_inicio, [])
        # com horário dos dois lados, o horário também tem de bater
        igual = next((g for g in candidatos if servico.mesmo_compromisso(ev.titulo, ev.local, g.titulo)
                      and (not ev.hora_inicio or g.dia_inteiro or (g.inicio < e_fim and e_ini < g.fim))), None)
        if igual is not None:
            ev.ja_no_google, ev.status = igual.calendario[:160], "ja_no_google"
            continue
        # mesmo evento noutra data: a agenda da ANP muda — as duas datas ficam, só avisamos
        perto = [g for g in google if abs((g.inicio.date() - ev.data_inicio).days) <= JANELA_OUTRA_DATA
                 and servico.palavras_distintivas(ev.titulo)
                 and servico.mesmo_compromisso(ev.titulo, "", g.titulo)
                 and servico.titulos_parecidos(ev.titulo, g.titulo)]
        if perto:
            g = min(perto, key=lambda x: abs((x.inicio.date() - ev.data_inicio).days))
            fim_g = (g.fim - timedelta(1)).date() if g.dia_inteiro else g.inicio.date()
            ev.outra_data = (f"{g.inicio:%d/%m}" + (f"–{fim_g:%d/%m}" if fim_g != g.inicio.date() else "")
                             + f" em {g.calendario}")[:255]
        if ev.hora_inicio:
            choque = next((g for g in candidatos if not g.dia_inteiro and g.ocupado
                           and g.inicio < e_fim and e_ini < g.fim), None)
            if choque is not None:
                ev.conflito = f"{choque.titulo} ({choque.inicio:%H:%M}–{choque.fim:%H:%M})"[:255]


def _resumo_leitura(s, fonte, eventos, comp: Comparacao, anterior, ctx: Contexto) -> str:
    info = TIPOS[fonte.tipo]
    if not eventos:
        return (f"Li as {fonte.paginas} páginas, mas não encontrei eventos com data. "
                "Pode ser um PDF de outro tipo, ou a imagem está ruim de ler.")
    validar = [e for e in eventos if _a_validar_no_sim(s, e)]
    ja_existem = [e for e in eventos if e.status == "ja_no_google"]
    revisar = [e for e in eventos if e.status == "extraido" and e not in validar]
    linhas = [f"Li *{fonte.paginas} páginas* {info['de']} e encontrei *{len(eventos)} eventos*"
              + (f" de {fonte.ano_referencia}." if fonte.ano_referencia else " (não achei o ano no documento).")]
    linhas.append(f"• ✅ {len(validar)} novos com leitura confiável")
    if ctx.agenda is not None:
        linhas.append(f"• 📅 {len(ja_existem)} já estão no seu Google (não vou duplicar)")
    linhas.append(f"• 🔎 {len(revisar)} pra você revisar")
    if ja_existem:
        por_cal: dict[str, int] = {}
        for e in ja_existem:
            por_cal[e.ja_no_google] = por_cal.get(e.ja_no_google, 0) + 1
        linhas.append("   " + ", ".join(f"{n} em {c}" for c, n in sorted(por_cal.items(), key=lambda kv: -kv[1])))
    if anterior:
        linhas.append(f"\nComparando com a versão {anterior.versao}: *{len(comp.novos)} novos*, "
                      f"*{len(comp.alterados)} alterados*, {len(comp.iguais)} iguais.")
        for novo, ant, campos in comp.alterados[:10]:
            linhas.append(f"• {novo.titulo}: {_quando(ant)} → {_quando(novo)}"
                          + (f" (local: {novo.local or '—'})" if "local" in campos else ""))
        if comp.ausentes:
            linhas.append(f"⚠️ {len(comp.ausentes)} evento(s) da versão anterior não aparecem nesta. "
                          "*Não cancelei nada* — confira se foram mesmo retirados:")
            linhas += [f"• {a.titulo} ({_quando(a)})" for a in comp.ausentes[:10]]
    if diferentes := [e for e in eventos if e.outra_data and e.status != "ja_no_google"]:
        linhas.append("\n📌 *Datas diferentes de outro calendário* (mantive as duas — a agenda da ANP muda):")
        linhas += [f"• {e.titulo}: {_quando(e)} no PDF × {e.outra_data}" for e in diferentes[:10]]
    if conflitos := [e for e in eventos if e.conflito and e.status != "ja_no_google"]:
        linhas.append("\n⚠️ *Choques de horário com o que já está na sua agenda:*")
        linhas += [f"• {_quando(e)} {e.titulo} × {e.conflito}" for e in conflitos[:10]]
    if revisar:
        linhas.append("\n*Pra revisar:*")
        linhas += [f"#{e.id} {_quando(e)} {e.titulo}" + (f" — {e.duvida}" if e.duvida else "")
                   for e in revisar[:MAX_LISTA]]
        if len(revisar) > MAX_LISTA:
            linhas.append(f"… e mais {len(revisar) - MAX_LISTA}. Manda *revisar* pra ver todos.")
    if not validar:
        linhas.append("\nNão ficou nenhum evento novo e confiável pra eu colocar sozinho."
                      + (" Usa *validar* nos que estiverem certos." if revisar else ""))
        return "\n".join(linhas)
    confirmacoes.criar(ctx.s, "sincronizar_pdf", {"fonte_id": fonte.id}, ctx.agora, minutos=24 * 60)
    linhas.append(f"\nPosso colocar os *{len(validar)} novos confiáveis* no calendário *{CALENDARIOS[fonte.tipo]}*? "
                  "Responde *sim* ou *não*. Os de revisão ficam esperando você.")
    return "\n".join(linhas)


def _exec_processar(ctx: Contexto, payload: dict) -> str:
    return processar(ctx, payload["documento_id"], payload.get("tipo", "anp"))


def _exec_sincronizar(ctx: Contexto, payload: dict) -> str:
    if ctx.agenda is None:
        return MSG_DESCONECTADA
    s = ctx.s
    eventos = list(s.scalars(select(EventoAnp).where(EventoAnp.fonte_id == payload["fonte_id"])
                             .order_by(EventoAnp.data_inicio)))
    for ev in eventos:
        if _a_validar_no_sim(s, ev):
            ev.status = "validado"
    s.commit()
    return _sincronizar_e_relatar(ctx, eventos)


def _sincronizar_e_relatar(ctx: Contexto, eventos: list[EventoAnp]) -> str:
    ids = servico.garantir_calendarios(ctx.s, ctx.agenda)
    por_tipo: dict[str, list[EventoAnp]] = {}
    for e in eventos:
        por_tipo.setdefault(ctx.s.get(AgendaFonte, e.fonte_id).tipo, []).append(e)
    partes = []
    for tipo, evs in por_tipo.items():
        r = sincronizacao.sincronizar(ctx.s, ctx.agenda, ids[tipo], evs)
        partes.append(f"No calendário *{CALENDARIOS[tipo]}*: {r['criados']} criados, {r['atualizados']} atualizados, "
                      f"{r['sem_mudanca']} já estavam certos.")
    msg = "Pronto! " + " ".join(partes) + " ✅"
    if "itinerario" in por_tipo:  # a rotina se adapta ao itinerário novo na hora
        from assessor.agenda import pausas  # import tardio: evita ciclo
        if novas := pausas.atualizar_automaticas(ctx):
            msg += f"\n🏖️ Rotina pausada automaticamente em {len(novas)} período(s) fora do itinerário."
    if pendentes := len(_pendentes(ctx.s)):
        msg += f"\nAinda tem {pendentes} pra revisar — manda *revisar*."
    return msg


# processar_pdf_anp / sincronizar_anp: nomes antigos, mantidos para confirmações já abertas
EXECUTORES = {"processar_pdf": _exec_processar, "processar_pdf_anp": _exec_processar,
              "sincronizar_pdf": _exec_sincronizar, "sincronizar_anp": _exec_sincronizar}


# ---------------- revisão e consulta ----------------

def _pendentes(s: Session) -> list[EventoAnp]:
    """Eventos à espera de revisão, da versão mais recente de cada tipo de agenda."""
    pend = []
    for tipo in TIPOS:
        fonte = sincronizacao.ultima_fonte(s, tipo=tipo)
        if fonte is not None:
            pend += list(s.scalars(select(EventoAnp).where(EventoAnp.fonte_id == fonte.id,
                                                           EventoAnp.status == "extraido")))
    return sorted(pend, key=lambda e: (e.data_inicio, e.id))


def revisar(ctx: Contexto) -> Resultado:
    pend = _pendentes(ctx.s)
    if not pend:
        return Resultado("institucional", "Não tem nada da ANP nem do itinerário esperando revisão. ✅", "institucional")
    linhas = ["*Eventos pra revisar:*"]
    for e in pend:
        origem = "ANP" if ctx.s.get(AgendaFonte, e.fonte_id).tipo == "anp" else "itinerário"
        linhas.append(f"#{e.id} [{origem}] {_quando(e)} {e.titulo}" + (f" @ {e.local}" if e.local else "")
                      + (f" — {e.duvida}" if e.duvida else "") + f" (pág. {e.pagina})")
    linhas.append("\nPra colocar na agenda: *validar 12 15* (ou *validar todos*).\nPra descartar: *ignorar 13*.")
    return Resultado("institucional", "\n".join(linhas), "institucional")


def _ids(texto: str) -> list[int]:
    return [int(n) for n in re.findall(r"\d+", texto)]


def validar(ctx: Contexto, texto: str) -> Resultado:
    pend = _pendentes(ctx.s)
    alvo = pend if "todos" in texto.lower() else [e for e in pend if e.id in set(_ids(texto))]
    if not alvo:
        return Resultado("institucional", "Não achei esses números entre os pendentes. Manda *revisar* pra ver a lista.")
    for e in alvo:
        e.status = "validado"
    ctx.s.commit()
    if ctx.agenda is None:
        return Resultado("institucional", f"Marquei {len(alvo)} como validados. {MSG_DESCONECTADA}")
    return Resultado("institucional", _sincronizar_e_relatar(ctx, alvo), "institucional")


def ignorar(ctx: Contexto, texto: str) -> Resultado:
    alvo = [e for e in _pendentes(ctx.s) if e.id in set(_ids(texto))]
    if not alvo:
        return Resultado("institucional", "Não achei esses números entre os pendentes. Manda *revisar* pra ver a lista.")
    for e in alvo:
        e.status = "ignorado"
    ctx.s.commit()
    return Resultado("institucional", f"Beleza, descartei {len(alvo)}: " + "; ".join(e.titulo for e in alvo) + ".")


def _linhas_google(ctx: Contexto, categoria: str, dias: int) -> list[tuple[tuple, str, servico.Evento]]:
    hoje = ctx.agora.date()
    ini = datetime.combine(hoje, datetime.min.time(), FUSO)
    itens = []
    for g in servico.eventos_periodo(ctx.agenda, ini, ini + timedelta(days=dias + 1), categoria):
        quando = f"{g.inicio:%d/%m}" + (f"–{(g.fim - timedelta(1)):%d/%m}" if g.dia_inteiro and
                                          (g.fim - g.inicio).days > 1 else "")
        if not g.dia_inteiro:
            quando += f" {g.inicio:%H:%M}"
        itens.append(((g.inicio.date(), "" if g.dia_inteiro else f"{g.inicio:%H:%M}"), f"• {quando} {g.titulo}", g))
    return itens


def listar(ctx: Contexto, tipo: str = "anp", dias: int = 60) -> Resultado:
    """O documento completo (PDF) no período — inclusive o que já estava em outro calendário — mais o que foi
    acrescentado à mão no calendário da categoria, sem repetir."""
    info, hoje = TIPOS[tipo], ctx.agora.date()
    fonte = sincronizacao.ultima_fonte(ctx.s, tipo=tipo)
    do_pdf = []
    if fonte is not None:
        do_pdf = list(ctx.s.scalars(select(EventoAnp).where(
            EventoAnp.fonte_id == fonte.id, EventoAnp.status != "ignorado",
            func.coalesce(EventoAnp.data_fim, EventoAnp.data_inicio) >= hoje,
            EventoAnp.data_inicio <= hoje + timedelta(dias)).order_by(EventoAnp.data_inicio, EventoAnp.hora_inicio)))
    if ctx.agenda is None and fonte is None:
        return Resultado("institucional", f"Ainda não tenho o {info['rotulo']}. Me manda o PDF aqui no grupo.")
    pendentes = [e for e in do_pdf if e.status in ("extraido", "validado")]
    itens = [((e.data_inicio, f"{e.hora_inicio:%H:%M}" if e.hora_inicio else ""),
              f"• {_quando(e)} {e.titulo}" + (f" @ {e.local}" if e.local else "") + (" 🔎" if e in pendentes else ""))
             for e in do_pdf]
    if ctx.agenda is not None:
        for ordem, linha, g in _linhas_google(ctx, info["categoria"], dias):
            if not any(e.data_inicio <= g.inicio.date() <= (e.data_fim or e.data_inicio)
                       and servico.mesmo_compromisso(e.titulo, e.local, g.titulo) for e in do_pdf):
                itens.append((ordem, linha))
    linhas = [f"*{info['titulo']} — próximos {dias} dias*"]
    linhas += [linha for _, linha in sorted(itens, key=lambda x: x[0])] or ["Nada nesse período."]
    if pendentes:
        linhas.append("\n🔎 = veio do PDF e ainda não está em nenhum calendário (manda *revisar*).")
    return Resultado("institucional", "\n".join(linhas), "institucional")


def listar_associacao(ctx: Contexto, dias: int = 60) -> Resultado:
    """Agenda anual da ANP e da secretaria: o calendário digital "Calendário ANP - Secretaria"."""
    if ctx.agenda is None:
        return Resultado("institucional", MSG_DESCONECTADA)
    itens = _linhas_google(ctx, "associacao", dias)
    linhas = [f"*Agenda da Associação — próximos {dias} dias*"]
    linhas += [linha for _, linha, _ in itens] or ["Nada nesse período."]
    return Resultado("institucional", "\n".join(linhas), "institucional")
