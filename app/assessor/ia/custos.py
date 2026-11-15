"""Custo da IA externa (OpenAI): grava cada chamada (só números) e resume por dia e por mês.

A tabela de preços é de REFERÊNCIA (preços públicos da OpenAI por 1 milhão de tokens, e por minuto de áudio,
conhecidos em 10/2026). Confira na página de preços e na fatura; se mudar, basta ajustar aqui. O valor em reais
só aparece se DOLAR_BRL estiver no .env (cotação escolhida pelo pastor), para não inventar câmbio.
"""
import logging
from datetime import datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from assessor.agentes.base import FUSO
from assessor.models import UsoIA

log = logging.getLogger("assessor")

# US$ por 1 milhão de tokens: (entrada, saída)
PRECO_TOKENS = {"gpt-4o-mini": (Decimal("0.15"), Decimal("0.60")), "gpt-4o": (Decimal("2.50"), Decimal("10.00")),
                "claude-opus-5-5": (Decimal("4.00"), Decimal("20.00")),
                "claude-sonnet-5-5": (Decimal("2.00"), Decimal("10.00")),
                "claude-haiku-5-5": (Decimal("0.10"), Decimal("0.50")),
                # OpenAI, página oficial de preços conferida em 15/11/2026 (tier Standard, contexto até 272K)
                "gpt-6.1-sol": (Decimal("2.00"), Decimal("10.00")), "gpt-6.1-terra": (Decimal("1.00"), Decimal("5.00")),
                "gpt-6-luna": (Decimal("0.10"), Decimal("0.50")), "gpt-6-astra": (Decimal("10.00"), Decimal("50.00")),
                "gpt-5-mini": (Decimal("0.25"), Decimal("2.00")), "gpt-4.1-mini": (Decimal("0.40"), Decimal("1.60"))}
# OpenAI: entrada em cache por 1 milhão de tokens (desconto automático do prompt repetido)
PRECO_CACHE_OPENAI = {"gpt-6.1-sol": Decimal("0.10"), "gpt-6.1-terra": Decimal("0.05"), "gpt-6-luna": Decimal("0.01"),
                      "gpt-6-astra": Decimal("1.00"), "gpt-5-mini": Decimal("0.025"), "gpt-4.1-mini": Decimal("0.10"),
                      "gpt-4o-mini": Decimal("0.075"), "gpt-4o": Decimal("1.25")}
# Claude: leitura do cache por 1 milhão de tokens (escrita no cache = 1,25 × a entrada) e cada pesquisa na web
PRECO_CACHE_LEITURA = {"claude-opus-5-5": Decimal("0.20"), "claude-sonnet-5-5": Decimal("0.20")}
PRECO_PESQUISA_WEB = Decimal("0.01")  # referência: US$ 10 por mil pesquisas
PRECO_AUDIO_MINUTO = {"whisper-1": Decimal("0.006")}  # US$ por minuto de áudio
MILHAO = Decimal(1_000_000)


def calcular(modelo: str, tokens_entrada: int = 0, tokens_saida: int = 0, segundos_audio: float = 0) -> Decimal | None:
    """Custo em dólar; None quando o modelo não está na tabela (os números ficam guardados mesmo assim)."""
    base = next((m for m in sorted(PRECO_TOKENS, key=len, reverse=True) if modelo.startswith(m)), None)
    if base:  # "gpt-4o-mini-2024-07-18" usa o preço do "gpt-4o-mini"
        entrada, saida = PRECO_TOKENS[base]
        return (entrada * tokens_entrada + saida * tokens_saida) / MILHAO
    if modelo in PRECO_AUDIO_MINUTO:
        return PRECO_AUDIO_MINUTO[modelo] * Decimal(str(segundos_audio)) / 60
    return None


def calcular_claude(modelo: str, entrada: int, saida: int, cache_leitura: int = 0, cache_escrita: int = 0,
                    pesquisas: int = 0) -> Decimal | None:
    """Custo de uma resposta do Claude, com o desconto do cache e as pesquisas na web."""
    if modelo not in PRECO_TOKENS:
        return None
    p_in, p_out = PRECO_TOKENS[modelo]
    p_cache = PRECO_CACHE_LEITURA.get(modelo, p_in / 10)
    return ((p_in * entrada + p_in * Decimal("1.25") * cache_escrita + p_cache * cache_leitura + p_out * saida)
            / MILHAO + PRECO_PESQUISA_WEB * pesquisas)


def calcular_openai(modelo: str, entrada: int, saida: int, cache_leitura: int = 0) -> Decimal | None:
    """Custo de uma resposta da OpenAI. `entrada` já SEM os tokens de cache (que têm preço próprio)."""
    base = next((m for m in sorted(PRECO_TOKENS, key=len, reverse=True) if modelo.startswith(m)), None)
    if base is None:
        return None
    p_in, p_out = PRECO_TOKENS[base]
    p_cache = PRECO_CACHE_OPENAI.get(base, p_in)
    return (p_in * entrada + p_cache * cache_leitura + p_out * saida) / MILHAO


def gasto_do_mes(s: Session, agora: datetime | None = None, prefixo: str | None = None) -> float:
    """Quanto a IA gastou neste mês, em dólar: todas as IAs, ou só os modelos que começam com `prefixo`
    (ex.: "gpt-" = OpenAI, "claude-" = Anthropic)."""
    agora = agora or datetime.now(FUSO)
    ini = agora.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    q = select(func.coalesce(func.sum(UsoIA.custo_usd), 0)).where(UsoIA.quando >= ini)
    if prefixo:
        q = q.where(UsoIA.modelo.like(f"{prefixo}%"))
    return float(s.scalar(q) or 0)


def registrar(sessao_factory, modelo: str, operacao: str, tokens_entrada: int = 0, tokens_saida: int = 0,
              segundos_audio: float = 0, quando: datetime | None = None, custo_usd: Decimal | None = None) -> None:
    """Grava uma chamada. Nunca derruba a resposta ao pastor: um erro aqui só vai para o log."""
    try:
        with sessao_factory() as s:
            s.add(UsoIA(quando=quando or datetime.now(FUSO), modelo=modelo[:40], operacao=operacao,
                        tokens_entrada=tokens_entrada, tokens_saida=tokens_saida, segundos_audio=segundos_audio,
                        custo_usd=custo_usd if custo_usd is not None else
                        calcular(modelo, tokens_entrada, tokens_saida, segundos_audio)))
            s.commit()
    except Exception:  # noqa: BLE001
        log.exception("não consegui registrar o uso da IA")


def _somar(s: Session, inicio: datetime, fim: datetime) -> dict:
    soma = lambda coluna: func.coalesce(func.sum(coluna), 0)  # noqa: E731
    q = select(func.count(), soma(UsoIA.custo_usd), soma(UsoIA.tokens_entrada), soma(UsoIA.tokens_saida),
               soma(UsoIA.segundos_audio)).where(UsoIA.quando >= inicio, UsoIA.quando < fim)
    n, custo, t_in, t_out, seg = s.execute(q).one()
    return {"chamadas": n, "custo_usd": float(custo), "tokens_entrada": int(t_in), "tokens_saida": int(t_out),
            "minutos_audio": round(float(seg) / 60, 1)}


def dados_custos(s: Session, agora: datetime | None = None, dolar_brl: float = 0) -> dict:
    """Gasto de hoje e do mês (total e por tipo de chamada), só dados — para o grupo e para o aplicativo."""
    agora = agora or datetime.now(FUSO)
    hoje = agora.replace(hour=0, minute=0, second=0, microsecond=0)
    mes = hoje.replace(day=1)
    prox_mes = mes.replace(year=mes.year + 1, month=1) if mes.month == 12 else mes.replace(month=mes.month + 1)
    por_tipo = []
    for operacao, modelo, n, custo in s.execute(
            select(UsoIA.operacao, UsoIA.modelo, func.count(), func.coalesce(func.sum(UsoIA.custo_usd), 0))
            .where(UsoIA.quando >= mes, UsoIA.quando < prox_mes)
            .group_by(UsoIA.operacao, UsoIA.modelo).order_by(func.sum(UsoIA.custo_usd).desc())):
        por_tipo.append({"operacao": operacao, "modelo": modelo, "chamadas": n, "custo_usd": float(custo)})
    sem_preco = s.scalar(select(func.count()).where(UsoIA.quando >= mes, UsoIA.quando < prox_mes,
                                                    UsoIA.custo_usd.is_(None)))
    desde = s.scalar(select(func.min(UsoIA.quando)))
    return {"hoje": _somar(s, hoje, hoje + timedelta(days=1)), "mes": _somar(s, mes, prox_mes),
            "periodo": f"{mes:%Y-%m}", "por_tipo": por_tipo, "sem_preco": sem_preco, "dolar_brl": dolar_brl or None,
            "registrando_desde": desde.isoformat() if desde else None}
