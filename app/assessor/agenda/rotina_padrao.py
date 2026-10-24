"""Calendários do assessor e rotina semanal inicial (Fase 5 e Fase 6 do comando mestre).

Horários marcados como estimados vieram de termos vagos ("Manhã", "Noite", fim
não informado) e podem ser ajustados; itens condicionais ("quando programados",
"quando disponível") não viram eventos fixos.
"""
from datetime import time

CALENDARIOS: dict[str, str] = {
    "anp": "Calendário de Eventos ANP",  # atividades anuais da Associação e do distrito (PDF anual)
    "rotina": "Rotina Pastoral Semanal",
    "distritais": "Compromissos Distritais",
    "visitas": "Visitas Pastorais",
    "estudos": "Estudos Bíblicos",
    "reunioes": "Reuniões e Comissões",
    "pessoal": "Agenda Pessoal e Familiar",
    "itinerario": "Itinerário Pastoral",  # atendimentos do pastor nas igrejas locais (PDF do itinerário)
}
# Nomes usados antes: o calendário é renomeado no Google, sem perder os eventos.
NOMES_ANTIGOS = {"anp": ("ANP — Agenda Oficial",), "itinerario": ("Meu Itinerário",)}

SEG, TER, QUA, QUI, SEX, SAB, DOM = range(7)
DIAS = ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"]


def _t(h: str) -> time:
    hh, mm = h.split(":")
    return time(int(hh), int(mm))


# (dia, início, fim, atividade, calendário, estimado, condicional, observação)
ROTINA = [
    (SEG, None, None, "Folga — cuidado físico, mental, espiritual e familiar", "pessoal", False, False, ""),
    (TER, "08:00", "12:00", "Indicadores, ACMS, Power BI e 7mont", "rotina", True, False, "Original: 'Manhã'"),
    (TER, "17:00", "18:00", "Refeição e família", "pessoal", False, False, ""),
    (TER, "18:00", "20:00", "Visitas e estudos bíblicos", "visitas", False, False, "Conflita com mentoria 19:30–20:30"),
    (TER, "19:30", "20:30", "Mentoria de líderes", "reunioes", False, False, "Conflita com visitas 18:00–20:00"),
    (QUA, "08:00", "12:00", "Atividades administrativas e indicadores", "rotina", True, False, "Original: 'Manhã'"),
    (QUA, "19:00", "21:00", "Culto", "rotina", False, False, "Evitar reuniões simultâneas"),
    (QUI, "08:00", "12:00", "Indicadores e atividades administrativas", "rotina", True, False, "Original: 'Manhã'"),
    (QUI, "14:00", "17:00", "Agendamento de visitas", "visitas", False, False, ""),
    (QUI, "17:00", "18:00", "Refeição e família", "pessoal", False, False, ""),
    (QUI, "18:00", "20:00", "Visitas e estudos bíblicos", "visitas", False, False, "Conflita com mentoria 19:30–20:30"),
    (QUI, "19:30", "20:30", "Mentoria de líderes", "reunioes", False, False, "Conflita com visitas 18:00–20:00"),
    (SEX, "17:00", "18:00", "Preparação", "rotina", True, False, "Fim não informado"),
    (SEX, "18:00", "19:00", "Culto familiar e pôr do sol", "pessoal", False, False, ""),
    (SEX, "19:00", "21:00", "Pequenos grupos ou reunião de jovens", "rotina", True, True, "Quando programados"),
    (SAB, "09:00", "10:15", "Escola Sabatina", "rotina", True, False, "Fim = início do culto"),
    (SAB, "10:15", "12:00", "Culto", "rotina", True, False, "Fim não informado"),
    (SAB, "13:30", "15:00", "Comissões e treinamentos", "reunioes", True, True, "Conforme programação"),
    (SAB, "14:00", "16:00", "Reforço de visitas", "visitas", False, True, "Quando disponível"),
    (SAB, "19:00", "21:00", "Atividades familiares e confraternização", "pessoal", True, False, "Original: 'Noite'"),
    (DOM, "09:00", "11:00", "Desbravadores", "rotina", False, False, ""),
    (DOM, "19:30", "21:00", "Culto", "rotina", False, False, ""),
]


def itens_padrao():
    for dia, ini, fim, atividade, cal, estimado, condicional, obs in ROTINA:
        yield dict(dia_semana=dia, inicio=_t(ini) if ini else None, fim=_t(fim) if fim else None,
                   atividade=atividade, calendario_chave=cal, horario_estimado=estimado,
                   condicional=condicional, observacao=obs)
