"""Pipeline de uma mensagem recebida: filtrar → deduplicar → (transcrever) → coordenar → responder → registrar."""

from assessor.politica_operacional import Efeito, exigir_efeito
import base64
import logging
import uuid
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from assessor import automacoes, status_whatsapp
from assessor.agentes import comprovante, institucional
from assessor.agentes.base import FUSO, Contexto
from assessor.agentes.coordenador import coordenar
from assessor.canais.base import Canal, MensagemRecebida
from assessor.config import Settings, get_settings
from assessor.google.calendar import AgendaAPI
from assessor.google.sheets import PlanilhaAPI
from assessor.ia import custos
from assessor.ia.provedor import ProvedorIA
from assessor.models import CredencialGoogle, ExecucaoAgente, Mensagem
from assessor.comum import MARCA_RESTRITA
from assessor.seguranca import descrever_falha

# Session -> cliente da agenda/planilha, ou None quando o Google não está conectado
AgendaFactory = Callable[[Session], AgendaAPI | None]
PlanilhaFactory = Callable[[Session], PlanilhaAPI | None]

log = logging.getLogger("assessor")

PREFIXO_ROBO = "🤖"


def eh_mensagem_de_robo(texto: str) -> bool:
    return texto.lstrip().startswith(PREFIXO_ROBO)


def enviar(s: Session, canal: Canal, chat_id: str, texto: str, restrito: bool = False) -> None:
    exigir_efeito(Efeito.WHATSAPP)
    corpo = f"{PREFIXO_ROBO} {texto}"
    wa_id = canal.enviar_texto(chat_id, corpo) or f"saida-{uuid.uuid4()}"
    # gravar o ID faz o eco desta mensagem no webhook cair na deduplicação
    seguro = "[dado restrito]" if restrito or MARCA_RESTRITA in texto else corpo
    s.add(Mensagem(wa_id=wa_id, direcao="saida", tipo="texto", texto=seguro))
    s.commit()


def enviar_documento(s: Session, canal: Canal, chat_id: str, conteudo: bytes, nome_arquivo: str,
                     legenda: str) -> None:
    """Arquivo do assessor no grupo. A legenda leva o 🤖 e o ID fica gravado: o eco não vira "documento recebido"."""
    exigir_efeito(Efeito.WHATSAPP)
    corpo = f"{PREFIXO_ROBO} {legenda}"
    wa_id = canal.enviar_documento(chat_id, conteudo, nome_arquivo, corpo) or f"saida-{uuid.uuid4()}"
    s.add(Mensagem(wa_id=wa_id, direcao="saida", tipo="documento", texto=f"{corpo} [{nome_arquivo}]"))
    s.commit()


def historico_recente(s: Session, antes_de_id: int, limite: int = 6) -> list[tuple[str, str]]:
    """Últimas mensagens do grupo antes da atual, mais antiga primeiro (contexto para a IA)."""
    msgs = list(s.scalars(select(Mensagem).where(Mensagem.id < antes_de_id).order_by(Mensagem.id.desc())
                          .limit(limite)))
    def texto(m: Mensagem) -> str:
        t = m.texto.removeprefix(PREFIXO_ROBO).strip()
        # respostas com dado restrito (fidelidade individual) nunca vão para a IA externa
        return "[dado restrito]" if MARCA_RESTRITA in t else t[:300]

    return [("Pastor" if m.direcao == "entrada" else "Assessor", texto(m)) for m in reversed(msgs) if m.texto]


def _ultima_copia(pasta: Path) -> str | None:
    """Data (AAAA-MM-DD) da cópia diária mais recente do banco, pelo nome do arquivo."""
    datas = sorted(p.name[9:19] for p in pasta.glob("assessor-20??-??-??.sql.gz") if p.stat().st_size >= 1000)
    return datas[-1] if datas else None


def dados_status(s: Session, ia: ProvedorIA | None, agenda_ligada: bool = False,
                 agora: datetime | None = None) -> dict:
    """Situação do sistema, só dados (para o "status" do grupo e para o aplicativo)."""
    agora = agora or datetime.now(FUSO)
    painel = automacoes.dados_painel(s, agora)["automacoes"]
    return {"whatsapp": True, "ia": bool(ia), "google_agenda": agenda_ligada,
            "conta_google": (s.scalar(select(CredencialGoogle.conta_email)) or "") if agenda_ligada else "",
            "mensagens_recebidas": s.scalar(select(func.count()).select_from(Mensagem)
                                            .where(Mensagem.direcao == "entrada")),
            "automacoes": {"ativas": sum(a["ativa"] for a in painel), "pausadas": sum(not a["ativa"] for a in painel),
                           "falhas_hoje": sum(a["falhas_hoje"] for a in painel)},
            "custo_ia_hoje_usd": custos.dados_custos(s, agora)["hoje"]["custo_usd"],
            "ultima_copia": _ultima_copia(Path(get_settings().dados_dir) / "backups")}


def status_sistema(s: Session, ia: ProvedorIA | None, agenda_ligada: bool = False) -> str:
    return status_whatsapp.status(dados_status(s, ia, agenda_ligada))


def processar(corpo: dict, s: Session, canal: Canal, ia: ProvedorIA | None, cfg: Settings,
              agenda_factory: AgendaFactory | None = None, planilha_factory: PlanilhaFactory | None = None) -> str:
    exigir_efeito(Efeito.WHATSAPP)
    msg = canal.interpretar_webhook(corpo)
    if msg is None:
        return "ignorado:evento"
    if not cfg.grupo_id or msg.chat_id != cfg.grupo_id:
        return "ignorado:outro_chat"  # nada de outras conversas é armazenado
    if eh_mensagem_de_robo(msg.texto):
        return "ignorado:robo"

    registro = Mensagem(wa_id=msg.wa_id, direcao="entrada", tipo=msg.tipo, texto=msg.texto)
    s.add(registro)
    try:
        s.commit()
    except IntegrityError:
        s.rollback()
        return "ignorado:duplicada"

    execucao = ExecucaoAgente(mensagem_id=registro.id, agente="coordenador", entrada=msg.texto)
    res = None
    resposta_restrita = False
    try:
        if msg.tipo == "documento":
            registro.texto = msg.nome_arquivo or msg.texto
            res = institucional.receber_documento(s, canal, msg, Contexto().agora)
            resposta, intencao = res.resposta, res.intencao
        elif msg.tipo == "imagem":  # foto de cupom ou comprovante: lê e pergunta antes de anotar o gasto
            registro.texto = msg.texto or "[imagem]"
            res = comprovante.receber_imagem(s, canal, msg, ia, Contexto().agora, mensagem_id=registro.id)
            resposta, intencao = res.resposta, res.intencao
        elif (texto := _texto_da_mensagem(msg, canal, ia)) is None:
            resposta, intencao = _resposta_sem_texto(msg, ia)
        else:
            if msg.tipo == "audio":
                registro.texto = texto
                execucao.entrada = texto
            api = agenda_factory(s) if agenda_factory else None
            ctx = Contexto(s=s, agenda=api, status=status_sistema(s, ia, api is not None), ia=ia,
                           avisar=lambda aviso: enviar(s, canal, msg.chat_id, aviso),
                           planilha=planilha_factory(s) if planilha_factory else None,
                           mensagem_id=registro.id, origem="audio" if msg.tipo == "audio" else "texto",
                           historico=historico_recente(s, registro.id), canal=canal,
                           enviar_arquivo=lambda conteudo, nome, legenda: enviar_documento(
                               s, canal, msg.chat_id, conteudo, nome, legenda), permitir_restritas=True)
            res = coordenar(texto, ia, ctx)
            resposta, intencao = res.resposta, res.intencao
        resposta_restrita = (res is not None and res.restrito) or MARCA_RESTRITA in resposta
        enviar(s, canal, msg.chat_id, resposta, restrito=resposta_restrita)
        execucao.intencao = intencao
        execucao.saida = "[dado restrito]" if resposta_restrita else resposta
        s.add(execucao)
        s.commit()
        return f"respondido:{intencao}"
    except Exception as e:  # noqa: BLE001 — qualquer falha vira registro + aviso, nunca silêncio
        if resposta_restrita:
            log.error("falha ao enviar resposta restrita")
        else:
            log.error("falha ao processar mensagem: %s", descrever_falha(e))
        s.rollback()
        execucao.status = "erro"
        execucao.erro = "falha ao enviar resposta restrita" if resposta_restrita else descrever_falha(e)
        s.add(execucao)
        s.commit()
        try:
            enviar(s, canal, msg.chat_id, "⚠️ Opa, deu um problema com essa mensagem. Já anotei aqui pra corrigir. Pode tentar de novo?")
        except Exception:  # noqa: BLE001
            log.error("falha ao enviar aviso de erro")
        return "erro"


def _texto_da_mensagem(msg: MensagemRecebida, canal: Canal, ia: ProvedorIA | None) -> str | None:
    if msg.tipo == "texto":
        return msg.texto
    if msg.tipo == "audio" and ia is not None:
        audio = base64.b64decode(canal.baixar_midia_base64(msg))
        return ia.transcrever(audio) or None
    return None


def _resposta_sem_texto(msg: MensagemRecebida, ia: ProvedorIA | None) -> tuple[str, str]:
    if msg.tipo == "audio":
        if ia is None:
            return "Recebi seu áudio, mas pra ouvir ele eu preciso da OPENAI_API_KEY no arquivo .env.", "sem_ia"
        return "Não consegui entender o áudio. Pode mandar de novo ou escrever?", "audio_vazio"
    return ("Por enquanto eu entendo texto, áudio, foto de comprovante de gasto e PDF (agenda, itinerário ou "
            "comprovante).", "nao_suportado")
