from assessor.canais.evolution import EvolutionCanal
from assessor.main import deve_repassar_n8n

GRUPO = "120363000000000000@g.us"
canal = EvolutionCanal("http://x", "k", "meu-assessor")


def evento(texto, chat=GRUPO):
    return {"event": "messages.upsert", "data": {"key": {"id": "1", "remoteJid": chat}, "message": {"conversation": texto}}}


def test_repassa_mensagem_do_grupo():
    assert deve_repassar_n8n(evento("vendi um bolo por 30"), canal, GRUPO)


def test_nao_repassa_outras_conversas():
    assert not deve_repassar_n8n(evento("conversa particular", chat="5543999999999@s.whatsapp.net"), canal, GRUPO)


def test_nao_repassa_resposta_do_robo_nem_outros_eventos():
    assert not deve_repassar_n8n(evento("🤖 Pronto"), canal, GRUPO)
    assert not deve_repassar_n8n({"event": "connection.update", "data": {}}, canal, GRUPO)


def test_sem_grupo_configurado_nao_repassa_nada():
    assert not deve_repassar_n8n(evento("oi"), canal, "")
