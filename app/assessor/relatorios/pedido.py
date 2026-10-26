"""Pedido de relatório em PDF pelo grupo ("relatório do distrito em PDF", "PDF do relatório da central").

Entendido direto pelo texto, sem IA: precisa citar "relatório" e "PDF". Igreja citada (nome, palavra própria ou
apelido) → relatório da igreja; nenhuma → relatório do distrito. O arquivo vai ao grupo pelo ctx.enviar_arquivo.
"""
import re

from assessor.agentes.base import Contexto, Resultado
from assessor.comum import normalizar
from assessor.pastoral import liderancas
from assessor.relatorios import pdf

RE_PEDIDO = re.compile(r"\brelatorios?\b.*\bpdf\b|\bpdf\b.*\brelatorios?\b")


def eh_pedido(texto: str) -> bool:
    return RE_PEDIDO.search(normalizar(texto)) is not None


def responder(texto: str, ctx: Contexto) -> Resultado | None:
    if ctx.s is None or not eh_pedido(texto):
        return None
    if ctx.enviar_arquivo is None:
        return Resultado("relatorio_pdf", "Não consigo enviar arquivos agora: o WhatsApp não está disponível.")
    igreja, ambigua = liderancas.igreja_da_frase(ctx.s, texto)
    if ambigua:
        return Resultado("relatorio_pdf", "Citou mais de uma igreja. Peça uma por vez, por exemplo: "
                                          "\"relatório de Sertaneja em PDF\", ou \"relatório do distrito em PDF\".")
    hoje = ctx.agora.date()
    if igreja is None:
        dados = pdf.dados_relatorio_distrito(ctx.s, hoje)
        conteudo, legenda = pdf.pdf_distrito(dados), "Relatório mensal do distrito"
    else:
        dados = pdf.dados_relatorio_igreja(ctx.s, igreja, hoje)
        conteudo, legenda = pdf.pdf_igreja(dados), f"Relatório da igreja {igreja.nome}"
    ctx.enviar_arquivo(conteudo, pdf.nome_arquivo(dados), legenda)
    return Resultado("relatorio_pdf", f"📄 Pronto: {legenda.lower().replace('relatório', 'o relatório', 1)} está "
                                      "no PDF acima. Só números agregados, sem nomes de pessoas: pode encaminhar.")
