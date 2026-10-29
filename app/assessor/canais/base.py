"""Interface de canal de mensagens.

A Evolution (Baileys) é a implementação atual. Para migrar para a WhatsApp
Business Platform oficial basta criar outra classe com a mesma interface.
"""
from dataclasses import dataclass, field
from typing import Protocol


@dataclass
class MensagemRecebida:
    wa_id: str
    chat_id: str
    tipo: str  # texto | audio | documento | imagem | outro
    texto: str = ""
    bruto: dict = field(default_factory=dict)  # key + message originais, para baixar mídia
    nome_arquivo: str = ""
    mimetype: str = ""


class Canal(Protocol):
    def interpretar_webhook(self, corpo: dict) -> MensagemRecebida | None: ...

    def enviar_texto(self, chat_id: str, texto: str) -> str:
        """Envia e devolve o ID da mensagem criada."""
        ...

    def enviar_documento(self, chat_id: str, conteudo: bytes, nome_arquivo: str, legenda: str = "",
                         mimetype: str = "application/pdf") -> str:
        """Envia um arquivo e devolve o ID da mensagem criada."""
        ...

    def baixar_midia_base64(self, msg: MensagemRecebida) -> str: ...

    def listar_contatos(self) -> list[tuple[str, str]]:
        """Contatos salvos com número: (número só dígitos, nome)."""
        ...

    def verificar_numeros(self, numeros: list[str]) -> dict[str, str | None]:
        """Para cada número (só dígitos, com 55), o destino como o WhatsApp o tem registrado, ou None se não tem."""
        ...
