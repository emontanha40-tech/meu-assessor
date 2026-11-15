import base64

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from assessor.canais.evolution import EvolutionCanal
from assessor.config import Settings
from assessor.db import Base
from assessor.models import ExecucaoAgente, Mensagem
from assessor.processamento import processar

GRUPO = "120363000000000000@g.us"


class CanalFake(EvolutionCanal):
    """Usa o parser real da Evolution; só o envio/download são falsos."""

    def __init__(self):
        super().__init__("http://x", "k", "meu-assessor")
        self.enviadas: list[tuple[str, str]] = []

    def enviar_texto(self, chat_id, texto):
        self.enviadas.append((chat_id, texto))
        return f"ENVIADA-{len(self.enviadas)}"

    def baixar_midia_base64(self, msg):
        return base64.b64encode(b"audio-bytes").decode()


class IAFake:
    def __init__(self, intencao="conversa", resposta="Olá!", transcricao="quais compromissos tenho amanhã"):
        self.intencao, self.resposta, self.transcricao = intencao, resposta, transcricao
        self.chamadas = []

    def json_chat(self, sistema, usuario):
        self.chamadas.append(usuario)
        return {"intencao": self.intencao, "resposta": self.resposta}

    def transcrever(self, audio, nome="audio.ogg"):
        return self.transcricao


@pytest.fixture
def s():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine, expire_on_commit=False)() as sessao:
        yield sessao


@pytest.fixture
def cfg():
    return Settings(grupo_id=GRUPO, database_url="sqlite://")


def evento(texto="oi", wa_id="ABC1", chat=GRUPO, message=None):
    return {"event": "messages.upsert", "instance": "meu-assessor",
            "data": {"key": {"id": wa_id, "remoteJid": chat, "fromMe": True},
                     "message": message if message is not None else {"conversation": texto}}}


def test_ignora_outras_conversas_sem_armazenar(s, cfg):
    canal = CanalFake()
    r = processar(evento(chat="5543999999999@s.whatsapp.net"), s, canal, IAFake(), cfg)
    assert r == "ignorado:outro_chat"
    assert s.scalars(select(Mensagem)).all() == []
    assert canal.enviadas == []


def test_ignora_eventos_que_nao_sao_mensagem(s, cfg):
    assert processar({"event": "connection.update", "data": {}}, s, CanalFake(), IAFake(), cfg) == "ignorado:evento"


def test_conversa_responde_com_prefixo_e_registra(s, cfg):
    canal = CanalFake()
    r = processar(evento("bom dia"), s, canal, IAFake(resposta="Bom dia, pastor!"), cfg)
    assert r == "respondido:conversa"
    assert canal.enviadas == [(GRUPO, "🤖 Bom dia, pastor!")]
    msgs = s.scalars(select(Mensagem).order_by(Mensagem.id)).all()
    assert [(m.direcao, m.wa_id) for m in msgs] == [("entrada", "ABC1"), ("saida", "ENVIADA-1")]
    ex = s.scalars(select(ExecucaoAgente)).one()
    assert ex.status == "ok" and ex.intencao == "conversa"


def test_webhook_repetido_nao_duplica(s, cfg):
    canal = CanalFake()
    processar(evento("oi", wa_id="X"), s, canal, IAFake(), cfg)
    assert processar(evento("oi", wa_id="X"), s, canal, IAFake(), cfg) == "ignorado:duplicada"
    assert len(canal.enviadas) == 1


def test_eco_da_resposta_do_robo_nao_gera_loop(s, cfg):
    canal = CanalFake()
    processar(evento("oi"), s, canal, IAFake(), cfg)
    # a Evolution devolve no webhook a própria mensagem enviada pelo robô
    eco = evento(canal.enviadas[0][1], wa_id="ENVIADA-1")
    assert processar(eco, s, canal, IAFake(), cfg) == "ignorado:robo"
    # mesmo que o texto não tivesse prefixo, o ID já gravado barra a duplicação
    assert processar(evento("qualquer", wa_id="ENVIADA-1"), s, canal, IAFake(), cfg) == "ignorado:duplicada"
    assert len(canal.enviadas) == 1


def test_so_o_prefixo_do_robo_e_ignorado(s, cfg):
    # sem o n8n, uma mensagem do usuário que comece com ✅ é uma mensagem normal
    assert processar(evento("✅ terminei o sermão", wa_id="OK1"), s, CanalFake(), IAFake(), cfg) == "respondido:conversa"
    assert processar(evento("🤖 qualquer", wa_id="OK2"), s, CanalFake(), IAFake(), cfg) == "ignorado:robo"


def test_modulo_nao_construido_nao_inventa_dados(s, cfg):
    canal = CanalFake()
    r = processar(evento("preciso emitir uma nota fiscal"), s, canal, IAFake(intencao="fiscal"), cfg)
    assert r == "respondido:fiscal"
    assert "Etapa 6" in canal.enviadas[0][1] and "não está ativo" in canal.enviadas[0][1]


def test_agenda_sem_google_conectado_orienta_a_conectar(s, cfg):
    canal = CanalFake()
    r = processar(evento("quais compromissos tenho amanhã?"), s, canal, IAFake(intencao="agenda"), cfg)
    assert r == "respondido:agenda"
    assert "conectar agenda" in canal.enviadas[0][1]


def test_comandos_locais_nao_chamam_ia(s, cfg):
    ia = IAFake()
    canal = CanalFake()
    processar(evento("status", wa_id="1"), s, canal, ia, cfg)
    processar(evento("/ajuda", wa_id="2"), s, canal, ia, cfg)
    assert ia.chamadas == []
    assert "Status do Meu Assessor" in canal.enviadas[0][1]
    assert "Agenda" in canal.enviadas[1][1]


def test_sem_chave_de_ia_avisa(s, cfg):
    canal = CanalFake()
    assert processar(evento("oi"), s, canal, None, cfg) == "respondido:sem_ia"
    assert "OPENAI_API_KEY" in canal.enviadas[0][1]


def test_audio_e_transcrito_e_roteado(s, cfg):
    canal = CanalFake()
    ia = IAFake(intencao="agenda")
    r = processar(evento(wa_id="AUD", message={"audioMessage": {"seconds": 4}}), s, canal, ia, cfg)
    assert r == "respondido:agenda"
    assert ia.chamadas == ["quais compromissos tenho amanhã"]
    entrada = s.scalars(select(Mensagem).where(Mensagem.wa_id == "AUD")).one()
    assert entrada.tipo == "audio" and entrada.texto == "quais compromissos tenho amanhã"


def test_pdf_recebido_e_guardado_e_pergunta_antes_de_ler(s, cfg, tmp_path, monkeypatch):
    from assessor.agentes import institucional
    monkeypatch.setattr(institucional, "get_settings", lambda: Settings(dados_dir=str(tmp_path)))
    canal = CanalFake()
    msg = {"documentMessage": {"fileName": "agenda-anp-2026.pdf", "mimetype": "application/pdf"}}
    assert processar(evento(wa_id="DOC", message=msg), s, canal, IAFake(), cfg) == "respondido:documento"
    assert "É o *calendário de eventos da ANP* ou o seu *itinerário pastoral*?" in canal.enviadas[0][1]
    assert len(list((tmp_path / "documentos").iterdir())) == 1


def test_documento_que_nao_e_pdf(s, cfg):
    canal = CanalFake()
    msg = {"documentMessage": {"fileName": "planilha.xlsx", "mimetype": "application/vnd.ms-excel"}}
    processar(evento(wa_id="XLS", message=msg), s, canal, IAFake(), cfg)
    assert "só leio PDF" in canal.enviadas[0][1]


def test_falha_da_ia_vira_registro_e_aviso(s, cfg):
    class IAQuebrada(IAFake):
        def json_chat(self, sistema, usuario):
            raise RuntimeError("timeout")

    canal = CanalFake()
    assert processar(evento("oi"), s, canal, IAQuebrada(), cfg) == "erro"
    ex = s.scalars(select(ExecucaoAgente)).one()
    assert ex.status == "erro" and "RuntimeError" in ex.erro
    assert canal.enviadas[0][1].startswith("🤖 ⚠️")


@pytest.mark.parametrize("resposta,restrito", [("Resumo\n🔒 SEGREDO_FICTICIO", False),
                                             ("SEGREDO_FICTICIO", True)])
def test_resposta_restrita_so_vai_ao_canal_sem_historico_ou_log(s, cfg, monkeypatch, caplog, resposta, restrito):
    from assessor import processamento
    from assessor.agentes.base import Resultado
    monkeypatch.setattr(processamento, "coordenar", lambda *a: Resultado("consulta", resposta, restrito=restrito))
    canal = CanalFake()
    assert processar(evento("consultar"), s, canal, IAFake(), cfg) == "respondido:consulta"
    assert "SEGREDO_FICTICIO" in canal.enviadas[0][1]
    saida = s.scalar(select(Mensagem).where(Mensagem.direcao == "saida"))
    assert saida.texto == "[dado restrito]"
    assert s.scalar(select(ExecucaoAgente)).saida == "[dado restrito]"
    assert "SEGREDO_FICTICIO" not in caplog.text


def test_falha_no_envio_restrito_nao_registra_conteudo_da_excecao(s, cfg, monkeypatch, caplog):
    from assessor import processamento
    from assessor.agentes.base import Resultado
    monkeypatch.setattr(processamento, "coordenar", lambda *a: Resultado("consulta", "SEGREDO_FICTICIO", restrito=True))

    class CanalFalha(CanalFake):
        def enviar_texto(self, chat_id, texto):
            if "SEGREDO_FICTICIO" in texto:
                raise RuntimeError(texto)
            return super().enviar_texto(chat_id, texto)

    assert processar(evento("consultar"), s, CanalFalha(), IAFake(), cfg) == "erro"
    ex = s.scalar(select(ExecucaoAgente))
    assert "SEGREDO_FICTICIO" not in ex.erro + ex.saida + caplog.text
