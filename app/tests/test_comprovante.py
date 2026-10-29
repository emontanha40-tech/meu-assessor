"""Gasto por foto de cupom ou comprovante (pedido do pastor, 29/10/2026): lê, mostra e só anota no "sim"."""
import base64
import io
from datetime import date, datetime, timedelta
from itertools import count
from decimal import Decimal

import pytest
from PIL import Image
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from assessor.agentes import comprovante, institucional
from assessor.agentes.base import FUSO, Contexto
from assessor.agentes.coordenador import coordenar
from assessor.config import Settings
from assessor.db import Base
from assessor.models import Registro
from assessor.processamento import processar
from assessor.canais.base import MensagemRecebida
from tests.test_anp import CanalPDF, pdf_simples
from tests.test_processamento import GRUPO, CanalFake

AGORA = datetime.now(FUSO)  # o mesmo relógio do processamento (a confirmação vale 30 minutos)
ONTEM = AGORA.date() - timedelta(days=1)
CUPOM = {"e_comprovante": True, "valor": "87,40", "estabelecimento": "Supermercado Bom Preço", "data": ONTEM.isoformat(),
         "categoria": "alimentação", "descricao": "mercado", "forma_pagamento": "débito", "confianca": "alta",
         "duvida": ""}


def foto(cor=(255, 255, 255)) -> bytes:
    saida = io.BytesIO()
    Image.new("RGB", (60, 90), cor).save(saida, "PNG")  # PNG de propósito: o assessor converte para JPEG
    return saida.getvalue()


_ids = count(1)


class CanalFoto(CanalFake):
    def __init__(self, conteudo: bytes):
        super().__init__()
        self.conteudo = conteudo

    def enviar_texto(self, chat_id, texto):
        self.enviadas.append((chat_id, texto))
        return f"ENVIADA-FOTO-{next(_ids)}"  # único entre canais (cada foto usa um canal novo)

    def baixar_midia_base64(self, msg):
        return base64.b64encode(self.conteudo).decode()


class IALeitora:
    """Lê a "foto" devolvendo o JSON programado; guarda o que recebeu."""

    def __init__(self, leitura: dict):
        self.leitura = leitura
        self.chamadas: list[tuple[str, str, list[bytes]]] = []

    def json_chat_imagens(self, sistema, texto, imagens):
        self.chamadas.append((sistema, texto, imagens))
        return dict(self.leitura)

    def json_chat(self, sistema, usuario):
        return {"intencao": "conversa", "resposta": "Olá!"}


@pytest.fixture
def s():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine, expire_on_commit=False)() as sessao:
        yield sessao


@pytest.fixture(autouse=True)
def dados(tmp_path, monkeypatch):
    cfg = Settings(dados_dir=str(tmp_path), grupo_id=GRUPO, database_url="sqlite://")
    for modulo in (comprovante, institucional):
        monkeypatch.setattr(modulo, "get_settings", lambda: cfg)
    return tmp_path


def evento_foto(legenda="", wa_id="FOTO1"):
    return {"event": "messages.upsert", "instance": "meu-assessor",
            "data": {"key": {"id": wa_id, "remoteJid": GRUPO, "fromMe": True},
                     "message": {"imageMessage": {"mimetype": "image/jpeg", "caption": legenda}}}}


def mandar_foto(s, ia, conteudo=None, legenda="", wa_id="FOTO1"):
    canal = CanalFoto(conteudo or foto())
    cfg = Settings(grupo_id=GRUPO, database_url="sqlite://")
    assert processar(evento_foto(legenda, wa_id), s, canal, ia, cfg).startswith("respondido")
    return canal.enviadas[-1][1]


def enviar_pdf(s, conteudo: bytes, nome: str):
    msg = MensagemRecebida(wa_id="d", chat_id=GRUPO, tipo="documento", nome_arquivo=nome, mimetype="application/pdf")
    return institucional.receber_documento(s, CanalPDF(conteudo), msg, AGORA)


def ctx(s, ia=None):
    return Contexto(s=s, agora=AGORA, ia=ia)


# ---------------- foto no grupo ----------------

def test_foto_de_cupom_mostra_o_que_leu_e_so_anota_no_sim(s, dados):
    ia = IALeitora(CUPOM)
    resposta = mandar_foto(s, ia, legenda="compras da semana")
    assert "🧾 *Li o comprovante*" in resposta and "R$ 87,40" in resposta
    assert "Supermercado Bom Preço" in resposta and f"{ONTEM:%d/%m/%Y}" in resposta and "alimentação" in resposta
    assert "Responda *sim* ou *não*" in resposta
    assert s.scalar(select(Registro)) is None  # nada anotado antes do sim
    sistema, texto, imagens = ia.chamadas[0]
    assert "compras da semana" in texto and imagens[0][:2] == b"\xff\xd8"  # foi como JPEG
    assert len(list((dados / "comprovantes").iterdir())) == 1  # a foto fica só no PC

    r = coordenar("sim", None, ctx(s)).resposta
    assert f"Anotado! 💸 Gasto: mercado — R$ 87,40 (alimentação), em {ONTEM:%d/%m}." in r
    reg = s.scalar(select(Registro))
    assert (reg.tipo, reg.valor, reg.categoria, reg.data, reg.origem) == (
        "gasto", Decimal("87.40"), "alimentação", ONTEM, "imagem")
    assert "Supermercado Bom Preço" in reg.transcricao_original and "débito" in reg.transcricao_original


def test_o_mesmo_comprovante_nao_vira_dois_gastos(s):
    ia = IALeitora(CUPOM)
    mandar_foto(s, ia)
    coordenar("sim", None, ctx(s))
    resposta = mandar_foto(s, ia, wa_id="FOTO2")  # a mesma foto de novo
    assert f"já anotei em {ONTEM:%d/%m/%Y}" in resposta and "Não vou anotar de novo" in resposta
    assert len(ia.chamadas) == 1  # nem gasta IA lendo de novo
    assert len(list(s.scalars(select(Registro)))) == 1


def test_nao_cancela_e_nada_e_anotado(s):
    mandar_foto(s, IALeitora(CUPOM))
    coordenar("não", None, ctx(s))
    assert s.scalar(select(Registro)) is None


def test_foto_que_nao_e_comprovante(s):
    resposta = mandar_foto(s, IALeitora({"e_comprovante": False}))
    assert "não parece um cupom ou comprovante" in resposta
    assert s.scalar(select(Registro)) is None


def test_sem_valor_legivel_pede_escrito_e_nao_inventa(s):
    resposta = mandar_foto(s, IALeitora({**CUPOM, "valor": 0}))
    assert "não consegui ler o valor total" in resposta and "gastei 87,40 de mercado" in resposta


def test_leitura_incerta_avisa_e_data_impossivel_vira_hoje(s):
    resposta = mandar_foto(s, IALeitora({**CUPOM, "data": "2031-01-01", "confianca": "baixa",
                                         "duvida": "foto tremida"}))
    assert "⚠️ Leitura incerta: foto tremida" in resposta
    assert f"{AGORA:%d/%m/%Y}" in resposta  # data no futuro não vale: fica o dia de hoje


def test_categoria_fora_da_lista_vira_outros(s):
    mandar_foto(s, IALeitora({**CUPOM, "categoria": "coisas"}))
    coordenar("sim", None, ctx(s))
    assert s.scalar(select(Registro)).categoria == "outros"


def test_ia_nunca_e_pedida_a_ler_dados_sensiveis():
    assert "NUNCA escreva CPF, CNPJ, número de cartão, chave Pix" in comprovante.PROMPT


# ---------------- PDF de comprovante ----------------

def test_pdf_respondido_como_comprovante_vira_gasto_com_confirmacao(s):
    assert "Ou um *comprovante de gasto*?" in enviar_pdf(s, pdf_simples(["NOTA FISCAL"]), "nota.pdf").resposta
    ia = IALeitora({**CUPOM, "valor": 150, "descricao": "farmácia", "categoria": "saúde", "estabelecimento": ""})
    r = coordenar("é um comprovante", None, ctx(s, ia)).resposta
    assert "🧾 *Li o comprovante*" in r and "R$ 150,00" in r and "Onde:" not in r
    assert ia.chamadas[0][2][0][:2] == b"\xff\xd8"  # a página do PDF foi como imagem
    assert "Anotado!" in coordenar("sim", None, ctx(s)).resposta
    assert s.scalar(select(Registro)).categoria == "saúde"


@pytest.mark.parametrize("frase,tipo", [("é um cupom", "comprovante"), ("nota fiscal", "comprovante"),
                                        ("comprovante do pix", "comprovante"), ("meu itinerário", "itinerario"),
                                        ("agenda da associação", "anp")])
def test_tipo_do_pdf_pela_resposta(frase, tipo):
    assert institucional.tipo_da_resposta(frase) == tipo


def test_whatsapp_reconhece_foto_com_legenda():
    m = CanalFake().interpretar_webhook(evento_foto("gasolina"))
    assert (m.tipo, m.texto, m.mimetype) == ("imagem", "gasolina", "image/jpeg")
