"""Texto do WhatsApp para a agenda (só formatação: recebe `servico.dados_por_dia` e `agenda.dados_*`)."""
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


def consulta(d: dict) -> str:
    titulo = d["titulo"]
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
