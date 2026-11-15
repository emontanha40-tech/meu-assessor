
from assessor.politica_operacional import Efeito, exigir_efeito
import base64

import httpx

from assessor.canais.base import MensagemRecebida


class EvolutionCanal:
    def __init__(self, url: str, api_key: str, instancia: str):
        self.url = url.rstrip("/")
        self.instancia = instancia
        self._headers = {"apikey": api_key}

    def interpretar_webhook(self, corpo: dict) -> MensagemRecebida | None:
        if corpo.get("event") != "messages.upsert":
            return None
        d = corpo.get("data") or {}
        key = d.get("key") or {}
        m = d.get("message") or {}
        if not key.get("id"):
            return None

        texto = (m.get("conversation") or (m.get("extendedTextMessage") or {}).get("text") or "").strip()
        doc: dict = {}
        if m.get("audioMessage"):
            tipo = "audio"
        elif m.get("documentMessage") or m.get("documentWithCaptionMessage"):
            tipo = "documento"
            doc = m.get("documentMessage") or (m.get("documentWithCaptionMessage") or {}).get("message", {}).get(
                "documentMessage", {})
            texto = texto or (doc.get("caption") or "").strip()
        elif m.get("imageMessage"):  # foto (ex.: cupom fiscal): a legenda vem junto
            tipo = "imagem"
            doc = m["imageMessage"]
            texto = texto or (doc.get("caption") or "").strip()
        elif texto:
            tipo = "texto"
        else:
            tipo = "outro"

        return MensagemRecebida(wa_id=key["id"], chat_id=key.get("remoteJid", ""), tipo=tipo, texto=texto,
                                bruto={"key": key, "message": m}, nome_arquivo=doc.get("fileName") or "",
                                mimetype=doc.get("mimetype") or "")

    def enviar_texto(self, chat_id: str, texto: str) -> str:
        exigir_efeito(Efeito.WHATSAPP)
        r = httpx.post(f"{self.url}/message/sendText/{self.instancia}", headers=self._headers,
                       json={"number": chat_id, "text": texto}, timeout=30)
        r.raise_for_status()
        return (r.json().get("key") or {}).get("id", "")

    def enviar_documento(self, chat_id: str, conteudo: bytes, nome_arquivo: str, legenda: str = "",
                         mimetype: str = "application/pdf") -> str:
        """Envia um arquivo (ex.: relatório em PDF) e devolve o ID da mensagem criada."""
        exigir_efeito(Efeito.WHATSAPP)
        r = httpx.post(f"{self.url}/message/sendMedia/{self.instancia}", headers=self._headers, timeout=60,
                       json={"number": chat_id, "mediatype": "document", "mimetype": mimetype,
                             "media": base64.b64encode(conteudo).decode(), "fileName": nome_arquivo,
                             "caption": legenda})
        r.raise_for_status()
        return (r.json().get("key") or {}).get("id", "")

    def listar_contatos(self) -> list[tuple[str, str]]:
        exigir_efeito(Efeito.WHATSAPP)
        r = httpx.post(f"{self.url}/chat/findContacts/{self.instancia}", headers=self._headers, json={}, timeout=60)
        r.raise_for_status()
        # só contatos com número de telefone (os "@lid" não trazem o número)
        return [(c["remoteJid"].split("@")[0], (c.get("pushName") or "").strip()) for c in r.json()
                if str(c.get("remoteJid", "")).endswith("@s.whatsapp.net") and (c.get("pushName") or "").strip()]

    def verificar_numeros(self, numeros: list[str]) -> dict[str, str | None]:
        exigir_efeito(Efeito.WHATSAPP)
        if not numeros:
            return {}
        r = httpx.post(f"{self.url}/chat/whatsappNumbers/{self.instancia}", headers=self._headers,
                       json={"numbers": numeros}, timeout=30)
        r.raise_for_status()
        # a resposta vem na mesma ordem; o jid traz o número como está registrado (ex.: sem o 9 extra)
        return {n: (x.get("jid", "").split("@")[0] or n) if x.get("exists") else None
                for n, x in zip(numeros, r.json())}

    def baixar_midia_base64(self, msg: MensagemRecebida) -> str:
        exigir_efeito(Efeito.WHATSAPP)
        r = httpx.post(f"{self.url}/chat/getBase64FromMediaMessage/{self.instancia}", headers=self._headers,
                       json={"message": msg.bruto, "convertToMp4": False}, timeout=60)
        r.raise_for_status()
        return r.json().get("base64", "")
