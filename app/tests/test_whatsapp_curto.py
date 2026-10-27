"""WhatsApp curto (etapa H1, regra do pastor de 26/10/2026): períodos longos e listas grandes viram resumo;
o detalhe fica no app."""
from datetime import date, datetime, timedelta

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from assessor.agenda import agenda_whatsapp
from assessor.agentes import membros, membros_whatsapp
from assessor.db import Base
from assessor.models import Igreja, Lider, Membro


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


@pytest.fixture
def s():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine, expire_on_commit=False)() as sessao:
        grupo = Igreja(nome="Nova Fátima", tipo="grupo")
        igreja = Igreja(nome="Sertaneja", tipo="igreja")
        sessao.add_all([grupo, igreja])
        sessao.flush()
        cargos = [  # (igreja, nome, cargo no ACMS, departamento no ACMS)
            (grupo, "Rogério", "Diretor(a)", "Ancionato/Diretoria"), (grupo, "Rogério", "Diretor", "Ministério da Família"),
            (grupo, "Ana", "Diretor", "CHILDREN'S MINISTRIES"), (grupo, "Camila", "Secretário(a)", "Secretaria"),
            (grupo, "Iracilda", "DISTRICT SECRETARY, COORDINATING", "Secretaria"),
            (grupo, "Iracilda", "DISTRICT SECRETARY, EDITING", "Secretaria"),
            (grupo, "Neusa", "Diretor", "WOMEN'S MINISTRIES"), (grupo, "Valdecir", "Tesoureiro(a)", "Tesouraria"),
            (igreja, "Paulo", "Diretor(a)", "Ancionato/Diretoria"), (igreja, "Marta", "Tesoureiro(a)", "Tesouraria")]
        pessoas = {}
        for ig, nome, cargo, dep in cargos:
            if nome not in pessoas:
                pessoas[nome] = Membro(nome=f"{nome} Teste", igreja_id=ig.id, e_membro=True)
                sessao.add(pessoas[nome])
                sessao.flush()
            sessao.add(Lider(membro_id=pessoas[nome].id, nome=nome, igreja_id=ig.id, cargo=cargo, departamento=dep))
        sessao.commit()
        yield sessao


def _todos(s, nome):
    ig = s.query(Igreja).filter_by(nome=nome).one()
    return membros.dados_por_cargo(s, [], [], ig.id, todos=True)


def test_lideranca_por_departamento_traduzida_e_sem_repetir(s):
    r = membros_whatsapp.por_cargo(_todos(s, "Nova Fátima"))
    assert r.startswith("*Líderes e oficiais — Nova Fátima* (6 pessoas)")
    assert "*Diretoria do grupo*\n• Rogério Teste — Diretor(a)" in r  # grupo: dirigido por diretor (certo)
    assert "*Ministério da Família*\n• Rogério Teste — Diretor(a)" in r  # cada cargo no seu departamento
    assert "*Ministério da Criança*" in r and "*Ministério da Mulher*" in r and "MINISTRIES" not in r
    assert "• Iracilda Teste — Secretário(a) distrital (coordenação), Secretário(a) distrital (edição)" in r
    assert "DISTRICT" not in r and r.count("Iracilda") == 1
    assert r.index("*Diretoria do grupo*") < r.index("*Secretaria*") < r.index("*Tesouraria*") < r.index("*Ministério")


def test_avisos_do_acms_respeitam_grupo_e_igreja(s):
    grupo = _todos(s, "Nova Fátima")
    assert not any("Ancionato" in a for a in grupo["avisos"])  # no grupo, Diretor(a) é o cargo certo
    # grupo não elege diáconos/diaconisas (Manual 2025, cap. 5, p. 42): só cobra o essencial do grupo
    assert any("não há no ACMS diretor(a) da Escola Sabatina" in a for a in grupo["avisos"])
    assert not any("diácono" in a or "diaconisa" in a for a in grupo["avisos"])
    assert any("departamentos da lista oficial sem líder no ACMS: Mordomia Cristã" in a for a in grupo["avisos"])
    igreja = _todos(s, "Sertaneja")
    assert any("Paulo Teste está no Ancionato como \"Diretor(a)\"" in a for a in igreja["avisos"])
    r = membros_whatsapp.por_cargo(igreja)
    assert "*Ancionato/Diretoria*\n• Paulo Teste — Diretor(a)" in r and "⚠️ *Para corrigir no ACMS:*" in r


def test_lideranca_grande_vira_linha_por_departamento(s, monkeypatch):
    monkeypatch.setattr(membros_whatsapp, "MAX_CARGOS_DETALHE", 3)
    r = membros_whatsapp.por_cargo(_todos(s, "Nova Fátima"))
    assert "*Diretoria do grupo*\n• Rogério Teste — Diretor(a)" in r and "no app Pastor One" in r
    assert "(43)" not in r  # contatos completos ficam no app


def test_lideranca_categorizada_e_sem_nada_grudado(s, monkeypatch):
    """Pedido do pastor (27/10/2026): por área, um nome por linha, linha em branco entre os blocos."""
    monkeypatch.setattr(membros_whatsapp, "MAX_CARGOS_DETALHE", 3)
    r = membros_whatsapp.por_cargo(_todos(s, "Nova Fátima"))
    assert r.index("⛪ *LIDERANÇA DA IGREJA*") < r.index("🧒 *CRIANÇAS E JOVENS*") < r.index("🙌 *MINISTÉRIOS*")
    assert "• Ministério da Criança — Ana Teste" in r  # departamento de uma pessoa só: uma linha
    assert "*Secretaria* (2)\n• Camila Teste — Secretário(a)\n• Iracilda Teste — " in r  # um nome por linha
    assert "\n\n*Tesouraria*" in r  # linha em branco entre os blocos
    assert "• Departamentos da lista oficial sem líder:\n   – " in r  # avisos um por linha
    assert not any(l.count(", ") >= 3 for l in r.splitlines())  # nada de listas com vírgulas
