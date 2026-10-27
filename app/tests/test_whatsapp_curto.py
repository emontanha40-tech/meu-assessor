"""WhatsApp curto (etapa H1, regra do pastor de 26/10/2026): períodos longos e listas grandes viram resumo;
o detalhe fica no app."""
from datetime import date, datetime, timedelta

from assessor.agenda import agenda_whatsapp
from assessor.agentes import membros_whatsapp


def _evento(titulo, quando: datetime, dia_inteiro=False):
    return {"titulo": titulo, "inicio": quando.isoformat(), "fim": (quando + timedelta(hours=1)).isoformat(),
            "dia_inteiro": dia_inteiro, "calendario": "teste", "ocupado": True}


def _mes(eventos_por_dia: dict[int, list], pausas: dict[int, str] | None = None) -> dict:
    dias = [{"data": date(2026, 11, d).isoformat(), "pausa": (pausas or {}).get(d),
             "eventos": eventos_por_dia.get(d, [])} for d in range(1, 31)]
    return {"titulo": "", "categoria": None, "nome_categoria": None, "vazio": False,
            "agenda": {"inicio": "2026-11-01", "fim": "2026-11-30", "dias": dias, "conflitos": [{"a": "x"}]}}


def test_mes_vira_lista_curta_sem_a_rotina_repetida():
    por_dia = {d: [_evento("Oração e meditação", datetime(2026, 11, d, 6, 30))] for d in range(1, 31)}
    por_dia[3].append(_evento("Comissão Ministerial", datetime(2026, 11, 3, 15)))
    por_dia[7].append(_evento("Dia do Espírito de Profecia", datetime(2026, 11, 7), dia_inteiro=True))
    r = agenda_whatsapp.consulta(_mes(por_dia, {28: "Viagem", 29: "Viagem"}))
    linhas = r.splitlines()
    assert linhas[0] == "*Agenda — 01/11 a 30/11*"
    assert "🏖️ Rotina pausada 28/11 a 29/11: Viagem" in r
    assert "• ter 03/11 15:00 Comissão Ministerial" in r and "• sáb 07/11 Dia do Espírito de Profecia" in r
    assert "Oração" not in r and "_Fora da lista: 1 compromissos da rotina que se repetem._" in r
    assert "conflito" not in r and r.endswith("📱 Período completo no app Pastor One (Agenda).")


def test_no_maximo_15_compromissos():
    por_dia = {d: [_evento(f"Reunião {d}", datetime(2026, 11, d, 19))] for d in range(1, 31)}
    r = agenda_whatsapp.consulta(_mes(por_dia))
    assert r.count("\n• ") == 15 and "…e mais 15 compromissos." in r


def test_evento_de_varios_dias_aparece_uma_vez():
    congresso = _evento("Congresso", datetime(2026, 11, 10), dia_inteiro=True)
    r = agenda_whatsapp.consulta(_mes({10: [congresso], 11: [congresso], 12: [congresso]}))
    assert r.count("Congresso") == 1


def test_semana_continua_dia_a_dia():
    d = _mes({3: [_evento("Culto", datetime(2026, 11, 3, 19, 30))]})
    d["agenda"]["dias"] = d["agenda"]["dias"][:7]
    d["agenda"]["fim"] = "2026-11-07"
    d["agenda"]["conflitos"] = []
    r = agenda_whatsapp.consulta(d)
    assert "*Terça, 03/11*\n• 19:30–20:30 Culto" in r and "app" not in r


def _lideres(n: int) -> dict:
    deptos = ["Escola Sabatina", "Diaconato", "Ancionato/Diretoria"]
    return {"valido": True, "titulo": "Líderes e oficiais", "por_igreja": False, "onde": "Sertaneja",
            "pessoas": [{"id": i, "nome": f"Pessoa {i}", "igreja": "Sertaneja", "whatsapp": None,
                         "cargos": [{"cargo": "Membro", "departamento": deptos[i % 3], "outra_igreja": None}]}
                        for i in range(n)]}


def test_lideranca_grande_vira_contagem_por_departamento():
    r = membros_whatsapp.por_cargo(_lideres(20))
    assert r.startswith("*Líderes e oficiais — Sertaneja* (20 pessoas)")
    assert "• Diaconato: 7\n• Escola Sabatina: 7\n• Ancionato/Diretoria: 6" in r  # maiores primeiro
    assert "Pessoa" not in r and "no app Pastor One" in r


def test_lideranca_pequena_uma_linha_por_pessoa():
    r = membros_whatsapp.por_cargo(_lideres(3))
    assert r.count("\n• *Pessoa") == 3 and "app" not in r
