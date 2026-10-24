"""Agente 11 — Gestão Institucional: agenda oficial da ANP a partir do PDF.

Fluxo: PDF no grupo → "é a agenda da ANP?" → leitura → resumo + comparação com a versão anterior →
"sim" coloca os eventos confiáveis no calendário → os incertos esperam revisão (validar/ignorar).
"""
import base64
import hashlib
import re
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from assessor import confirmacoes
from assessor.agenda import servico
from assessor.agentes.base import Contexto, Resultado
from assessor.anp import extracao, sincronizacao
from assessor.anp.versoes import Comparacao, comparar
from assessor.canais.base import Canal, MensagemRecebida
from assessor.config import get_settings
from assessor.models import AgendaFonte, Documento, EventoAnp

MSG_DESCONECTADA = "Pra colocar no calendário eu preciso da Google Agenda ligada. Manda *conectar agenda*."
MAX_LISTA = 15


def _eh_pdf(msg: MensagemRecebida) -> bool:
    return "pdf" in msg.mimetype.lower() or msg.nome_arquivo.lower().endswith(".pdf")


def _quando(ev: EventoAnp) -> str:
    q = f"{ev.data_inicio:%d/%m}" + (f"–{ev.data_fim:%d/%m}" if ev.data_fim else "")
    if ev.hora_inicio:
        q += f" {ev.hora_inicio:%H:%M}" + (f"–{ev.hora_fim:%H:%M}" if ev.hora_fim else "")
    return q


# ---------------- recebimento ----------------

def receber_documento(s: Session, canal: Canal, msg: MensagemRecebida, agora: datetime) -> Resultado:
    if not _eh_pdf(msg):
        return Resultado("documento", "Recebi o arquivo! Por enquanto eu só leio PDF (como a agenda da ANP).")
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
            return Resultado("documento", f"Esse PDF eu já li (é a versão {fonte.versao} da agenda da ANP). "
                                          "Manda *agenda anp* pra ver os eventos ou *revisar anp* pros pendentes.")
    confirmacoes.criar(s, "processar_pdf_anp", {"documento_id": doc.id}, agora, minutos=60)
    return Resultado("documento", f"Recebi *{doc.nome}*. É a agenda oficial da ANP?\n"
                                  "Se for, responde *sim* que eu leio e te mostro os eventos *antes* de colocar "
                                  "qualquer coisa na agenda.", "institucional")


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


def _exec_processar(ctx: Contexto, payload: dict) -> str:
    if ctx.ia is None:
        return "Pra ler o PDF eu preciso da OPENAI_API_KEY no arquivo .env."
    s = ctx.s
    doc = s.get(Documento, payload["documento_id"])
    if ctx.avisar:
        ctx.avisar("Lendo o PDF página por página… pode levar alguns minutos. 📄")
    versao = (s.scalar(select(func.max(AgendaFonte.versao))) or 0) + 1
    fonte = AgendaFonte(documento_id=doc.id, versao=versao)
    s.add(fonte)
    s.commit()
    try:
        paginas = extracao.ler_pdf(Path(doc.caminho).read_bytes())
        ano = extracao.detectar_ano([p.texto for p in paginas], doc.nome)
        lidos = extracao.extrair_eventos(paginas, ctx.ia, ano)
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
    anterior = sincronizacao.ultima_fonte(s, exceto_id=fonte.id)
    if anterior:
        antigos = list(s.scalars(select(EventoAnp).where(EventoAnp.fonte_id == anterior.id,
                                                         EventoAnp.status != "ignorado")))
        comp = comparar(eventos, antigos)
    else:
        comp = Comparacao(novos=eventos)
    fonte.status, fonte.paginas, fonte.ano_referencia = "processada", len(paginas), ano
    fonte.processado_em = datetime.now(UTC)
    s.commit()
    return _resumo_leitura(s, fonte, eventos, comp, anterior, ctx)


def _resumo_leitura(s, fonte, eventos, comp: Comparacao, anterior, ctx: Contexto) -> str:
    if not eventos:
        return (f"Li as {fonte.paginas} páginas, mas não encontrei eventos com data. "
                "Pode ser um PDF de outro tipo, ou a imagem está ruim de ler.")
    validar = [e for e in eventos if _a_validar_no_sim(s, e)]
    revisar = [e for e in eventos if e.status == "extraido" and e not in validar]
    linhas = [f"Li *{fonte.paginas} páginas* e encontrei *{len(eventos)} eventos*"
              + (f" de {fonte.ano_referencia}." if fonte.ano_referencia else " (não achei o ano no documento).")]
    linhas.append(f"• ✅ {len(validar)} com leitura confiável")
    linhas.append(f"• 🔎 {len(revisar)} pra você revisar")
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
    if revisar:
        linhas.append("\n*Pra revisar:*")
        linhas += [f"#{e.id} {_quando(e)} {e.titulo}" + (f" — {e.duvida}" if e.duvida else "") for e in revisar[:MAX_LISTA]]
        if len(revisar) > MAX_LISTA:
            linhas.append(f"… e mais {len(revisar) - MAX_LISTA}. Manda *revisar anp* pra ver todos.")
    if not validar:
        linhas.append("\nNenhum evento ficou confiável o bastante pra eu colocar sozinho. Usa *validar* nos que estiverem certos.")
        return "\n".join(linhas)
    confirmacoes.criar(ctx.s, "sincronizar_anp", {"fonte_id": fonte.id}, ctx.agora, minutos=24 * 60)
    linhas.append(f"\nPosso colocar os *{len(validar)} confiáveis* no calendário *ANP — Agenda Oficial*? "
                  "Responde *sim* ou *não*. Os de revisão ficam esperando você.")
    return "\n".join(linhas)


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
    r = sincronizacao.sincronizar(ctx.s, ctx.agenda, ids["anp"], eventos)
    pendentes = len(_pendentes(ctx.s))
    msg = (f"Pronto! No calendário *ANP — Agenda Oficial*: {r['criados']} criados, {r['atualizados']} atualizados"
           f", {r['sem_mudanca']} já estavam certos. ✅")
    if pendentes:
        msg += f"\nAinda tem {pendentes} pra revisar — manda *revisar anp*."
    return msg


EXECUTORES = {"processar_pdf_anp": _exec_processar, "sincronizar_anp": _exec_sincronizar}


# ---------------- revisão e consulta ----------------

def _fonte_atual(s: Session) -> AgendaFonte | None:
    return sincronizacao.ultima_fonte(s)


def _pendentes(s: Session) -> list[EventoAnp]:
    fonte = _fonte_atual(s)
    if fonte is None:
        return []
    return list(s.scalars(select(EventoAnp).where(EventoAnp.fonte_id == fonte.id, EventoAnp.status == "extraido")
                          .order_by(EventoAnp.data_inicio, EventoAnp.id)))


def revisar(ctx: Contexto) -> Resultado:
    pend = _pendentes(ctx.s)
    if not pend:
        return Resultado("institucional", "Não tem nada da agenda da ANP esperando revisão. ✅", "institucional")
    linhas = ["*Eventos da ANP pra revisar:*"]
    linhas += [f"#{e.id} {_quando(e)} {e.titulo}" + (f" @ {e.local}" if e.local else "")
               + (f" — {e.duvida}" if e.duvida else "") + f" (pág. {e.pagina})" for e in pend]
    linhas.append("\nPra colocar na agenda: *validar 12 15* (ou *validar todos*).\nPra descartar: *ignorar 13*.")
    return Resultado("institucional", "\n".join(linhas), "institucional")


def _ids(texto: str) -> list[int]:
    return [int(n) for n in re.findall(r"\d+", texto)]


def validar(ctx: Contexto, texto: str) -> Resultado:
    pend = _pendentes(ctx.s)
    alvo = pend if "todos" in texto.lower() else [e for e in pend if e.id in set(_ids(texto))]
    if not alvo:
        return Resultado("institucional", "Não achei esses números entre os pendentes. Manda *revisar anp* pra ver a lista.")
    for e in alvo:
        e.status = "validado"
    ctx.s.commit()
    if ctx.agenda is None:
        return Resultado("institucional", f"Marquei {len(alvo)} como validados. {MSG_DESCONECTADA}")
    return Resultado("institucional", _sincronizar_e_relatar(ctx, alvo), "institucional")


def ignorar(ctx: Contexto, texto: str) -> Resultado:
    alvo = [e for e in _pendentes(ctx.s) if e.id in set(_ids(texto))]
    if not alvo:
        return Resultado("institucional", "Não achei esses números entre os pendentes. Manda *revisar anp* pra ver a lista.")
    for e in alvo:
        e.status = "ignorado"
    ctx.s.commit()
    return Resultado("institucional", f"Beleza, descartei {len(alvo)}: " + "; ".join(e.titulo for e in alvo) + ".")


def listar(ctx: Contexto, dias: int = 60) -> Resultado:
    fonte = _fonte_atual(ctx.s)
    if fonte is None:
        return Resultado("institucional", "Ainda não tenho a agenda da ANP. Me manda o PDF aqui no grupo que eu leio.")
    hoje = ctx.agora.date()
    eventos = list(ctx.s.scalars(select(EventoAnp).where(
        EventoAnp.fonte_id == fonte.id, EventoAnp.status != "ignorado",
        func.coalesce(EventoAnp.data_fim, EventoAnp.data_inicio) >= hoje,
        EventoAnp.data_inicio <= hoje + timedelta(dias)).order_by(EventoAnp.data_inicio, EventoAnp.hora_inicio)))
    if not eventos:
        return Resultado("institucional", f"Nada na agenda da ANP nos próximos {dias} dias.", "institucional")
    linhas = [f"*Agenda da ANP — próximos {dias} dias* (versão {fonte.versao})"]
    linhas += [f"• {_quando(e)} {e.titulo}" + (f" @ {e.local}" if e.local else "")
               + ("" if e.status == "sincronizado" else " 🔎") for e in eventos]
    if any(e.status != "sincronizado" for e in eventos):
        linhas.append("\n🔎 = ainda não está no calendário (manda *revisar anp*).")
    return Resultado("institucional", "\n".join(linhas), "institucional")
