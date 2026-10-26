from datetime import date, datetime

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from assessor import agendador
from assessor.agentes.base import FUSO, Contexto
from assessor.agentes.coordenador import coordenar
from assessor.config import Settings
from assessor.db import Base
from assessor.models import EnvioAniversario, Igreja, Membro
from assessor.pastoral import aniversarios

HOJE = datetime(2026, 10, 24, 9, 0, tzinfo=FUSO)


class CanalFake:
    def __init__(self, falhar_para: str = ""):
        self.enviadas: list[tuple[str, str]] = []
        self.falhar_para = falhar_para

    def enviar_texto(self, numero, texto):
        if numero == self.falhar_para:
            raise RuntimeError("número inválido")
        self.enviadas.append((numero, texto))
        return f"W{len(self.enviadas)}"


@pytest.fixture
def s(monkeypatch):
    monkeypatch.setattr(aniversarios, "_dormir", lambda seg: None)
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine, expire_on_commit=False)() as sessao:
        igreja = Igreja(nome="Igreja Alfa")
        sessao.add(igreja)
        sessao.flush()
        for nome, nasc, cel, wa in [
            ("MARIA DA SILVA", date(1980, 10, 24), "43999990001", "https://wa.me/5543999990001"),
            ("João Souza", date(1975, 10, 24), "43999990002", ""),
            ("Pedro Sem Celular", date(1990, 10, 24), "", ""),
            ("Ana Outro Dia", date(1985, 10, 25), "43999990004", ""),
            ("Bia Bissexta", date(2000, 2, 29), "43999990005", ""),
        ]:
            sessao.add(Membro(nome=nome, igreja_id=igreja.id, data_nascimento=nasc, celular=cel, whatsapp=wa))
        sessao.commit()
        yield sessao


def ctx(s, canal=None, texto_avisos=None):
    return Contexto(s=s, agora=HOJE, canal=canal, avisar=(texto_avisos.append if texto_avisos is not None else None))


def test_proposta_lista_com_mensagem_pronta_e_nao_envia_nada(s):
    canal = CanalFake()
    r = coordenar("aniversariantes", None, ctx(s, canal)).resposta
    assert "🎂 *Aniversariantes de hoje (24/10)*" in r
    assert "*1. João Souza* (Igreja Alfa, 51 anos)" in r and "*2. MARIA DA SILVA* (Igreja Alfa, 46 anos)" in r
    assert r.count("🎉 FELIZ ANIVERSÁRIO, NOME!") == 1  # mensagem padrão aparece uma vez só
    assert "Pr. Eduardo Montanha" in r and "texto próprio" not in r
    assert "Pedro Sem Celular (Igreja Alfa, 36 anos) — sem celular" in r
    assert "Ana Outro Dia" not in r
    assert canal.enviadas == []  # só propõe


def test_enviar_um_numero_manda_so_pra_ele_sem_prefixo_do_robo(s):
    canal = CanalFake()
    coordenar("aniversariantes", None, ctx(s, canal))
    r = coordenar("enviar 2", None, ctx(s, canal)).resposta
    assert r == "Pronto! Enviei pra MARIA. 🎉"
    assert canal.enviadas == [("5543999990001", canal.enviadas[0][1])]
    texto = canal.enviadas[0][1]
    assert not texto.startswith("🤖") and texto.startswith("🎉 FELIZ ANIVERSÁRIO, MARIA!")
    assert "Salmos 90:12" in texto and texto.endswith("Igreja Adventista do Sétimo Dia")
    e = s.scalar(select(EnvioAniversario).where(EnvioAniversario.ordem == 2))
    assert e.status == "enviado" and e.wa_id == "W1"


def test_nunca_envia_duas_vezes(s):
    canal = CanalFake()
    coordenar("aniversariantes", None, ctx(s, canal))
    coordenar("enviar 2", None, ctx(s, canal))
    assert "Não achei" in coordenar("enviar 2", None, ctx(s, canal)).resposta
    coordenar("aniversariantes", None, ctx(s, canal))  # repropor não recria
    assert len(s.scalars(select(EnvioAniversario)).all()) == 2
    assert len(canal.enviadas) == 1


def test_enviar_todos_com_numero_montado_do_celular(s):
    canal, avisos = CanalFake(), []
    coordenar("aniversariantes", None, ctx(s, canal))
    r = coordenar("enviar todos", None, ctx(s, canal, avisos)).resposta
    assert "Enviando 2 felicitações" in avisos[0]
    assert {n for n, _ in canal.enviadas} == {"5543999990001", "5543999990002"}
    assert "João" in r and "MARIA" in r


def test_pular_e_mudar(s):
    canal = CanalFake()
    coordenar("aniversariantes", None, ctx(s, canal))
    assert "não vou enviar pra João" in coordenar("pular 1", None, ctx(s, canal)).resposta
    r = coordenar("Mudar 2: Parabéns, Maria! Deus te abençoe. Pr. Eduardo", None, ctx(s, canal)).resposta
    assert "Parabéns, Maria! Deus te abençoe. Pr. Eduardo" in r  # mantém maiúsculas do texto
    coordenar("enviar todos", None, ctx(s, canal))
    assert canal.enviadas == [("5543999990001", "Parabéns, Maria! Deus te abençoe. Pr. Eduardo")]
    lista = coordenar("aniversariantes", None, ctx(s, canal)).resposta
    assert "✅ enviado" in lista and "⏭️ pulado" in lista and "Nada é enviado" not in lista


def test_texto_trocado_aparece_na_lista(s):
    canal = CanalFake()
    coordenar("aniversariantes", None, ctx(s, canal))
    coordenar("mudar 1: Parabéns, João!", None, ctx(s, canal))
    lista = coordenar("aniversariantes", None, ctx(s, canal)).resposta
    assert "✏️ texto próprio: Parabéns, João!" in lista


def test_falha_num_envio_nao_impede_os_outros(s):
    canal = CanalFake(falhar_para="5543999990002")
    coordenar("aniversariantes", None, ctx(s, canal))
    r = coordenar("enviar todos", None, ctx(s, canal)).resposta
    assert "Enviei pra MARIA" in r and "Não consegui enviar pra João" in r
    assert s.scalar(select(EnvioAniversario).where(EnvioAniversario.ordem == 1)).status == "erro"


class CanalVerificador(CanalFake):
    """WhatsApp que conhece só alguns números; registra a Maria sem o 9 extra."""

    def __init__(self, existentes: dict[str, str], quebrar_checagem=False):
        super().__init__()
        self.existentes = existentes
        self.quebrar_checagem = quebrar_checagem

    def verificar_numeros(self, numeros):
        if self.quebrar_checagem:
            raise RuntimeError("evolution fora")
        return {n: self.existentes.get(n) for n in numeros}


def test_quem_nao_tem_whatsapp_vira_ligue_na_lista(s):
    canal = CanalVerificador({"5543999990001": "554399990001"})  # só a Maria tem WhatsApp
    r = coordenar("aniversariantes", None, ctx(s, canal)).resposta
    assert "*1. MARIA DA SILVA*" in r
    assert "João Souza (Igreja Alfa, 51 anos) — o número do cadastro não tem WhatsApp" in r
    assert len(s.scalars(select(EnvioAniversario)).all()) == 1


def test_envio_usa_numero_como_o_whatsapp_registra(s):
    canal = CanalVerificador({"5543999990001": "554399990001", "5543999990002": "5543999990002"})
    coordenar("aniversariantes", None, ctx(s, canal))
    coordenar("enviar todos", None, ctx(s, canal))
    assert {n for n, _ in canal.enviadas} == {"554399990001", "5543999990002"}


def test_numero_que_perdeu_o_whatsapp_depois_da_lista_explica_o_motivo(s):
    canal = CanalFake()  # lista montada sem checagem
    coordenar("aniversariantes", None, ctx(s, canal))
    verificador = CanalVerificador({"5543999990001": "554399990001"})
    r = coordenar("enviar todos", None, ctx(s, verificador)).resposta
    assert "Enviei pra MARIA" in r and "João: o número do cadastro não tem WhatsApp" in r
    lista = coordenar("aniversariantes", None, ctx(s, verificador)).resposta
    assert "número sem WhatsApp: ligue" in lista


def test_checagem_fora_do_ar_nao_trava(s):
    canal = CanalVerificador({}, quebrar_checagem=True)
    r = coordenar("aniversariantes", None, ctx(s, canal)).resposta
    assert "*1. João Souza*" in r and "*2. MARIA DA SILVA*" in r


def test_semana_so_lista(s):
    canal = CanalFake()
    r = coordenar("aniversariantes da semana", None, ctx(s, canal)).resposta
    assert "• hoje: João Souza" in r and "• amanhã: Ana Outro Dia (Igreja Alfa, faz 41)" in r
    assert canal.enviadas == [] and s.scalars(select(EnvioAniversario)).all() == []


def test_29_de_fevereiro_em_ano_nao_bissexto(s):
    nomes = [m.nome for m in aniversarios.aniversariantes(s, date(2027, 2, 28))]
    assert nomes == ["Bia Bissexta"]
    assert aniversarios.aniversariantes(s, date(2028, 2, 28)) == []
    assert aniversarios._idade(s.scalar(select(Membro).where(Membro.nome == "Bia Bissexta")), date(2027, 2, 28)) == 27


def test_proposta_da_manha_vai_so_pro_grupo_uma_vez(s, monkeypatch):
    grupo = []
    monkeypatch.setattr(agendador, "get_settings", lambda: Settings(grupo_id="g"))
    monkeypatch.setattr("assessor.processamento.enviar", lambda sess, canal, chat, texto: grupo.append((chat, texto)))

    class Fabrica:
        def __call__(self):
            return self

        def __enter__(self):
            return s

        def __exit__(self, *a):
            return False

    canal = CanalFake()
    assert agendador.propor_aniversarios(Fabrica(), canal, HOJE) == "proposto"
    assert grupo[0][0] == "g" and "Aniversariantes de hoje" in grupo[0][1]
    assert agendador.propor_aniversarios(Fabrica(), canal, HOJE) == "pulado:ja_proposto"
    assert canal.enviadas == []  # nada aos aniversariantes


def test_dados_da_lista_e_da_semana_para_o_aplicativo(s):
    import json
    canal = CanalVerificador({"5543999990001": "554399990001"})  # só a Maria tem WhatsApp
    texto_da_manha = aniversarios.propor(s, HOJE.date(), canal)
    d = aniversarios.dados_lista_do_dia(s, HOJE.date())  # o aplicativo recalcula quem ficou de fora
    json.dumps(d)
    assert [(p["ordem"], p["nome"], p["status"]) for p in d["propostas"]] == [(1, "MARIA DA SILVA", "proposto")]
    assert [p["nome"] for p in d["sem_celular"]] == ["Pedro Sem Celular"]
    assert [p["nome"] for p in d["sem_whatsapp"]] == ["João Souza"] and d["pendentes"] == 1
    assert aniversarios.aniversarios_whatsapp.lista_do_dia(d) == texto_da_manha  # mesma lista nos dois canais
    sem = aniversarios.dados_semana(s, HOJE.date())
    assert [(a["data"], a["nome"], a["idade"]) for a in sem["aniversariantes"]][:2] == [
        ("2026-10-24", "João Souza", 51), ("2026-10-24", "MARIA DA SILVA", 46)]


class CanalComContatos(CanalVerificador):
    """WhatsApp do pastor com contatos salvos: a Maria está com OUTRO número; o João, com o mesmo do cadastro."""

    def __init__(self):
        super().__init__({"5543999990001": "5543999990001", "5543999990002": "5543999990002",
                          "5543988887777": "5543988887777"})

    def listar_contatos(self):
        return [("5543988887777", "Maria da Silva"), ("554399990002", "João Souza"), ("5543911112222", "Mariana Lopes")]


def test_numero_diferente_do_contato_do_pastor_pede_escolha(s):
    canal = CanalComContatos()
    r = aniversarios.propor(s, HOJE.date(), canal)
    assert "*1. João Souza*" in r  # contato com o mesmo número: segue normal
    assert "O número do cadastro do ACMS é diferente do seu contato. Qual usar?" in r
    assert 'a) seu contato "Maria da Silva" — (43) 98888-7777 (recomendado)' in r
    assert "b) número do cadastro do ACMS — (43) 99999-0001" in r
    maria = s.scalar(select(EnvioAniversario).where(EnvioAniversario.status == "escolher"))
    assert maria.ordem == 2
    assert "Não achei esses números" in aniversarios.enviar(s, canal, HOJE.date(), "enviar 2")  # sem escolher, nada sai
    assert canal.enviadas == []
    assert "liguei MARIA ao seu contato" in aniversarios.usar(s, HOJE.date(), 2, "a")
    aniversarios.enviar(s, canal, HOJE.date(), "enviar 2")
    assert canal.enviadas[0][0] == "5543988887777"  # foi para o contato do pastor
    m = s.get(Membro, maria.membro_id)
    assert (m.wa_destino, m.wa_fonte) == ("5543988887777", "escolhido")


def test_escolha_do_cadastro_fica_guardada_e_nao_pergunta_de_novo(s):
    from datetime import timedelta
    canal = CanalComContatos()
    aniversarios.propor(s, HOJE.date(), canal)
    assert "fica com o número do cadastro do ACMS" in aniversarios.usar(s, HOJE.date(), 2, "b")
    m = s.scalar(select(Membro).where(Membro.nome == "MARIA DA SILVA"))
    assert (m.wa_destino, m.wa_fonte) == ("5543999990001", "escolhido")
    ano_que_vem = HOJE.date() + timedelta(days=365)
    r = aniversarios.propor(s, ano_que_vem, canal)
    assert "diferente do seu contato" not in r  # a escolha do pastor vale para os próximos anos


def test_felicitacao_enviada_ao_numero_errado_volta_para_escolher(s):
    canal = CanalComContatos()
    sem_contatos = CanalVerificador(canal.existentes)  # como era antes da regra nova
    aniversarios.propor(s, HOJE.date(), sem_contatos)
    aniversarios.enviar(s, sem_contatos, HOJE.date(), "enviar 2")
    assert sem_contatos.enviadas[0][0] == "5543999990001"  # foi para o número do cadastro
    r = aniversarios.reabrir_por_numero_errado(s, canal, HOJE.date(), 2)
    assert 'a) seu contato "Maria da Silva"' in r
    e = s.scalar(select(EnvioAniversario).where(EnvioAniversario.ordem == 2))
    assert e.status == "escolher" and "final 0001" in e.erro
    aniversarios.usar(s, HOJE.date(), 2, "a")
    aniversarios.enviar(s, canal, HOJE.date(), "enviar 2")
    assert canal.enviadas[-1][0] == "5543988887777"
