"""Gasto por comprovante (pedido do pastor, 29/10/2026): foto de cupom fiscal, nota, recibo ou comprovante de
pagamento (Pix, cartão) no grupo, ou o mesmo em PDF.

Fluxo: imagem → a IA lê valor, lugar, data e categoria → o assessor mostra o que leu e pergunta → só no "sim" vira
gasto (o mesmo registro de "gastei 30 de gasolina", com a planilha). Regras:
- nada é anotado sem o "sim": leitura de foto pode errar;
- a IA devolve só o que serve ao gasto; CPF, número de cartão e nomes de pessoas não são lidos nem guardados;
- o mesmo comprovante enviado duas vezes não vira dois gastos;
- a imagem fica só neste computador (app/dados/comprovantes, fora do Git), para conferir depois.
"""
import base64
import hashlib
import io
from datetime import date, datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from assessor import confirmacoes
from assessor.agentes import registro
from assessor.agentes.base import Contexto, Resultado
from assessor.agentes.registro_whatsapp import ROTULO, brl
from assessor.canais.base import Canal, MensagemRecebida
from assessor.config import get_settings
from assessor.ia.provedor import ProvedorIA
from assessor.models import Documento, Registro

MARCA = "comprovante"  # início do texto guardado em transcricao_original (com o código do arquivo)

PROMPT = f"""Você lê UMA imagem enviada por um pastor para anotar um gasto pessoal: cupom fiscal, nota fiscal, \
recibo, comprovante de Pix, de cartão ou de boleto.
Responda SOMENTE com JSON:
{{"e_comprovante": true, "valor": 0, "estabelecimento": "", "data": "AAAA-MM-DD", "categoria": "", \
"descricao": "", "forma_pagamento": "", "confianca": "alta|media|baixa", "duvida": ""}}
- e_comprovante: false se a imagem não for um comprovante de gasto (foto comum, print de conversa, documento).
- valor: o TOTAL PAGO em reais (ex.: 87.4), depois de descontos. Nunca um subtotal nem o troco. 0 se não der para ler.
- estabelecimento: nome do lugar ou de quem recebeu o pagamento, curto (ex.: "Supermercado Bom Preço", "Posto Shell").
- data: a data da compra ou do pagamento; vazio se não aparecer.
- categoria: uma de {", ".join(registro.CATEGORIAS_GASTO)}.
  combustível = posto, gasolina, etanol, diesel. transporte = Uber, ônibus, pedágio, estacionamento, oficina.
  alimentação = mercado, padaria, restaurante, lanchonete. saúde = farmácia, consulta, exame.
- descricao: curta, do que foi o gasto, sem o valor (ex.: "mercado", "gasolina", "farmácia").
- forma_pagamento: pix, débito, crédito, dinheiro ou boleto, se aparecer; vazio se não.
- confianca: baixa se a foto estiver ruim ou o total não estiver claro; diga o motivo em "duvida".
- NUNCA escreva CPF, CNPJ, número de cartão, chave Pix, conta bancária nem nome de pessoa física em nenhum campo.
A legenda que o pastor escreveu junto (se houver) ajuda a entender do que foi o gasto."""


def _jpeg(conteudo: bytes) -> bytes:
    """Qualquer foto (JPEG, PNG, WebP, HEIC convertido pelo WhatsApp) vira JPEG, no tamanho que a IA lê bem."""
    from PIL import Image  # vem com o pdfplumber; import tardio: só a leitura de imagem precisa

    img = Image.open(io.BytesIO(conteudo))
    img = img.convert("RGB")
    img.thumbnail((2000, 2000))
    saida = io.BytesIO()
    img.save(saida, "JPEG", quality=85)
    return saida.getvalue()


def _guardar(conteudo: bytes, sha: str, extensao: str) -> None:
    pasta = Path(get_settings().dados_dir) / "comprovantes"
    pasta.mkdir(parents=True, exist_ok=True)
    caminho = pasta / f"{sha}.{extensao}"
    if not caminho.exists():
        caminho.write_bytes(conteudo)


def _ja_anotado(s: Session, sha: str) -> Registro | None:
    return s.scalar(select(Registro).where(Registro.transcricao_original.like(f"{MARCA} {sha[:16]}%")))


def _data(v, hoje: date) -> date:
    try:
        d = date.fromisoformat(str(v)[:10])
    except (TypeError, ValueError):
        return hoje
    return d if d <= hoje and (hoje - d).days <= 400 else hoje  # data impossível (futuro, muito antiga) = hoje


def _ler(s: Session, ia: ProvedorIA, imagens: list[bytes], sha: str, legenda: str, mensagem_id: int | None,
         agora: datetime) -> Resultado:
    if (ja := _ja_anotado(s, sha)) is not None:
        return Resultado("comprovante", f"Esse comprovante eu já anotei em {ja.data:%d/%m/%Y}: {ja.descricao} — "
                                        f"{brl(ja.valor)}. Não vou anotar de novo. ✅", "registro")
    texto = f"Legenda do pastor: {legenda}" if legenda else "Sem legenda."
    r = ia.json_chat_imagens(PROMPT, texto, imagens)
    if r.get("_falha"):
        return Resultado("comprovante", "Não consegui ler essa imagem agora. Pode mandar de novo, ou escrever o gasto "
                                        "(ex.: *gastei 87,40 no mercado*)?", "registro")
    if r.get("e_comprovante") is False:
        return Resultado("comprovante", "Recebi a imagem, mas não parece um cupom ou comprovante de gasto. Por "
                                        "enquanto eu leio fotos só para anotar gastos.", "registro")
    valor = registro._valor(r.get("valor"))
    descricao = str(r.get("descricao") or r.get("estabelecimento") or "compra").strip()[:200]
    if valor <= 0:
        return Resultado("comprovante", "Vi o comprovante, mas não consegui ler o valor total. Me manda escrito "
                                        f"(ex.: *gastei 87,40 de {descricao}*) que eu anoto.", "registro")
    hoje = agora.date()
    payload = {"valor": str(valor), "descricao": descricao, "categoria": registro._categoria("gasto", r.get("categoria")),
               "data": _data(r.get("data"), hoje).isoformat(), "estabelecimento": str(r.get("estabelecimento") or "")[:120],
               "forma": str(r.get("forma_pagamento") or "")[:20], "sha": sha, "mensagem_id": mensagem_id}
    confirmacoes.criar(s, "registrar_comprovante", payload, agora)
    linhas = ["🧾 *Li o comprovante*", "",
              f"• Valor: *{brl(valor)}*",
              *([f"• Onde: {payload['estabelecimento']}"] if payload["estabelecimento"] else []),
              f"• Data: {date.fromisoformat(payload['data']):%d/%m/%Y}",
              f"• Categoria: {payload['categoria']}",
              *([f"• Pagamento: {payload['forma']}"] if payload["forma"] else [])]
    if str(r.get("confianca")).lower() == "baixa":
        linhas += ["", f"⚠️ Leitura incerta{': ' + str(r.get('duvida'))[:120] if r.get('duvida') else ''}. Confira."]
    linhas += ["", "Anoto como gasto? Responda *sim* ou *não*.",
               "Se algo estiver errado, responda *não* e escreva o certo (ex.: *gastei 87,40 de mercado*)."]
    return Resultado("comprovante", "\n".join(linhas), "registro")


def receber_imagem(s: Session, canal: Canal, msg: MensagemRecebida, ia: ProvedorIA | None, agora: datetime,
                   mensagem_id: int | None = None) -> Resultado:
    """Foto no grupo: lê como comprovante e pergunta antes de anotar."""
    if ia is None:
        return Resultado("comprovante", "Recebi a foto, mas pra ler comprovantes eu preciso da OPENAI_API_KEY no "
                                        "arquivo .env.", "sem_ia")
    conteudo = base64.b64decode(canal.baixar_midia_base64(msg))
    sha = hashlib.sha256(conteudo).hexdigest()
    try:
        jpeg = _jpeg(conteudo)
    except Exception:  # noqa: BLE001 — arquivo que não é imagem de verdade
        return Resultado("comprovante", "Não consegui abrir essa imagem. Pode tirar a foto de novo?", "registro")
    _guardar(jpeg, sha, "jpg")
    return _ler(s, ia, [jpeg], sha, msg.texto, mensagem_id, agora)


def ler_pdf(ctx: Contexto, conteudo: bytes, legenda: str = "") -> Resultado:
    """Comprovante em PDF (nota fiscal, boleto pago, comprovante do banco): as 2 primeiras páginas como imagem."""
    from assessor.anp import extracao  # import tardio: só o PDF precisa do pdfplumber

    if ctx.ia is None:
        return Resultado("comprovante", "Pra ler comprovantes eu preciso da OPENAI_API_KEY no arquivo .env.", "sem_ia")
    sha = hashlib.sha256(conteudo).hexdigest()
    paginas = extracao.ler_pdf(conteudo)[:2]
    if not paginas:
        return Resultado("comprovante", "Esse PDF veio vazio. Pode mandar de novo?", "registro")
    _guardar(conteudo, sha, "pdf")
    return _ler(ctx.s, ctx.ia, [p.imagem_jpeg for p in paginas], sha, legenda, ctx.mensagem_id, ctx.agora)


def ler_documento(ctx: Contexto, documento_id: int) -> Resultado:
    """O PDF que chegou no grupo e o pastor disse que é comprovante (o original guardado pela agenda em PDF)."""
    doc = ctx.s.get(Documento, documento_id)
    return ler_pdf(ctx, Path(doc.caminho).read_bytes())


def _exec_registrar(ctx: Contexto, p: dict) -> str:
    if _ja_anotado(ctx.s, p["sha"]) is not None:
        return "Esse comprovante já estava anotado. Não anotei de novo. ✅"
    extra = " · ".join(x for x in (p.get("estabelecimento"), p.get("forma")) if x)
    reg = Registro(mensagem_id=p.get("mensagem_id"), data=date.fromisoformat(p["data"]),
                   hora=ctx.agora.time().replace(second=0, microsecond=0), tipo="gasto", descricao=p["descricao"],
                   valor=registro._valor(p["valor"]), categoria=p["categoria"], origem="imagem",
                   transcricao_original=f"{MARCA} {p['sha'][:16]}" + (f" · {extra}" if extra else ""))
    ctx.s.add(reg)
    ctx.s.commit()
    emoji, rotulo = ROTULO["gasto"]
    msg = f"Anotado! {emoji} {rotulo}: {reg.descricao} — {brl(reg.valor)} ({reg.categoria}), em {reg.data:%d/%m}."
    if (aviso := registro.enviar_pendentes(ctx.s, ctx.planilha)) is not None:
        msg += f"\n⚠️ {aviso}"
    return msg


EXECUTORES = {"registrar_comprovante": _exec_registrar}
