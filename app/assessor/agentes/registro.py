"""Finanças pessoais e anotações: ganhos (salário etc.), gastos, ideias e tarefas, por texto ou áudio.

O banco é a fonte da verdade. A planilha "Meu Assessor" recebe uma linha por registro;
se o envio falhar, o registro fica pendente e vai junto no próximo envio que der certo.
"""
from calendar import monthrange
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation

from sqlalchemy import select
from sqlalchemy.orm import Session

from assessor.agentes.base import Contexto, Resultado
from assessor.config import get_settings
from assessor.google.sheets import PlanilhaAPI
from assessor.ia.provedor import ProvedorIA
from assessor.models import Registro

TIPOS = ("ganho", "gasto", "ideia", "tarefa", "outro")
ROTULO = {"ganho": ("💵", "Ganho"), "gasto": ("💸", "Gasto"), "ideia": ("💡", "Ideia"),
          "tarefa": ("📝", "Tarefa"), "outro": ("🗒️", "Anotação")}
CATEGORIAS_GASTO = ("moradia", "alimentação", "combustível", "transporte", "saúde", "educação", "dízimo e ofertas",
                    "lazer", "vestuário", "família", "dívidas e cartão", "outros")
CATEGORIAS_GANHO = ("salário", "reembolso", "extra", "presente", "rendimento", "outros")
MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro",
         "novembro", "dezembro"]

PROMPT = f"""Você extrai dados de uma anotação de finanças pessoais (ou ideia/tarefa) enviada no WhatsApp.
Responda SOMENTE com JSON: {{"tipo": "ganho|gasto|ideia|tarefa|outro", "descricao": "resumo curto",
"valor": 0, "categoria": ""}}
- ganho: dinheiro que entrou (salário, subsídio, reembolso, extra, presente, rendimento).
- gasto: dinheiro que saiu (compras, contas, combustível, dízimo, ofertas, parcelas).
- valor: número em reais (ex.: "trinta reais" = 30; "1,5 mil" = 1500; "5 mil" = 5000), ou 0 se não houver.
- categoria de gasto: uma de {", ".join(CATEGORIAS_GASTO)}.
  combustível = gasolina, etanol, diesel, abastecer. transporte = Uber, ônibus, pedágio, estacionamento, manutenção.
- categoria de ganho: uma de {", ".join(CATEGORIAS_GANHO)}.
- ideia/tarefa/outro: categoria vazia.
- descricao: curta, sem repetir o valor (ex.: "gasolina", "salário de outubro", "conta de luz")."""


def brl(v: Decimal | float) -> str:
    s = f"{Decimal(v):,.2f}"
    return "R$ " + s.replace(",", "X").replace(".", ",").replace("X", ".")


def _valor(v) -> Decimal:
    if isinstance(v, (int, float, Decimal)):
        texto = str(v)
    else:
        texto = str(v or "0").strip().replace("R$", "").strip()
        if "," in texto:  # formato brasileiro: 1.234,56
            texto = texto.replace(".", "").replace(",", ".")
    try:
        d = Decimal(texto)
    except InvalidOperation:
        return Decimal(0)
    return d.quantize(Decimal("0.01")) if d > 0 else Decimal(0)


def _categoria(tipo: str, v) -> str:
    c = str(v or "").strip().lower()
    validas = CATEGORIAS_GASTO if tipo == "gasto" else CATEGORIAS_GANHO if tipo == "ganho" else ()
    if not validas:
        return ""
    return c if c in validas else "outros"


def registrar(texto: str, ctx: Contexto, ia: ProvedorIA) -> Resultado:
    r = ia.json_chat(PROMPT, texto)
    tipo = str(r.get("tipo", "outro")).lower().strip()
    tipo = tipo if tipo in TIPOS else "outro"
    reg = Registro(mensagem_id=ctx.mensagem_id, data=ctx.agora.date(), hora=ctx.agora.time().replace(second=0,
                   microsecond=0), tipo=tipo, descricao=str(r.get("descricao") or texto).strip()[:500],
                   valor=_valor(r.get("valor")), categoria=_categoria(tipo, r.get("categoria")),
                   origem=ctx.origem, transcricao_original=texto)
    ctx.s.add(reg)
    ctx.s.commit()

    emoji, rotulo = ROTULO[tipo]
    msg = f"Anotado! {emoji} {rotulo}: {reg.descricao}"
    if reg.valor > 0:
        msg += f" — {brl(reg.valor)}"
    if reg.categoria:
        msg += f" ({reg.categoria})"
    msg += "."
    if tipo in ("ganho", "gasto") and reg.valor == 0:
        msg += " Não peguei o valor — se quiser, manda de novo com quanto foi."
    if (aviso := enviar_pendentes(ctx.s, ctx.planilha)) is not None:
        msg += f"\n⚠️ {aviso}"
    return Resultado("registro", msg, "registro")


def linha_planilha(reg: Registro) -> list:
    return [f"{reg.data:%d/%m/%Y}", f"{reg.hora:%H:%M}", reg.tipo, reg.descricao, float(reg.valor), reg.categoria,
            reg.origem, reg.transcricao_original]


def enviar_pendentes(s: Session, planilha: PlanilhaAPI | None) -> str | None:
    """Manda à planilha tudo que está pendente, em ordem. Devolve um aviso se algo ficou para trás."""
    planilha_id = get_settings().google_planilha_id
    pendentes = list(s.scalars(select(Registro).where(Registro.planilha_status == "pendente").order_by(Registro.id)))
    if not pendentes:
        return None
    if planilha is None or not planilha_id:
        motivo = "planilha não configurada" if not planilha_id else "Google não conectado"
        return f"Guardei aqui, mas não mandei pra planilha ({motivo})."
    for reg in pendentes:
        try:
            planilha.acrescentar_linha(planilha_id, linha_planilha(reg))
        except Exception as e:  # noqa: BLE001 — falha da planilha nunca perde o registro
            reg.planilha_erro = repr(e)[:1000]
            s.commit()
            sem_permissao = "403" in str(e) or "401" in str(e)
            return ("Guardei aqui, mas a planilha recusou o acesso. Manda *conectar agenda* de novo pra liberar a "
                    "planilha." if sem_permissao else
                    f"Guardei aqui, mas a planilha não respondeu. Tento de novo no próximo registro "
                    f"({len(pendentes)} na fila).")
        reg.planilha_status, reg.planilha_erro = "enviado", ""
        s.commit()
    return None


def _soma(regs: list[Registro], tipo: str) -> Decimal:
    return sum((r.valor for r in regs if r.tipo == tipo), Decimal(0))


def _registros(s: Session, inicio: date, fim: date) -> list[Registro]:
    return list(s.scalars(select(Registro).where(Registro.data >= inicio, Registro.data <= fim)
                          .order_by(Registro.data, Registro.id)))


def resumo_de_ontem(s: Session, hoje: date) -> str:
    """Bloco do resumo da manhã: o dia de ontem e o mês de ontem até ali (no dia 1º, o mês anterior fechado)."""
    ontem = hoje - timedelta(1)
    linhas = []

    do_dia = _registros(s, ontem, ontem)
    if do_dia:
        ganhos, gastos = _soma(do_dia, "ganho"), _soma(do_dia, "gasto")
        linhas.append(f"📊 *Ontem ({ontem:%d/%m})*: entrou {brl(ganhos)} · saiu {brl(gastos)}")
        linhas += [f"• {ROTULO[r.tipo][0]} {r.descricao} — {brl(r.valor)}" for r in do_dia
                   if r.tipo in ("ganho", "gasto") and r.valor > 0]
        for tipo, cab in (("ideia", "💡 Ideias"), ("tarefa", "📝 Tarefas")):
            if itens := [r for r in do_dia if r.tipo == tipo]:
                linhas.append(f"{cab}:")
                linhas += [f"• {r.descricao}" for r in itens]

    if mes := _bloco_mes(s, ontem):
        linhas.append("\n" + mes)
    return "\n".join(linhas).strip()


def _bloco_mes(s: Session, ate: date, maiores: int = 3) -> str:
    """Ganhos, gastos e saldo do mês de `ate`, do dia 1º até `ate`, com as categorias que mais pesaram."""
    do_mes = [r for r in _registros(s, ate.replace(day=1), ate) if r.tipo in ("ganho", "gasto")]
    if not do_mes:
        return ""
    ganhos, gastos = _soma(do_mes, "ganho"), _soma(do_mes, "gasto")
    fechado = ate.day == monthrange(ate.year, ate.month)[1]
    titulo = f"{MESES[ate.month - 1].capitalize()} " + ("(fechado)" if fechado else f"até {ate:%d/%m}")
    linhas = [f"📅 *{titulo}*: ganhos {brl(ganhos)} · gastos {brl(gastos)} · saldo *{brl(ganhos - gastos)}*"]
    por_cat: dict[str, Decimal] = {}
    for r in do_mes:
        if r.tipo == "gasto":
            por_cat[r.categoria or "outros"] = por_cat.get(r.categoria or "outros", Decimal(0)) + r.valor
    if por_cat:
        top = sorted(por_cat.items(), key=lambda kv: kv[1], reverse=True)[:maiores]
        linhas.append("Onde mais saiu: " + ", ".join(f"{c} {brl(v)}" for c, v in top))
    return "\n".join(linhas)


def situacao_do_mes(ctx: Contexto) -> Resultado:
    """Resposta para perguntas como "quanto gastei esse mês?" — com os registros até agora, hoje incluído."""
    bloco = _bloco_mes(ctx.s, ctx.agora.date(), maiores=5)
    if not bloco:
        return Resultado("financas", "Ainda não tenho nenhum ganho ou gasto anotado este mês. "
                                     "Manda tipo \"gastei 30 de gasolina\" que eu começo a somar.", "registro")
    return Resultado("financas", bloco, "registro")
