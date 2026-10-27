"""Texto do WhatsApp para a agenda (só formatação: recebe `servico.dados_por_dia` e `agenda.dados_*`)."""
from collections import Counter
from datetime import date, datetime

from assessor.agenda.rotina_padrao import DIAS
from assessor.agentes.base import tratamento


def _hora(iso: str) -> str:
    return datetime.fromisoformat(iso).strftime("%H:%M")


def nome_dia(d: date) -> str:
    return f"{DIAS[d.weekday()].capitalize()}, {d:%d/%m}"


def dias(d: dict) -> str:
    """Agenda por dia, com a rotina pausada e os conflitos."""
    linhas = []
    for dia in d["dias"]:
        linhas.append(f"*{nome_dia(date.fromisoformat(dia['data']))}*")
        if dia["pausa"]:
            linhas.append(f"🏖️ Rotina pausada: {dia['pausa']}")
        if not dia["eventos"] and not dia["pausa"]:
            linhas.append("• nada marcado")
        for e in dia["eventos"]:
            quando = "Dia todo" if e["dia_inteiro"] else f"{_hora(e['inicio'])}–{_hora(e['fim'])}"
            linhas.append(f"• {quando} {e['titulo']}")
        linhas.append("")
    if d["conflitos"]:
        linhas.append("⚠️ *Conflitos*")
        linhas += [f"• {DIAS[c['dia_semana']][:3]} {_hora(c['inicio'])}–{_hora(c['fim'])}: {c['a']} × {c['b']}"
                   for c in d["conflitos"]]
        linhas.append("Não mudo nada sem você pedir.")
    return "\n".join(linhas).strip()


DIAS_DETALHADO = 7  # até uma semana: dia a dia; mais que isso: lista curta (regra do WhatsApp curto, 26/10/2026)
MAX_LINHAS = 15
REPETIDO = 3  # vezes no período para contar como rotina
APP = "📱 Período completo no app Pastor One (Agenda)."


def _sem_acento(t: str) -> str:
    from assessor.comum import normalizar
    return normalizar(t)


def curta(d: dict, titulo: str) -> str:
    """Período longo (mês, ano): uma linha por compromisso, no máximo 15. O que se repete 3+ vezes no período
    (oração, exercício, almoço… da rotina) não entra: é rotina, e iria encher a lista."""
    vistos, unicos = set(), []
    for dia in d["agenda"]["dias"]:
        for e in dia["eventos"]:
            chave = (e["titulo"], e["inicio"][:16])
            if chave not in vistos:  # evento de vários dias: aparece uma vez, no primeiro dia
                vistos.add(chave)
                unicos.append(e)
    vezes = Counter(_sem_acento(e["titulo"]) for e in unicos)
    repetidos = {tit for tit, n in vezes.items() if n >= REPETIDO} if d["categoria"] != "rotina" else set()
    itens = []
    for e in unicos:
        if _sem_acento(e["titulo"]) in repetidos:
            continue
        ini = datetime.fromisoformat(e["inicio"])
        quando = f"{DIAS[ini.weekday()][:3]} {ini:%d/%m}" + ("" if e["dia_inteiro"] else f" {ini:%H:%M}")
        itens.append(f"• {quando} {e['titulo'].strip()}")
    pausas, atual = [], None
    for dia in d["agenda"]["dias"]:  # dias seguidos com a mesma pausa viram um intervalo
        if dia["pausa"] and atual and atual[2] == dia["pausa"]:
            atual[1] = dia["data"]
        elif dia["pausa"]:
            atual = [dia["data"], dia["data"], dia["pausa"]]
            pausas.append(atual)
        else:
            atual = None
    linhas = [titulo]
    linhas += [f"🏖️ Rotina pausada {date.fromisoformat(a):%d/%m}" + (f" a {date.fromisoformat(b):%d/%m}" if b != a else "")
               + f": {m}" for a, b, m in pausas]
    linhas += itens[:MAX_LINHAS] or ["Nada marcado fora da rotina nesse período."]
    if len(itens) > MAX_LINHAS:
        linhas.append(f"…e mais {len(itens) - MAX_LINHAS} compromissos.")
    nota = [f"_Fora da lista: {len(repetidos)} compromissos da rotina que se repetem._"] if repetidos else []
    return "\n".join(linhas + [""] + nota + [APP])

def consulta(d: dict) -> str:
    titulo = d["titulo"]
    a, b = date.fromisoformat(d["agenda"]["inicio"]), date.fromisoformat(d["agenda"]["fim"])
    if (b - a).days + 1 > DIAS_DETALHADO:
        fim = f" a {b:%d/%m}" if b != a else ""
        return curta(d, titulo or f"*{d['nome_categoria'] or 'Agenda'} — {a:%d/%m}{fim}*")
    if d["categoria"]:
        titulo = titulo or f"*{d['nome_categoria']}*"
        if d["vazio"]:
            return f"{titulo}\n\nNada nesse período."
        # numa categoria só, os dias vazios não interessam
        blocos = [b for b in dias(d["agenda"]).split("\n\n") if "nada marcado" not in b]
        return f"{titulo}\n\n" + "\n\n".join(blocos)
    corpo = dias(d["agenda"])
    return f"{titulo}\n\n{corpo}" if titulo else corpo


def resumo_dia(d: dict) -> str:
    hoje = date.fromisoformat(d["hoje"])
    if d["livre"]:
        return f"Bom dia, {tratamento()}! ☀️ Hoje ({nome_dia(hoje).lower()}) a agenda está livre."
    return f"Bom dia, {tratamento()}! ☀️ Sua agenda de hoje:\n\n{dias(d['agenda'])}"
