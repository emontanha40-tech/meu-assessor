"""Agente 10 (acompanhamento) — visitas pastorais feitas, estudos bíblicos e indicadores do mês.

Sigilo (comando mestre + LGPD): o resumo da visita é administrativo; o que for sensível (saúde,
aconselhamento, problemas pessoais) vai cifrado em `detalhes_cifrados` e só aparece se o pastor pedir.
A IA só estrutura o pedido; quem grava e consulta é o código. As consultas têm a parte de dados (dados_*, para
o aplicativo) e o texto do grupo em acompanhamento_whatsapp.py.
"""
import json
from calendar import monthrange
from collections import Counter
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from assessor.agentes import acompanhamento_whatsapp
from assessor.agentes.acompanhamento_whatsapp import ICONE
from assessor.agentes.base import Contexto, Resultado, calendario_referencia, com_historico
from assessor.comum import buscar_por_nome, igreja_por_nome, normalizar as normalizar_titulo
from assessor.ia.provedor import ProvedorIA
from assessor.models import EstudoBiblico, Igreja, Membro, Visita
from assessor.seguranca import cifrar, decifrar

TIPOS_VISITA = ("visita", "enfermo", "aconselhamento", "outro")
STATUS_ESTUDO = ("ativo", "pausado", "concluido", "batismo", "desistiu")

PROMPT = """Você estrutura pedidos de um pastor sobre o ACOMPANHAMENTO pastoral: visitas que ele JÁ FEZ, estudos
bíblicos e o relatório do mês. (Marcar/agendar visita futura NÃO é aqui.)
Igrejas do distrito: {igrejas}

CALENDÁRIO DE REFERÊNCIA (use estas datas):
{calendario}

Responda SOMENTE com JSON:
{{"acao": "registrar_visita|novo_estudo|atualizar_estudo|visitas_periodo|sem_visita|estudos|relatorio|detalhes_visita|outro",
"pessoa": "", "igreja": "", "data": "", "tipo": "visita|enfermo|aconselhamento|outro", "resumo": "", "detalhes": "",
"serie": "", "licao": 0, "total": 0, "status": "", "inicio": "", "fim": "", "numero": 0}}

- registrar_visita: "visitei a irmã Keila hoje", "fui na casa do seu João ontem". data = AAAA-MM-DD (hoje se não
  disser). pessoa = como foi dito. tipo: enfermo (doente/hospital), aconselhamento (aconselhar, crise,
  problema pessoal), visita (padrão).
  SIGILO: "resumo" é curto e administrativo, SEM dados sensíveis (doenças, problemas pessoais, conteúdo de
  conversa). Tudo que for sensível vai em "detalhes". Em aconselhamento, resumo = "Aconselhamento".
- novo_estudo: "comecei estudo com o João, série Está Escrito, 28 lições". pessoa, serie, total, igreja.
- atualizar_estudo: "o João está na lição 5" (licao), "a Maria concluiu" (status concluido), "vai ser
  batizada" (status batismo), "parou"/"pausou" (pausado), "desistiu" (desistiu).
- visitas_periodo: "visitas do mês", "quantas visitas fiz essa semana". inicio/fim AAAA-MM-DD (padrão: mês atual).
- sem_visita: "quem eu não visito há mais tempo (em Sertaneja)". igreja SÓ se o pastor disser a igreja NESTA
  mensagem (não tire a igreja da conversa anterior).
- estudos: "meus estudos bíblicos", "como estão os estudos".
- relatorio: "relatório do mês", "indicadores de outubro". inicio/fim do mês.
- detalhes_visita: "me mostra os detalhes da visita 3" (numero = 3).
- Se for continuação da conversa, use a conversa recente."""


def _data(v, padrao: date) -> date:
    try:
        return date.fromisoformat(str(v)[:10])
    except (TypeError, ValueError):
        return padrao


def _igreja_id(s: Session, nome: str) -> int | None:
    igreja = igreja_por_nome(s, nome)
    return igreja.id if igreja else None


def _nome_igreja(s: Session, igreja_id: int | None) -> str:
    return s.get(Igreja, igreja_id).nome if igreja_id else ""


TRATAMENTOS = {"irma", "irmao", "ir", "seu", "sr", "sra", "dona", "dna", "pastor", "pr", "pra", "anciao", "diacono",
               "diaconisa", "tia", "tio", "vo", "vovo", "o", "a"}


def _sem_tratamento(pessoa: str) -> str:
    """'irmã Keila' → 'Keila'; 'seu Joaquim' → 'Joaquim' (para achar no cadastro)."""
    palavras = pessoa.split()
    while palavras and normalizar_titulo(palavras[0]) in TRATAMENTOS:
        palavras.pop(0)
    return " ".join(palavras) or pessoa


def _vincular(s: Session, pessoa: str) -> tuple[Membro | None, int]:
    """Liga ao cadastro só quando o nome aponta para uma pessoa só (família/apelido ficam sem vínculo)."""
    if normalizar_titulo(pessoa).startswith("familia"):
        return None, 0
    achados = buscar_por_nome(s, _sem_tratamento(pessoa))
    return (achados[0], 1) if len(achados) == 1 else (None, len(achados))


def responder(texto: str, ctx: Contexto, ia: ProvedorIA) -> Resultado:
    s, hoje = ctx.s, ctx.agora.date()
    igrejas = list(s.scalars(select(Igreja.nome).order_by(Igreja.nome)))
    fim_mes_passado = hoje.replace(day=1) - timedelta(1)
    limites = (f"Mês atual: {hoje.replace(day=1)} a {hoje.replace(day=monthrange(hoje.year, hoje.month)[1])}. "
               f"Mês passado: {fim_mes_passado.replace(day=1)} a {fim_mes_passado}.")
    sistema = PROMPT.format(igrejas=json.dumps(igrejas, ensure_ascii=False),
                            calendario=calendario_referencia(ctx.agora, dias=3, antes=10) + "\n" + limites)
    r = ia.json_chat(sistema, com_historico(ctx, texto))
    acao = str(r.get("acao", "outro"))
    if acao == "registrar_visita":
        texto_r = registrar_visita(ctx, r)
    elif acao == "novo_estudo":
        texto_r = novo_estudo(ctx, r)
    elif acao == "atualizar_estudo":
        texto_r = atualizar_estudo(ctx, r)
    elif acao in ("visitas_periodo", "relatorio"):
        ini = _data(r.get("inicio"), hoje.replace(day=1))
        fim = _data(r.get("fim"), ini.replace(day=monthrange(ini.year, ini.month)[1]))
        texto_r = visitas_periodo(s, ini, fim) if acao == "visitas_periodo" else relatorio(s, ini, fim)
    elif acao == "sem_visita":
        igreja = str(r.get("igreja") or "")
        if normalizar_titulo(igreja) not in normalizar_titulo(texto):  # a IA puxa a igreja da conversa anterior
            igreja = ""
        texto_r = sem_visita(s, _igreja_id(s, igreja), hoje)
    elif acao == "estudos":
        texto_r = estudos(s)
    elif acao == "detalhes_visita":
        texto_r = detalhes_visita(s, int(r.get("numero") or 0))
    else:
        texto_r = ("Não entendi. Exemplos: \"visitei a irmã Keila hoje\", \"o João está na lição 5\", "
                   "\"quem eu não visito há mais tempo?\", \"relatório do mês\".")
    return Resultado("acompanhamento", texto_r, "acompanhamento")


# ---------------- visitas ----------------

def registrar_visita(ctx: Contexto, r: dict) -> str:
    s, hoje = ctx.s, ctx.agora.date()
    pessoa = str(r.get("pessoa") or "").strip()
    if not pessoa:
        return "Quem você visitou? Me diz o nome (ou \"família tal\")."
    tipo = r.get("tipo") if r.get("tipo") in TIPOS_VISITA else "visita"
    membro, n = _vincular(s, pessoa)
    igreja_id = membro.igreja_id if membro else _igreja_id(s, str(r.get("igreja") or ""))
    detalhes = str(r.get("detalhes") or "").strip()
    resumo = "Aconselhamento" if tipo == "aconselhamento" else str(r.get("resumo") or "").strip().rstrip(".")[:255]
    v = Visita(data=min(_data(r.get("data"), hoje), hoje), membro_id=membro.id if membro else None,
               pessoa=membro.nome if membro else pessoa[:160], igreja_id=igreja_id, tipo=tipo, resumo=resumo,
               detalhes_cifrados=cifrar(detalhes) if detalhes else "", origem=ctx.origem)
    s.add(v)
    s.commit()
    igreja = f" ({_nome_igreja(s, igreja_id)})" if igreja_id else ""
    msg = f"Anotado! {ICONE[tipo]} {tipo.capitalize()} a {v.pessoa}{igreja} em {v.data:%d/%m}"
    msg += f" — {resumo}." if resumo else "."
    if detalhes:
        msg += " Os detalhes ficaram guardados com sigilo 🔒."
    if membro is None and n > 1:
        msg += f"\n(Achei {n} pessoas com esse nome no cadastro, então não liguei a ninguém — se quiser, fala o nome completo.)"
    return msg


def dados_visitas_periodo(s: Session, ini: date, fim: date) -> dict:
    """Visitas do período, só dados (sem os detalhes sigilosos, que só saem com dados_detalhes_visita)."""
    vs = list(s.scalars(select(Visita).where(Visita.data >= ini, Visita.data <= fim).order_by(Visita.data)))
    por_igreja = Counter(_nome_igreja(s, v.igreja_id) or "sem igreja" for v in vs)
    return {"inicio": ini.isoformat(), "fim": fim.isoformat(), "total": len(vs),
            "por_igreja": [{"igreja": k, "total": n} for k, n in por_igreja.most_common()],
            "visitas": [{"id": v.id, "data": v.data.isoformat(), "tipo": v.tipo, "pessoa": v.pessoa,
                         "igreja": _nome_igreja(s, v.igreja_id), "resumo": v.resumo,
                         "tem_detalhes": bool(v.detalhes_cifrados)} for v in vs]}


def visitas_periodo(s: Session, ini: date, fim: date) -> str:
    return acompanhamento_whatsapp.visitas_periodo(dados_visitas_periodo(s, ini, fim))


def dados_detalhes_visita(s: Session, numero: int) -> dict:
    """Detalhes sigilosos de UMA visita (dado restrito 🔒: só quando o pastor pede)."""
    v = s.get(Visita, numero) if numero else None
    if v is None:
        return {"numero": numero, "existe": False}
    return {"numero": numero, "existe": True, "id": v.id, "pessoa": v.pessoa, "data": v.data.isoformat(),
            "restrito": True, "detalhes": decifrar(v.detalhes_cifrados) if v.detalhes_cifrados else None}


def detalhes_visita(s: Session, numero: int) -> str:
    return acompanhamento_whatsapp.detalhes_visita(dados_detalhes_visita(s, numero))


def dados_sem_visita(s: Session, igreja_id: int | None, hoje: date) -> dict:
    """Membros do mais antigo ao mais recente sem visita (lista completa; o grupo mostra os primeiros)."""
    q = select(Membro).where(Membro.e_membro)
    if igreja_id:
        q = q.where(Membro.igreja_id == igreja_id)
    ultimas = dict(s.execute(select(Visita.membro_id, func.max(Visita.data)).where(Visita.membro_id.is_not(None))
                             .group_by(Visita.membro_id)).all())
    membros = sorted(s.scalars(q), key=lambda m: (ultimas.get(m.id) or date.min, m.nome))
    return {"igreja": _nome_igreja(s, igreja_id) if igreja_id else None, "por_igreja": not igreja_id,
            "ha_visitas": bool(ultimas),
            "pessoas": [{"id": m.id, "nome": m.nome, "igreja": _nome_igreja(s, m.igreja_id),
                         "ultima": u.isoformat() if (u := ultimas.get(m.id)) else None,
                         "dias": (hoje - u).days if u else None,
                         "situacao": m.classificacao.split(". ", 1)[-1] if m.classificacao else ""} for m in membros]}


def sem_visita(s: Session, igreja_id: int | None, hoje: date, limite: int = 15) -> str:
    return acompanhamento_whatsapp.sem_visita(dados_sem_visita(s, igreja_id, hoje), limite)


# ---------------- estudos bíblicos ----------------

def _estudo_por_nome(s: Session, pessoa: str) -> list[EstudoBiblico]:
    termos = normalizar_titulo(pessoa).split()
    abertos = s.scalars(select(EstudoBiblico).where(EstudoBiblico.status.in_(("ativo", "pausado"))))
    return [e for e in abertos if termos and all(any(p.startswith(t) for p in normalizar_titulo(e.interessado).split())
                                                 for t in termos)]


def novo_estudo(ctx: Contexto, r: dict) -> str:
    s, hoje = ctx.s, ctx.agora.date()
    pessoa = str(r.get("pessoa") or "").strip()
    if not pessoa:
        return "Com quem é o estudo? Me diz o nome."
    membro, _ = _vincular(s, pessoa)
    total = int(r.get("total") or 0) or None
    e = EstudoBiblico(interessado=membro.nome if membro else pessoa[:160], membro_id=membro.id if membro else None,
                      igreja_id=membro.igreja_id if membro else _igreja_id(s, str(r.get("igreja") or "")),
                      serie=str(r.get("serie") or "").strip()[:120], licao_atual=max(int(r.get("licao") or 1), 1),
                      total_licoes=total, inicio=hoje, atualizado_em=hoje)
    s.add(e)
    s.commit()
    serie = f", série {e.serie}" if e.serie else ""
    return f"Anotado! 📖 Estudo bíblico com {e.interessado}{serie}" + (f" ({total} lições)" if total else "") + "."


def atualizar_estudo(ctx: Contexto, r: dict) -> str:
    s, hoje = ctx.s, ctx.agora.date()
    achados = _estudo_por_nome(s, str(r.get("pessoa") or ""))
    if not achados:
        return "Não achei esse estudo em andamento. Manda \"meus estudos bíblicos\" pra ver a lista."
    if len(achados) > 1:
        return "Achei mais de um estudo com esse nome: " + "; ".join(e.interessado for e in achados) + ". Qual deles?"
    e = achados[0]
    if (licao := int(r.get("licao") or 0)) > 0:
        e.licao_atual = licao
    if r.get("status") in STATUS_ESTUDO:
        e.status = r["status"]
    e.atualizado_em = hoje
    s.commit()
    frase = {"concluido": "concluiu o estudo! 🎉", "batismo": "vai ser batizado(a)! 🙌", "pausado": "estudo pausado.",
             "desistiu": "estudo encerrado."}.get(e.status)
    if frase:
        return f"Anotado! 📖 {e.interessado}: {frase}"
    total = f" de {e.total_licoes}" if e.total_licoes else ""
    return f"Anotado! 📖 {e.interessado}: lição {e.licao_atual}{total}."


def dados_estudos(s: Session) -> dict:
    """Estudos bíblicos: os em andamento (ou pausados) e a contagem dos encerrados."""
    todos = list(s.scalars(select(EstudoBiblico).order_by(EstudoBiblico.status, EstudoBiblico.interessado)))
    contagem = Counter(e.status for e in todos)
    return {"total": len(todos), "em_andamento": contagem.get("ativo", 0),
            "abertos": [{"id": e.id, "interessado": e.interessado, "licao": e.licao_atual,
                         "total_licoes": e.total_licoes, "serie": e.serie, "status": e.status,
                         "igreja": _nome_igreja(s, e.igreja_id)}
                        for e in todos if e.status in ("ativo", "pausado")],
            "encerrados": {st: contagem.get(st, 0) for st in ("concluido", "batismo", "desistiu")}}


def estudos(s: Session) -> str:
    return acompanhamento_whatsapp.estudos(dados_estudos(s))


# ---------------- indicadores ----------------

def dados_relatorio(s: Session, ini: date, fim: date) -> dict:
    """Relatório pastoral do período: visitas, estudos e membros (cadastro do ACMS)."""
    vs = list(s.scalars(select(Visita).where(Visita.data >= ini, Visita.data <= fim)))
    ests = list(s.scalars(select(EstudoBiblico)))
    membros = list(s.scalars(select(Membro).where(Membro.e_membro)))
    por_class = Counter((m.classificacao.split(". ", 1)[-1] if m.classificacao else "sem classificação")
                        for m in membros)
    return {
        "inicio": ini.isoformat(), "fim": fim.isoformat(),
        "visitas": {"total": len(vs),
                    "por_tipo": [{"tipo": t, "total": n} for t, n in Counter(v.tipo for v in vs).most_common()],
                    "por_igreja": [{"igreja": k, "total": n} for k, n in
                                   Counter(_nome_igreja(s, v.igreja_id) or "sem igreja" for v in vs).most_common()]},
        "estudos": {"em_andamento": sum(1 for e in ests if e.status == "ativo"),
                    "comecaram": sum(1 for e in ests if ini <= e.inicio <= fim),
                    "concluidos": sum(1 for e in ests if e.status == "concluido" and ini <= e.atualizado_em <= fim),
                    "para_batismo": sum(1 for e in ests if e.status == "batismo" and ini <= e.atualizado_em <= fim)},
        "membros": {"total": len(membros),
                    "por_classificacao": [{"classificacao": k, "total": n} for k, n in por_class.most_common()]},
    }


def relatorio(s: Session, ini: date, fim: date) -> str:
    return acompanhamento_whatsapp.relatorio(dados_relatorio(s, ini, fim))


