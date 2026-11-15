"""Chamadores reais, SQLite em memória, sem serviço escutando; rede bloqueada no roteiro."""
import asyncio
import os
import unittest
import tempfile
from pathlib import Path
from unittest.mock import Mock, MagicMock, patch

from assessor.config import Settings, get_settings
from assessor.politica_operacional import Efeito, OperacaoNaoAutorizada
from assessor import main, processamento, agendador, automacoes
from assessor.canais.evolution import EvolutionCanal
from assessor.google import oauth
from assessor.google.calendar import GoogleCalendar
from assessor.google.sheets import GoogleSheets
from assessor.microsoft import oauth as ms_oauth
from assessor.ia.provedor import OpenAIProvedor
from assessor.ia import cerebro

FLAGS = ("AGENDADOR_HABILITADO", "WHATSAPP_HABILITADO", "OAUTH_HABILITADO",
         "IA_HABILITADA", "INTEGRACOES_EXTERNAS_HABILITADAS", "ROTINAS_AUTOMATICAS_HABILITADAS")


class IntegracaoTest(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {"MODO_OPERACIONAL": "homologacao", **{f: "false" for f in FLAGS}})
        self.env.start()
        get_settings.cache_clear()

    def tearDown(self):
        get_settings.cache_clear()
        self.env.stop()

    def test_settings_padrao_e_contradicao(self):
        self.assertEqual(get_settings().politica_operacional().permissoes, frozenset())
        with self.assertRaises(ValueError):
            Settings(agendador_habilitado=True)

    def test_lifespan_nao_cria_scheduler(self):
        async def verificar():
            async with main.lifespan(main.app):
                pass
        with patch.object(main.agendador, "iniciar") as iniciar:
            asyncio.run(verificar())
            iniciar.assert_not_called()

    def test_canais_e_ia_bloqueados_antes_do_http(self):
        canal = EvolutionCanal("http://exemplo.invalid", "FICTICIO", "ficticia")
        ia = OpenAIProvedor("FICTICIO", "modelo-ficticio")
        chamadas = [lambda: canal.enviar_texto("ficticio", "ficticio"),
            lambda: canal.enviar_documento("ficticio", b"ficticio", "ficticio.pdf"),
            lambda: canal.listar_contatos(), lambda: canal.verificar_numeros(["ficticio"]),
            lambda: canal.baixar_midia_base64(None), lambda: ia.json_chat("ficticio", "ficticio"),
            lambda: ia.json_chat_preciso("ficticio", "ficticio"),
            lambda: ia.json_chat_imagens("ficticio", "ficticio", []), lambda: ia.transcrever(b"ficticio"),
            lambda: cerebro._cliente("FICTICIO")]
        with patch("httpx.post") as http, patch.object(cerebro.anthropic, "Anthropic") as sdk:
            for chamada in chamadas:
                with self.assertRaises(OperacaoNaoAutorizada): chamada()
            http.assert_not_called(); sdk.assert_not_called()

    def test_google_nao_busca_token(self):
        token = Mock(side_effect=AssertionError("token não deve ser acessado"))
        with patch("httpx.request") as http:
            for cliente in (GoogleCalendar(token), GoogleSheets(token)):
                with self.assertRaises(OperacaoNaoAutorizada): cliente._req("GET", "/ficticio")
            token.assert_not_called(); http.assert_not_called()

    def test_oauth_nao_le_credencial_banco_ou_http(self):
        with patch("pathlib.Path.read_text") as arquivo, patch("httpx.post") as http:
            for chamada in (lambda: oauth.cliente(), lambda: oauth.access_token(None),
                            lambda: oauth.trocar_codigo("ficticio", "ficticio"),
                            lambda: ms_oauth.url_autorizacao("ficticio", "ficticio"),
                            lambda: ms_oauth.access_token(None),
                            lambda: ms_oauth.trocar_codigo("ficticio", "ficticio")):
                with self.assertRaises(OperacaoNaoAutorizada): chamada()
            arquivo.assert_not_called(); http.assert_not_called()

    def test_processamento_e_rotinas_nao_usam_banco(self):
        sessao = Mock(side_effect=AssertionError("banco não deve ser acessado"))
        cfg = get_settings()
        chamadas = [lambda: processamento.enviar(None, None, "ficticio", "ficticio"),
            lambda: processamento.processar({}, None, None, None, cfg),
            lambda: agendador.iniciar(sessao, None, None),
            lambda: agendador.rodar_manha(sessao, {}),
            lambda: automacoes.executar(sessao, "ficticia", lambda: None),
            lambda: main.google_conectar(sessao), lambda: main.microsoft_conectar(sessao),
            lambda: main._pos_conexao(sessao, None, cfg)]
        for chamada in chamadas:
            with self.assertRaises(OperacaoNaoAutorizada): chamada()
        sessao.assert_not_called()

    def test_webhook_e_oauth_recusados_antes_de_dependencias(self):
        from fastapi.testclient import TestClient
        # Transporte ASGI em memória: não inicia Uvicorn, sockets ou lifespan.
        with patch.object(main, "SessionLocal") as banco:
            cliente = TestClient(main.app)
            for metodo, rota in (("post", "/webhook/evolution"), ("get", "/google/conectar"),
                                  ("get", "/microsoft/conectar"), ("get", "/?code=FICTICIO")):
                r = getattr(cliente, metodo)(rota)
                self.assertEqual(r.status_code, 503)
                self.assertNotIn("FICTICIO", r.text)
            banco.assert_not_called()
            cliente.close()

    def test_producao_explicita_preserva_adaptador(self):
        with patch.dict(os.environ, {"MODO_OPERACIONAL": "producao", "WHATSAPP_HABILITADO": "true"}):
            get_settings.cache_clear()
            with patch("httpx.post") as http:
                http.return_value.json.return_value = {"key": {"id": "id-ficticio"}}
                canal = EvolutionCanal("http://exemplo.invalid", "FICTICIO", "ficticia")
                self.assertEqual(canal.enviar_texto("ficticio", "ficticio"), "id-ficticio")
                http.assert_called_once()
            with self.assertRaises(OperacaoNaoAutorizada):
                main.exigir_efeito(Efeito.IA)

    def test_checagem_local_reconhece_conjunto_sem_alegar_restauracao(self):
        with patch.dict(os.environ, {"MODO_OPERACIONAL": "producao", "ROTINAS_AUTOMATICAS_HABILITADAS": "true"}):
            get_settings.cache_clear()
            with tempfile.TemporaryDirectory(prefix="ma-copia-ficticia-") as tmp:
                conjunto = Path(tmp) / "conjunto.ficticio"
                conjunto.mkdir()
                for banco in ("assessor", "evolution", "n8n"):
                    (conjunto / f"{banco}.dump").write_bytes(b"DUMP-FICTICIO")
                (conjunto / "CONCLUIDO").write_text("assessor evolution n8n\n")
                sessao = MagicMock()
                sessao.__enter__.return_value.scalar.return_value = None
                resultado = agendador.conferir_copia_banco(lambda: sessao, forcar=True, pasta=tmp)
                self.assertIn("restauração não verificada", resultado)
