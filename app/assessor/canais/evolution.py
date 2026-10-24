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
        elif texto:
            tipo = "texto"
        else:
            tipo = "outro"

        return MensagemRecebida(wa_id=key["id"], chat_id=key.get("remoteJid", ""), tipo=tipo, texto=texto,
                                bruto={"key": key, "message": m}, nome_arquivo=doc.get("fileName") or "",
                                mimetype=doc.get("mimetype") or "")

    def enviar_texto(self, chat_id: str, texto: str) -> str:
        r = httpx.post(f"{self.url}/message/sendText/{self.instancia}", headers=self._headers,
                       json={"number": chat_id, "text": texto}, timeout=30)
        r.raise_for_status()
        return (r.json().get("key") or {}).get("id", "")

    def baixar_midia_base64(self, msg: MensagemRecebida) -> str:
        r = httpx.post(f"{self.url}/chat/getBase64FromMediaMessage/{self.instancia}", headers=self._headers,
                       json={"message": msg.bruto, "convertToMp4": False}, timeout=60)
        r.raise_for_status()
        return r.json().get("base64", "")
