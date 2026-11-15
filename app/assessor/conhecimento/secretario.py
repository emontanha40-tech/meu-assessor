"""Meu Secretário: especialista sênior no Manual da Igreja (pedido do pastor, 28/10/2026), no WhatsApp e no app.

Travas contra erro (são dados importantes e sensíveis):
1. A melhor IA disponível: Claude (CLAUDE_MODELO, esforço alto, pode buscar no Manual mais de uma vez); sem a
   chave da Anthropic, o modelo mais preciso da OpenAI (gpt-4o).
2. Responde SÓ com base nos trechos do Manual, citando a página; se o Manual não trata do assunto, diz isso.
3. Conferência automática: toda página citada precisa estar entre os trechos lidos; se não estiver, a resposta sai
   com aviso. Os trechos lidos voltam junto, para o pastor conferir no app.
"""
import json
import logging
import re
from decimal import Decimal

from assessor.config import get_settings
from assessor.conhecimento import manual

log = logging.getLogger("assessor")

FONTE = "Manual da Igreja Adventista do Sétimo Dia, edição 2025 (CPB)"
ESFORCO_CLAUDE = "high"  # norma da igreja: pensar mais vale o custo
MAX_BUSCAS = 4

REGRAS = """Você é o "Meu Secretário": especialista sênior no Manual da Igreja Adventista do Sétimo Dia (edição \
2025), ajudando um pastor distrital. Regras que não podem ser quebradas:
- Responda SOMENTE com base nos trechos do Manual que você recebeu (ou buscou). Nunca invente norma, número de \
página, prazo ou procedimento. Não use conhecimento de fora do Manual para afirmar normas.
- Cite a página de cada afirmação, assim: (p. 152).
- Comece pela resposta direta (sim / não / como fazer). Depois, se ajudar, o detalhe e o passo a passo.
- Diferencie o que é NORMA (o Manual diz "deve", "não pode", "é necessário", foi votado) do que é RECOMENDAÇÃO.
- Use exatamente os termos do Manual quando a diferença importa (ex.: "não são eleitos" não é "pode ter").
- O Manual muitas vezes dá a regra para um grupo geral e ela vale para o caso pedido: "oficiais da igreja" inclui anciãos, diáconos, secretário, tesoureiro e diretores de departamento. Ligue a regra geral ao caso e explique ("o ancião é um oficial; o mandato dos oficiais é…"). Só diga "Não encontrei" depois de procurar essa ligação.
- Se os trechos não respondem, diga com clareza: "Não encontrei isso no Manual" e sugira como reformular.
- Nunca misture órgãos diferentes: Comissão Diretiva da igreja ("comissão da igreja"), comissão de nomeações, \
comissão organizadora e Reunião Administrativa têm composição e regras próprias. Responda sobre o órgão pedido e, \
se os trechos falam de outro, diga que é outro.
- Igreja organizada e grupo têm regras diferentes; se a pergunta não disser qual, responda para os dois quando o \
Manual distinguir.
- Português do Brasil, no máximo umas 12 linhas, formato de WhatsApp (*negrito* com um asterisco, listas com "•", \
sem títulos com #)."""


PEDIDO_BUSCAS = """Você ajuda a pesquisar no Manual da Igreja Adventista do Sétimo Dia. Reescreva a pergunta do \
pastor em até 4 buscas curtas, com as palavras que o MANUAL usa (ex.: "por quantos anos o ancião é eleito" → \
"mandato dos oficiais", "período do mandato", "eleição dos anciãos"; "membro que saiu da igreja" → \
"remoção do rol de membros", "apostasia").
Vocabulário do Manual (use estes nomes): comissão da igreja / diretoria da igreja = "Comissão Diretiva da igreja"; \
reunião de membros / assembleia da igreja / reunião de negócios = "Reunião Administrativa"; excluir ou tirar membro \
= "remoção do rol de membros"; carta = "carta de transferência"; disciplina = "censura" ou "remoção"; quem dirige o \
grupo = "líder/ancião do grupo"; batismo de novo = "rebatismo"; ofertas e dízimos = "devolução do dízimo", \
"mordomia"; quem escolhe os líderes = "comissão de nomeações". Responda em JSON: {"buscas": ["...", "..."]}"""


def buscar_com_expansao(pergunta: str, ia=None, n: int = 8) -> list[dict]:
    """Busca pela pergunta e pelas reformulações nos termos do Manual (feitas pela IA, se houver)."""
    consultas = [pergunta]
    if ia is not None:
        try:
            consultas += [str(b) for b in (ia.json_chat(PEDIDO_BUSCAS, pergunta).get("buscas") or [])][:3]
        except Exception:  # noqa: BLE001 — sem a reformulação, busca só pela pergunta
            log.exception("Meu Secretário: não consegui reformular a pergunta")
    melhores: dict[tuple, dict] = {}
    for c in consultas:
        for t in manual.buscar(c, n):
            chave = (t["pagina"], t["texto"][:40])
            if chave not in melhores or t["relevancia"] > melhores[chave]["relevancia"]:
                melhores[chave] = t
    return sorted(melhores.values(), key=lambda t: -t["relevancia"])[:n]


def _material(trechos: list[dict]) -> str:
    # a página inteira (a regra pode continuar no trecho vizinho: "...exceto quando...")
    return "\n\n".join(f"[p. {t['pagina']} — {t['capitulo']}]\n{t.get('pagina_completa') or t['texto']}"
                       for t in trechos)


def _paginas_citadas(texto: str) -> list[int]:
    paginas = set()
    for m in re.finditer(r"\bp(?:p|ág(?:ina)?s?)?\.?\s*(\d{1,3})(?:\s*[-–e,]\s*(\d{1,3}))?", texto):
        paginas.update(int(g) for g in m.groups() if g)
    return sorted(paginas)


def conferir(resposta: str, trechos: list[dict]) -> list[str]:
    """Páginas citadas que NÃO estão entre os trechos lidos (possível erro da IA)."""
    lidas = {t["pagina"] for t in trechos}
    return [str(p) for p in _paginas_citadas(resposta) if p not in lidas]


def responder(pergunta: str, ia=None, s=None) -> dict:
    """{"resposta", "paginas", "trechos", "motor", "aviso"} — o mesmo para o WhatsApp e para o app."""
    if not manual.disponivel():
        return {"resposta": "O Manual da Igreja ainda não foi preparado neste computador.", "paginas": [],
                "trechos": [], "motor": "", "aviso": ""}
    trechos = buscar_com_expansao(pergunta, ia)
    cfg = get_settings()
    resposta, motor = "", ""
    dentro_do_teto = True
    if s is not None:
        from assessor.ia import custos
        dentro_do_teto = not cfg.teto_ia_usd_mes or custos.gasto_do_mes(s) < cfg.teto_ia_usd_mes
    from assessor.politica_operacional import Efeito, efeito_permitido
    # IA paga só com a política liberando a IA (como o cérebro do WhatsApp); sem isso, ficam só os trechos do Manual (grátis)
    if cfg.anthropic_api_key and dentro_do_teto and efeito_permitido(Efeito.IA):
        try:
            resposta, trechos = _claude(pergunta, trechos, cfg, s)
            motor = cfg.claude_modelo
        except Exception:  # noqa: BLE001 — cai para a OpenAI, nunca deixa sem resposta
            log.exception("Meu Secretário: Claude falhou; usando a OpenAI")
    if not resposta and ia is not None and trechos:
        try:
            chamar = getattr(ia, "json_chat_preciso", None) or ia.json_chat
            r = chamar(REGRAS + '\nResponda em JSON: {"resposta": "texto"}',
                       f"Pergunta do pastor: {pergunta}\n\nTrechos do Manual:\n{_material(trechos)}")
            resposta, motor = str(r.get("resposta") or "").strip(), "openai"
        except Exception:  # noqa: BLE001
            log.exception("Meu Secretário: OpenAI falhou")
    if not resposta:
        if not trechos:
            resposta = "Não encontrei isso no Manual. Tente com outras palavras (ex.: eleição, oficiais, grupo)."
        else:
            resposta = "Estes são os trechos do Manual mais próximos da sua pergunta (sem IA disponível agora):"
    fora = conferir(resposta, trechos)
    aviso = (f"⚠️ Confira: a resposta cita página(s) {', '.join(fora)} que não estavam nos trechos lidos."
             if fora else "")
    citadas = set(_paginas_citadas(resposta))
    usados = [t for t in trechos if t["pagina"] in citadas] or trechos[:3]
    return {"resposta": resposta, "paginas": sorted(citadas), "trechos": usados, "motor": motor, "aviso": aviso,
            "fonte": FONTE}


def _claude(pergunta: str, trechos: list[dict], cfg, s) -> tuple[str, list[dict]]:
    """Claude com a ferramenta de busca no Manual: pode procurar de novo com outros termos antes de responder."""
    from assessor.ia import cerebro, custos

    cliente = cerebro._cliente(cfg.anthropic_api_key)
    ferramenta = {"name": "buscar_no_manual", "description": "Busca mais trechos do Manual da Igreja por assunto "
                  "ou palavras-chave (use sinônimos se a primeira busca não bastar).",
                  "input_schema": {"type": "object", "properties": {"consulta": {"type": "string"}},
                                   "required": ["consulta"], "additionalProperties": False}}
    vistos = {(t["pagina"], t["texto"][:40]) for t in trechos}
    mensagens = [{"role": "user", "content": f"Pergunta do pastor: {pergunta}\n\nTrechos já encontrados no Manual:\n"
                                             f"{_material(trechos)}"}]
    uso = {"entrada": 0, "saida": 0, "cache_leitura": 0, "cache_escrita": 0, "pesquisas": 0}
    resposta = None
    for _ in range(MAX_BUSCAS + 1):
        resposta = cliente.beta.messages.create(
            model=cfg.claude_modelo, max_tokens=16000, system=[{"type": "text", "text": REGRAS,
                                                                "cache_control": {"type": "ephemeral"}}],
            tools=[ferramenta], messages=mensagens, output_config={"effort": ESFORCO_CLAUDE},
            betas=cerebro.BETAS, fallbacks="default")
        cerebro._somar_uso(uso, resposta)
        if resposta.stop_reason != "tool_use":
            break
        mensagens.append({"role": "assistant", "content": resposta.content})
        resultados = []
        for b in resposta.content:
            if b.type == "tool_use":
                novos = [t for t in manual.buscar(str((b.input or {}).get("consulta", "")), 5)
                         if (t["pagina"], t["texto"][:40]) not in vistos]
                vistos.update((t["pagina"], t["texto"][:40]) for t in novos)
                trechos += novos
                resultados.append({"type": "tool_result", "tool_use_id": b.id,
                                   "content": _material(novos) or "nada novo encontrado com esses termos"})
        mensagens.append({"role": "user", "content": resultados})
    if s is not None:
        from assessor.models import UsoIA
        from datetime import datetime
        from assessor.agentes.base import FUSO
        custo = custos.calcular_claude(cfg.claude_modelo, uso["entrada"], uso["saida"], uso["cache_leitura"],
                                       uso["cache_escrita"])
        s.add(UsoIA(quando=datetime.now(FUSO), modelo=cfg.claude_modelo[:40], operacao="secretario",
                    tokens_entrada=uso["entrada"] + uso["cache_leitura"] + uso["cache_escrita"],
                    tokens_saida=uso["saida"], segundos_audio=0, custo_usd=custo or Decimal(0)))
        s.commit()
    if resposta is None or resposta.stop_reason == "refusal":
        return "", trechos
    return "\n".join(b.text for b in resposta.content if b.type == "text").strip(), trechos


def texto_whatsapp(d: dict) -> str:
    """📘 Meu Secretário: a resposta, o aviso da conferência (se houver) e a fonte com as páginas."""
    partes = [f"📘 *Meu Secretário*\n{d['resposta']}"]
    if not d["motor"] and d["trechos"]:  # sem IA: mostra os trechos
        partes += [f"• *p. {t['pagina']}* · {t['capitulo']}\n  “…{t['texto'][:240].rsplit(' ', 1)[0]}…”"
                   for t in d["trechos"][:3]]
    if d["aviso"]:
        partes.append(d["aviso"])
    if d["paginas"]:
        partes.append(f"_Fonte: Manual da Igreja 2025, p. {', '.join(map(str, d['paginas']))}._")
    return "\n\n".join(partes)
