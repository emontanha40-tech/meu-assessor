from datetime import date, datetime

import pytest
from cryptography.fernet import Fernet
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from assessor.agentes import acompanhamento
from assessor.agentes.base import FUSO, Contexto
from assessor.agentes.coordenador import coordenar
from assessor.config import get_settings
from assessor.db import Base
from assessor.models import EstudoBiblico, Igreja, Membro, Visita

HOJE = datetime(2026, 10, 24, 10, 0, tzinfo=FUSO)


class IA:
    """1ª chamada: coordenador → acompanhamento; 2ª: pedido estruturado."""

    def __init__(self, pedido: dict):
        self.respostas = [{"intencao": "acompanhamento"}, pedido]
        self.sistemas = []

    def json_chat(self, sistema, usuario):
        self.sistemas.append(sistema)
        return self.respostas.pop(0)


@pytest.fixture(autouse=True)
def chave(monkeypatch):
    get_settings.cache_clear()
    monkeypatch.setenv("SECRET_KEY", Fernet.generate_key().decode())
    yield
    get_settings.cache_clear()


@pytest.fixture
def s():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine, expire_on_commit=False)() as sessao:
        ser, ura = Igreja(nome="Sertaneja"), Igreja(nome="Uraí")
        sessao.add_all([ser, ura])
        sessao.flush()
        sessao.add_all([
            Membro(nome="Keila Fernandes Dos Anjos", igreja_id=ura.id, classificacao="1. Frequente"),
            Membro(nome="João Pereira", igreja_id=ser.id, classificacao="5. A resgatar"),
            Membro(nome="João Souza", igreja_id=ser.id, classificacao="1. Frequente"),
            Membro(nome="Carla Secretária", igreja_id=None, e_membro=False),
        ])
        sessao.commit()
        yield sessao


def falar(s, texto, pedido):
    return coordenar(texto, IA(pedido), Contexto(s=s, agora=HOJE)).resposta


def test_prompt_traz_datas_passadas_e_limites_do_mes(s):
    ia = IA({"acao": "outro"})
    coordenar("visitei alguém", ia, Contexto(s=s, agora=HOJE))
    p = ia.sistemas[1]
    assert "quarta 14/10/2026 = 2026-10-14" in p  # 10 dias pra trás
    assert "Mês atual: 2026-10-01 a 2026-10-31. Mês passado: 2026-09-01 a 2026-09-30." in p


def test_visita_liga_ao_cadastro_e_guarda_detalhe_cifrado(s):
    r = falar(s, "visitei a Keila hoje, ela está com câncer", {
        "acao": "registrar_visita", "pessoa": "Keila", "data": "2026-10-24", "tipo": "enfermo",
        "resumo": "Visita e oração", "detalhes": "Tratamento de câncer, pediu oração pela família."})
    assert r == ("Anotado! 🙏 Enfermo a Keila Fernandes Dos Anjos (Uraí) em 24/10 — Visita e oração. "
                 "Os detalhes ficaram guardados com sigilo 🔒.")
    v = s.scalar(select(Visita))
    assert v.membro_id is not None and "câncer" not in v.detalhes_cifrados  # cifrado no banco
    assert "câncer" not in falar(s, "visitas do mês", {"acao": "visitas_periodo"})  # lista não mostra
    detalhe = falar(s, "detalhes da visita", {"acao": "detalhes_visita", "numero": v.id})
    assert "Tratamento de câncer" in detalhe


def test_tratamento_irma_seu_nao_impede_ligar_ao_cadastro(s):
    r = falar(s, "visitei a irmã Keila", {"acao": "registrar_visita", "pessoa": "irmã Keila",
                                          "resumo": "Culto no lar."})
    assert r.startswith("Anotado! 🏠 Visita a Keila Fernandes Dos Anjos (Uraí)") and "lar.." not in r
    assert s.scalar(select(Visita)).membro_id is not None


def test_relatorio_por_nome_de_comando_parecido(s):
    ia = type("IA", (), {"json_chat": lambda self, sist, u: {"intencao": "comando", "comando": "relatorio"}})()
    r = coordenar("me manda o relatório do mês", ia, Contexto(s=s, agora=HOJE)).resposta
    assert r.startswith("📊 *Relatório pastoral")


def test_aconselhamento_nunca_mostra_conteudo_no_resumo(s):
    falar(s, "aconselhei o João Pereira", {"acao": "registrar_visita", "pessoa": "João Pereira",
                                            "tipo": "aconselhamento", "resumo": "crise no casamento",
                                            "detalhes": "crise no casamento"})
    v = s.scalar(select(Visita))
    assert v.resumo == "Aconselhamento" and "casamento" not in v.resumo


def test_nome_ambiguo_e_familia_ficam_sem_vinculo(s):
    r = falar(s, "visitei o João", {"acao": "registrar_visita", "pessoa": "João", "data": "2026-10-23"})
    assert "Achei 2 pessoas" in r
    falar(s, "visitei a família Pereira", {"acao": "registrar_visita", "pessoa": "família Pereira"})
    assert [v.membro_id for v in s.scalars(select(Visita))] == [None, None]


def test_data_futura_vira_hoje(s):
    falar(s, "visitei a Keila", {"acao": "registrar_visita", "pessoa": "Keila", "data": "2026-12-01"})
    assert s.scalar(select(Visita)).data == date(2026, 10, 24)


def test_quem_esta_sem_visita(s):
    falar(s, "visitei a Keila", {"acao": "registrar_visita", "pessoa": "Keila", "data": "2026-10-20"})
    r = falar(s, "quem eu não visito há mais tempo?", {"acao": "sem_visita"})
    linhas = [l for l in r.splitlines() if l.startswith("•")]
    assert "sem visita registrada" in linhas[0] and "Keila" in linhas[-1] and "4 dias" in linhas[-1]
    assert "Carla" not in r  # não membro fica de fora
    r = falar(s, "e em Sertaneja?", {"acao": "sem_visita", "igreja": "Sertaneja"})
    assert "em Sertaneja" in r and "Keila" not in r and "A resgatar" in r
    r = falar(s, "quem eu não visito há mais tempo?", {"acao": "sem_visita", "igreja": "Sertaneja"})
    assert "em Sertaneja" not in r and "Keila" in r  # igreja que não está na mensagem é ignorada


def test_estudo_biblico_ciclo(s):
    r = falar(s, "comecei estudo com o Marcos", {"acao": "novo_estudo", "pessoa": "Marcos Lima",
                                                  "serie": "Está Escrito", "total": 28, "igreja": "Uraí"})
    assert r == "Anotado! 📖 Estudo bíblico com Marcos Lima, série Está Escrito (28 lições)."
    assert falar(s, "o Marcos está na lição 5", {"acao": "atualizar_estudo", "pessoa": "Marcos", "licao": 5}) == \
        "Anotado! 📖 Marcos Lima: lição 5 de 28."
    assert "• Marcos Lima — lição 5/28 · Está Escrito" in falar(s, "meus estudos", {"acao": "estudos"})
    r = falar(s, "o Marcos vai ser batizado", {"acao": "atualizar_estudo", "pessoa": "Marcos", "status": "batismo"})
    assert "vai ser batizado(a)" in r
    assert "1 para batismo" in coordenar("meus estudos", None, Contexto(s=s, agora=HOJE)).resposta  # atalho


def test_estudo_inexistente(s):
    assert "Não achei esse estudo" in falar(s, "o Zé está na lição 3", {"acao": "atualizar_estudo", "pessoa": "Zé"})


def test_relatorio_do_mes(s):
    falar(s, "visitei a Keila", {"acao": "registrar_visita", "pessoa": "Keila", "data": "2026-10-20"})
    falar(s, "visitei o João Pereira", {"acao": "registrar_visita", "pessoa": "João Pereira", "tipo": "enfermo",
                                         "data": "2026-10-21"})
    s.add(EstudoBiblico(interessado="Marcos", serie="", inicio=date(2026, 10, 2), atualizado_em=date(2026, 10, 2)))
    s.commit()
    r = coordenar("relatório do mês", None, Contexto(s=s, agora=HOJE)).resposta
    assert "📊 *Relatório pastoral — 01/10 a 31/10/2026*" in r
    assert "🏠 *Visitas:* 2" in r and "visita: 1" in r and "enfermo: 1" in r
    assert "1 em andamento · 1 começaram no período" in r
    assert "👥 *Membros (cadastro ACMS):* 3" in r and "Frequente: 2" in r
