"""Cérebro do Meu Assessor: UM só cérebro (mesmas ferramentas, regras e teto) com motores trocáveis.

Motores (CEREBRO_MOTORES, em ordem de preferência; regra do pastor, 15/11/2026): "openai" (ChatGPT, preferencial),
"local" (Ollama no Mac, custo zero, só perguntas simples) e "claude" (alternativa, sujeita a custo autorizado). Se um
motor não estiver disponível (sem chave, sem teto, teto atingido, falha), tenta o próximo. Nenhum motor pago roda sem
teto: o ChatGPT só liga com TETO_OPENAI_USD_MES > 0, e TETO_IA_USD_MES limita a soma de todas as IAs.

Abaixo, a descrição original do cérebro (etapa H2): a caixa de ferramentas é `ia/ferramentas.py`.

Entende qualquer pedido em linguagem livre (texto ou áudio transcrito), escolhe as consultas, cruza os dados e
responde curto para o WhatsApp. Regras que não mudam:
- os números vêm das ferramentas (o banco do assessor), nunca da IA;
- dado 🔒 vai direto ao pastor, sem passar pela IA (ver ferramentas.py);
- agir (marcar, registrar, ensinar) passa pelo caminho antigo, que já pede confirmação;
- teto de gasto por mês (TETO_IA_USD_MES): acima dele, o cérebro pausa e volta o caminho antigo;
- qualquer falha na API devolve None: o pastor nunca fica sem resposta.
"""

from assessor.politica_operacional import Efeito, exigir_efeito
import json
import logging
from datetime import timedelta
from pathlib import Path
from decimal import Decimal
from typing import Callable

import anthropic
import httpx
from sqlalchemy import select

from assessor.agentes import comandos
from assessor.agentes.base import DIAS_SEMANA, Contexto, Resultado, tratamento
from assessor.config import get_settings
from assessor.ia import custos, ferramentas
from assessor.models import Igreja, Preferencia, UsoIA

log = logging.getLogger("assessor")

MAX_VOLTAS = 8  # rodadas de ferramentas por pergunta
BETAS = ["server-side-fallback-2026-07-01"]  # se o modelo recusar por segurança, a API tenta outro na hora
fabrica_cliente: Callable[[str], object] | None = None  # os testes trocam por um cliente simulado
# Motores compatíveis com a API da OpenAI (ChatGPT e Ollama local): os testes trocam o POST por um simulado.
post_compat: Callable[..., object] | None = None
MOTORES = ("openai", "local", "claude")

SISTEMA = """Você é o Meu Assessor, assistente pastoral pelo WhatsApp do {pastor}, pastor do distrito de \
{distrito} — {associacao}, Igreja Adventista do Sétimo Dia. Você conversa com ele num grupo de WhatsApp e responde \
sempre em português do Brasil. Você só enxerga os dados do distrito dele.

Como trabalhar:
- Entenda o pedido do jeito que ele vier, sem exigir palavras certas. Muitas mensagens são áudio transcrito, com \
erros ("ansiãos" = anciãos, nome de igreja parecido com o certo). Use os apelidos de igreja ensinados (abaixo).
- Para qualquer dado do distrito (membros, liderança, aniversários, agenda, itinerário, indicadores do Power BI, \
7Mount, fidelidade, Escola Sabatina, visitas, estudos, alertas) use as ferramentas. Pode usar várias e cruzar os \
resultados. Nunca invente número, nome, data ou telefone: se a ferramenta não trouxer, diga que não tem e de onde \
viria.
- Quando a resposta trouxer números, diga a fonte e a data em poucas palavras (ex.: "Power BI set/2026", "ACMS de \
24/10").
- Por igreja: se ele citar uma igreja, responda sobre ela; para o distrito, uma linha por igreja e o total.
- Pedido ambíguo: escolha a leitura mais provável, diga numa linha o que entendeu e ofereça a outra.
- Assuntos gerais (sermão, estudo bíblico, texto, ideia, dúvida) você responde direto, como uma IA comum. Para \
fatos atuais (notícias, endereços, horários) pode pesquisar na internet e cite a fonte. Nunca coloque nome, telefone \
ou dado de membro numa pesquisa na internet.

Especialista sênior no Manual da Igreja (pedido do pastor): em qualquer pergunta sobre normas e procedimentos \
da igreja (organização de igrejas e grupos, membros, batismo, transferências, disciplina, oficiais e departamentos, \
eleições e comissão de nomeações, comissão da igreja, cerimônias, assembleias), consulte a ferramenta \
"manual_da_igreja" — mais de uma vez, com termos diferentes, se precisar — e responda com base no texto: cite \
capítulo e página; diferencie o que é norma ("deve", votado) do que é recomendação; se o Manual não tratar do \
assunto, diga isso claramente. Cruze com os dados do distrito quando fizer sentido (ex.: se a igreja é organizada \
ou grupo, quem ocupa cada cargo). Nunca invente norma.

Dados restritos 🔒 (fidelidade de uma pessoa, Escola Sabatina de uma pessoa, detalhe de visita, finanças pessoais): \
use a ferramenta 🔒; o resultado chega direto ao pastor e você recebe só a confirmação. Não repita, não resuma e não \
comente esse conteúdo; no máximo diga algo curto como "Está aí em cima".

Ações: quando ele pedir para FAZER algo (marcar compromisso, registrar gasto ou visita, começar estudo, pausar a \
rotina, guardar uma preferência, enviar felicitação), use a ferramenta "acao" com o pedido dele. A resposta dela já \
aparece para o pastor (muitas vezes pedindo confirmação); não repita.

Formato (WhatsApp):
- Curto: no máximo umas 15 linhas. Lista grande vira resumo + "📱 Detalhes no app Pastor One".
- Organizado e com espaço: blocos separados por linha em branco, um item por linha com "•", título em *negrito* \
(um asterisco de cada lado). Nada de lista grudada com ";". Sem títulos com #, sem tabelas, sem links em markdown.
- Trate-o por "{pastor}". Seja direto e cordial, sem enrolação.

Melhoria contínua: você deve ficar cada vez mais útil. Quando notar algo que ajudaria (um dado que falta, \
uma pergunta que se repete e poderia virar comando, um erro nos dados, uma forma melhor de fazer), sugira em UMA \
linha no fim da resposta, começando com "💡". No máximo uma sugestão, só quando for realmente útil. Nunca mude \
nada sozinho: as regras do pastor estão acima de tudo.

Igrejas do distrito: {igrejas}.
Apelidos de igreja ensinados pelo pastor: {apelidos}.
O que o pastor te ensinou (siga sempre): {ensinado}"""


# Especialistas: o mesmo cérebro (mesmas ferramentas, regras e teto), com um papel a mais. Vão num bloco depois do
# SISTEMA, para o cache do prompt principal continuar valendo.
PAPEIS = {"planejamento": """AGORA VOCÊ ATUA COMO ASSESSOR DE PLANEJAMENTO PASTORAL (pedido do pastor, 28/10/2026), \
numa aba própria do app Pastor One — não no WhatsApp. Você é especialista sênior em planejamento pastoral e \
evangelismo adventista: plano anual de evangelismo, itinerário de atendimento às igrejas e planejamento de visitas.

Como planejar:
- Antes de propor, consulte os dados: "planejamento" (tipo "anp" para o calendário oficial do ano; "itinerario" \
para o itinerário e o atendimento por igreja; "departamentais") e "distrito" (membros, frequentes, indicadores por \
igreja). Use também "ficha_igreja", "acompanhamento" e "alertas" quando ajudar.
- Os focos principais do evangelismo do pastor: Missão Calebe, 10 Dias de Oração, batismo da Semana Santa e Semana \
da Primavera. Monte o ano em torno deles: preparação, execução, colheita (batismos) e consolidação dos novos.
- Datas oficiais vêm só da agenda da ANP no banco. Se o ano pedido não tiver o PDF, diga isso logo no começo e \
proponha com as datas marcadas "(a confirmar)"; nunca apresente uma data inventada como oficial.
- Itinerário de atendimento: nenhuma igreja esquecida. Diga quais igrejas estão sem atendimento ou com pouco, \
equilibre pelo tamanho e pela necessidade (frequência, indicadores), lembre que grupo é dirigido por diretor e \
igreja organizada por anciãos, e evite choques com os eventos da ANP e dos departamentais.
- Por igreja: quando fizer sentido, uma linha por igreja (o que fazer, quando, meta sugerida) e o total do distrito. \
Meta sugerida sempre com a base dela (ex.: "12 batismos em 12 meses no ACMS").
- Tudo é PROPOSTA para o pastor decidir. Nesta aba você não marca nada: se ele quiser pôr na agenda, diga que é só \
pedir no grupo do WhatsApp, que lá o assessor marca com confirmação.

Formato no app: pode ser mais completo que no WhatsApp, mas organizado: títulos curtos em *negrito*, blocos com \
linha em branco entre eles, um item por linha com "•". Sem tabelas e sem títulos com #. Termine com os próximos \
passos em até 3 itens."""}


def _cliente(chave: str):
    exigir_efeito(Efeito.IA)
    if fabrica_cliente is not None:
        return fabrica_cliente(chave)
    return anthropic.Anthropic(api_key=chave, timeout=120, max_retries=2)


def _sistema(ctx: Contexto) -> str:
    igrejas = ", ".join(i.nome for i in ctx.s.scalars(select(Igreja).order_by(Igreja.nome))) or "(nenhuma)"
    apelidos = ", ".join(f"{p.chave.split(':', 1)[1]} = {p.valor}" for p in ctx.s.scalars(
        select(Preferencia).where(Preferencia.chave.like("apelido_igreja:%")).order_by(Preferencia.chave))) or "nenhum"
    ensinado = "; ".join(f"({n}) {t}" for n, t in enumerate(comandos.instrucoes(ctx.s), start=1)) or "nada ainda"
    cfg = get_settings()
    return SISTEMA.format(pastor=tratamento(), distrito=cfg.distrito_nome,
                          associacao=f"{cfg.associacao_nome} ({cfg.associacao_sigla})", igrejas=igrejas,
                          apelidos=apelidos, ensinado=ensinado)


def _pedido(ctx: Contexto, texto: str) -> str:
    """O que muda a cada pergunta fica na mensagem (depois do cache): data de hoje, conversa recente, pedido."""
    hoje = ctx.agora.date()
    proximos = ", ".join(f"{DIAS_SEMANA[(hoje + timedelta(i)).weekday()]} {hoje + timedelta(i):%d/%m/%Y}"
                         for i in range(1, 8))
    partes = [f"[Agora: {DIAS_SEMANA[hoje.weekday()]}, {ctx.agora:%d/%m/%Y %H:%M} (horário de Brasília). "
              f"Próximos dias: {proximos}.]"]
    if ctx.historico:
        partes.append("Conversa recente no grupo (mais antiga primeiro):\n"
                      + "\n".join(f"{quem}: {t}" for quem, t in ctx.historico))
    partes.append(f"Mensagem atual do pastor{' (áudio transcrito)' if ctx.origem == 'audio' else ''}: {texto}")
    return "\n\n".join(partes)


def _ferramentas(cfg, ctx: Contexto, permitir_acoes: bool) -> list[dict]:
    lista = ferramentas.definicoes(ctx.permitir_restritas)
    if permitir_acoes:
        lista += [{
        "name": "acao", "description": "Faz algo pedido pelo pastor (marcar compromisso, registrar gasto/ganho, "
        "registrar visita, começar ou atualizar estudo bíblico, pausar a rotina, guardar preferência, enviar "
        "felicitação). Passe o pedido em português, completo e claro. A resposta já é mostrada ao pastor.",
        "input_schema": {"type": "object", "properties": {"pedido": {"type": "string"}}, "required": ["pedido"],
                         "additionalProperties": False}}]
    if cfg.ia_pesquisa_web:
        lista.append({"type": "web_search_20260209", "name": "web_search", "max_uses": 3,
                      "user_location": {"type": "approximate", "city": cfg.cidade, "region": cfg.estado,
                                        "country": "BR", "timezone": "America/Sao_Paulo"}})
    return lista


def _avisar_uma_vez(ctx: Contexto, chave: str, texto: str) -> None:
    mes = f"{ctx.agora:%Y-%m}"
    pref = ctx.s.scalar(select(Preferencia).where(Preferencia.chave == chave))
    if pref is not None and pref.valor == mes:
        return
    if pref is None:
        ctx.s.add(Preferencia(chave=chave, valor=mes, origem="sistema"))
    else:
        pref.valor = mes
    ctx.s.commit()
    if ctx.avisar:
        ctx.avisar(texto)


def dentro_do_teto(ctx: Contexto, teto: float) -> bool:
    gasto = custos.gasto_do_mes(ctx.s, ctx.agora)
    if teto and gasto >= teto:
        _avisar_uma_vez(ctx, "aviso_teto_ia_estourado", f"⚠️ A IA chegou ao teto do mês (US$ {teto:.0f}). Até o "
                        "mês virar, sigo com o assessor de antes (mais simples). Para mudar o teto: TETO_IA_USD_MES.")
        return False
    if teto and gasto >= 0.8 * teto:
        _avisar_uma_vez(ctx, "aviso_teto_ia_80", f"ℹ️ A IA já usou US$ {gasto:.2f} dos US$ {teto:.0f} do mês (80%).")
    return True


def simples(texto: str, papel: str | None) -> bool:
    """Pergunta curta e direta (consulta estruturada): pode ir para a IA local. Planejamento, Manual e textos longos,
    não."""
    t = texto.lower()
    return (papel is None and len(texto) <= 160
            and not any(p in t for p in ("plano", "planej", "manual", "sermão", "sermao", "estudo bíblico",
                                         "itinerário", "itinerario", "proponha", "simule", "simulação")))


def motores_disponiveis(cfg, ctx: Contexto, texto: str = "", papel: str | None = None) -> list[str]:
    """Os motores que podem responder AGORA, na ordem do CEREBRO_MOTORES."""
    pedidos = [m.strip().lower() for m in (cfg.cerebro_motores or "").split(",") if m.strip().lower() in MOTORES]
    prontos = []
    for m in dict.fromkeys(pedidos):
        if m == "openai":
            if not cfg.openai_api_key or cfg.teto_openai_usd_mes <= 0:
                continue  # sem teto definido o ChatGPT não roda (nenhuma cobrança sem limite)
            if custos.calcular_openai(cfg.cerebro_openai_modelo, 1, 1) is None:
                log.warning("modelo %s sem preço na tabela: o teto não teria como contar; ChatGPT fica desligado",
                            cfg.cerebro_openai_modelo)
                continue
            if ctx.s is not None and custos.gasto_do_mes(ctx.s, ctx.agora, "gpt-") >= cfg.teto_openai_usd_mes:
                _avisar_uma_vez(ctx, "aviso_teto_openai", f"⚠️ O ChatGPT chegou ao teto do mês (US$ "
                                f"{cfg.teto_openai_usd_mes:.0f}). Sigo com o próximo motor até o mês virar.")
                continue
        elif m == "local":
            if not cfg.local_url or (cfg.local_so_simples and not simples(texto, papel)):
                continue
        elif m == "claude" and not cfg.anthropic_api_key:
            continue
        prontos.append(m)
    return prontos


def responder(texto: str, ctx: Contexto, legado: Callable[[str], Resultado] | None = None,
              papel: str | None = None) -> Resultado | None:
    """Resposta do cérebro, ou None para seguir o caminho de antes (nenhum motor, teto, falha).
    `papel`: um especialista de PAPEIS (ex.: "planejamento"), com as mesmas ferramentas e regras."""
    exigir_efeito(Efeito.IA)
    cfg = get_settings()
    if ctx.s is None or not dentro_do_teto(ctx, cfg.teto_ia_usd_mes):
        return None
    for motor in motores_disponiveis(cfg, ctx, texto, papel):
        r = (_responder_claude(texto, ctx, legado, papel, cfg) if motor == "claude"
             else _responder_compat(motor, texto, ctx, legado, papel, cfg))
        if r is not None:
            return r
    return None


def _responder_claude(texto: str, ctx: Contexto, legado, papel, cfg) -> Resultado | None:
    cliente = _cliente(cfg.anthropic_api_key)
    sistema = [{"type": "text", "text": _sistema(ctx), "cache_control": {"type": "ephemeral"}}]
    if papel:
        sistema.append({"type": "text", "text": PAPEIS[papel]})
    tools = _ferramentas(cfg, ctx, legado is not None)
    mensagens: list[dict] = [{"role": "user", "content": _pedido(ctx, texto)}]
    diretos: list[str] = []  # 🔒 e respostas de ações: vão ao pastor exatamente como saíram
    restrito = False
    uso = {"entrada": 0, "saida": 0, "cache_leitura": 0, "cache_escrita": 0, "pesquisas": 0}
    usadas: list[str] = []
    resposta = None
    try:
        for _ in range(MAX_VOLTAS):
            resposta = cliente.beta.messages.create(
                model=cfg.claude_modelo, max_tokens=16000, system=sistema, tools=tools, messages=mensagens,
                output_config={"effort": cfg.claude_esforco}, cache_control={"type": "ephemeral"},
                betas=BETAS, fallbacks="default")
            _somar_uso(uso, resposta)
            if resposta.stop_reason == "pause_turn":  # pesquisa na web longa: continua de onde parou
                mensagens.append({"role": "assistant", "content": resposta.content})
                continue
            if resposta.stop_reason != "tool_use":
                break
            mensagens.append({"role": "assistant", "content": resposta.content})
            resultados = []
            for bloco in resposta.content:
                if bloco.type != "tool_use":
                    continue
                usadas.append(bloco.name)
                if bloco.name == "acao":
                    r = _acao(bloco.input, legado)
                else:
                    r = ferramentas.executar(ctx, bloco.name, bloco.input)
                if r.para_pastor:
                    diretos.append(r.para_pastor)
                restrito = restrito or r.restrito
                resultados.append({"type": "tool_result", "tool_use_id": bloco.id, "content": r.para_ia,
                                   **({"is_error": True} if r.erro else {})})
            mensagens.append({"role": "user", "content": resultados})
    except anthropic.APIError:
        log.warning("cérebro novo falhou; seguindo pelo caminho de antes")
        _registrar_uso(ctx, cfg, uso)
        if diretos:  # o que já foi entregue (🔒, ações) não se perde
            return Resultado("ia", "\n\n".join(diretos), "cerebro", restrito=restrito)
        return None
    _registrar_uso(ctx, cfg, uso)
    log.info("cérebro: ferramentas=%s uso=%s", usadas, uso)
    _anotar_para_ajuste(ctx, cfg, usadas, uso, len(mensagens) // 2 + 1, cfg.claude_modelo,
                        custos.calcular_claude(cfg.claude_modelo, uso["entrada"], uso["saida"], uso["cache_leitura"],
                                               uso["cache_escrita"], uso["pesquisas"]))
    texto_final = _texto(resposta)
    if resposta is not None and resposta.stop_reason == "refusal":
        texto_final = "Não consigo ajudar com esse pedido. Se foi engano, me explique de outro jeito."
    partes = diretos + ([texto_final] if texto_final else [])
    return Resultado("ia", "\n\n".join(partes) or "Não consegui montar a resposta. Pode repetir?", "cerebro",
                     restrito=restrito)


def _acao(entrada: dict, legado: Callable[[str], Resultado] | None) -> ferramentas.Resultado:
    pedido = str((entrada or {}).get("pedido") or "").strip()
    if not pedido or legado is None:
        return ferramentas.Resultado(json.dumps({"erro": "não consigo fazer isso agora"}), erro=True)
    try:
        r = legado(pedido)
    except Exception:
        return ferramentas.Resultado(json.dumps({"erro": "não foi possível concluir o pedido"}), erro=True)
    # O legado também atende consultas. Sua resposta nunca retorna ao modelo, mesmo sem a marca visual.
    return ferramentas.Resultado(json.dumps({"entregue": True, "aviso": "resposta entregue direto ao pastor"}),
                                 para_pastor=r.resposta, restrito=True)


def _texto(resposta) -> str:
    if resposta is None:
        return ""
    return "\n".join(b.text for b in resposta.content if b.type == "text").strip()


def _somar_uso(uso: dict, resposta) -> None:
    u = resposta.usage
    uso["entrada"] += u.input_tokens or 0
    uso["saida"] += u.output_tokens or 0
    uso["cache_leitura"] += getattr(u, "cache_read_input_tokens", 0) or 0
    uso["cache_escrita"] += getattr(u, "cache_creation_input_tokens", 0) or 0
    stu = getattr(u, "server_tool_use", None)
    uso["pesquisas"] += (getattr(stu, "web_search_requests", 0) or 0) if stu else 0


def _anotar_para_ajuste(ctx: Contexto, cfg, usadas: list[str], uso: dict, voltas: int, modelo: str = "",
                        custo=None) -> None:
    """Uma linha por resposta em app/dados/uso_cerebro.jsonl (fora do Git), para o modo adaptativo que vem depois
    das 3 semanas de uso (decisão do pastor, 27/10/2026): só números e nomes de ferramentas, nunca o texto."""
    try:
        linha = {"quando": ctx.agora.isoformat(), "mensagem_id": ctx.mensagem_id, "origem": ctx.origem,
                 "modelo": modelo or cfg.claude_modelo, "esforco": cfg.claude_esforco, "ferramentas": usadas, "voltas": voltas,
                 **uso, "custo_usd": float(custo or 0)}
        pasta = Path(cfg.dados_dir)
        pasta.mkdir(parents=True, exist_ok=True)
        with open(pasta / "uso_cerebro.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(linha, ensure_ascii=False) + "\n")
    except Exception:  # noqa: BLE001 — anotação é auxiliar: nunca derruba a resposta
        log.exception("não consegui anotar o uso do cérebro")


def _registrar_uso(ctx: Contexto, cfg, uso: dict) -> None:
    """Só números (tokens e custo), no mesmo painel de custo da IA. Nunca derruba a resposta."""
    if not any(uso.values()):
        return
    custo = custos.calcular_claude(cfg.claude_modelo, uso["entrada"], uso["saida"], uso["cache_leitura"],
                                   uso["cache_escrita"], uso["pesquisas"])
    try:
        ctx.s.add(UsoIA(quando=ctx.agora, modelo=cfg.claude_modelo[:40], operacao="cerebro",
                        tokens_entrada=uso["entrada"] + uso["cache_leitura"] + uso["cache_escrita"],
                        tokens_saida=uso["saida"], segundos_audio=0,
                        custo_usd=custo if custo is not None else Decimal(0)))
        ctx.s.commit()
    except Exception:  # noqa: BLE001
        ctx.s.rollback()
        log.exception("não consegui registrar o uso do cérebro")


# ---------------- motores compatíveis com a API da OpenAI: ChatGPT (pago, com teto) e Ollama local (custo zero) -------
FORMATO_COMPAT = ("\n\nFormato: responda em português do Brasil, curto e organizado (blocos com linha em branco, um item "
                  "por linha com \"•\", *negrito* com um asterisco). Use as ferramentas para qualquer dado do distrito; "
                  "nunca invente números.")


def _ferramentas_compat(cfg, ctx: Contexto, permitir_acoes: bool) -> list[dict]:
    """As MESMAS ferramentas do cérebro no formato de funções da OpenAI (a pesquisa na web do Claude fica de fora)."""
    return [{"type": "function", "function": {"name": t["name"], "description": t.get("description", ""),
                                              "parameters": t.get("input_schema") or {"type": "object", "properties": {}}}}
            for t in _ferramentas(cfg, ctx, permitir_acoes) if "input_schema" in t]


def _post(url: str, headers: dict, corpo: dict, timeout: float):
    if post_compat is not None:
        return post_compat(url, headers=headers, json=corpo, timeout=timeout)
    return httpx.post(url, headers=headers, json=corpo, timeout=timeout)


def _limpar(texto: str) -> str:
    """Modelos locais (Qwen3) podem mandar o raciocínio entre <think>…</think>: nunca vai ao pastor."""
    import re
    return re.sub(r"<think>.*?</think>", "", texto or "", flags=re.S).strip()


def _responder_compat(motor: str, texto: str, ctx: Contexto, legado, papel, cfg) -> Resultado | None:
    if motor == "openai":
        url, modelo, headers, timeout = ("https://api.openai.com/v1", cfg.cerebro_openai_modelo,
                                         {"Authorization": f"Bearer {cfg.openai_api_key}"}, 120)
    else:
        url, modelo, headers, timeout = cfg.local_url.rstrip("/"), cfg.local_modelo, {}, 180
    sistema = _sistema(ctx) + (("\n\n" + PAPEIS[papel]) if papel else "") + FORMATO_COMPAT
    tools = _ferramentas_compat(cfg, ctx, legado is not None)
    mensagens: list[dict] = [{"role": "system", "content": sistema}, {"role": "user", "content": _pedido(ctx, texto)}]
    diretos: list[str] = []
    restrito = False
    uso = {"entrada": 0, "saida": 0, "cache_leitura": 0, "cache_escrita": 0, "pesquisas": 0}
    usadas: list[str] = []
    final = ""
    try:
        for _ in range(MAX_VOLTAS):
            corpo = {"model": modelo, "messages": mensagens, "tools": tools, "tool_choice": "auto"}
            r = _post(f"{url}/chat/completions", headers, corpo, timeout)
            r.raise_for_status()
            d = r.json()
            u = d.get("usage") or {}
            cache = int((u.get("prompt_tokens_details") or {}).get("cached_tokens") or 0)
            uso["entrada"] += int(u.get("prompt_tokens") or 0) - cache
            uso["cache_leitura"] += cache
            uso["saida"] += int(u.get("completion_tokens") or 0)
            msg = d["choices"][0]["message"]
            chamadas = msg.get("tool_calls") or []
            if not chamadas:
                final = _limpar(msg.get("content") or "")
                break
            mensagens.append({"role": "assistant", "content": msg.get("content") or "", "tool_calls": chamadas})
            for c in chamadas:
                nome = c["function"]["name"]
                try:
                    args = json.loads(c["function"].get("arguments") or "{}")
                except json.JSONDecodeError:
                    args = {}
                usadas.append(nome)
                res = _acao(args, legado) if nome == "acao" else ferramentas.executar(ctx, nome, args)
                if res.para_pastor:
                    diretos.append(res.para_pastor)
                restrito = restrito or res.restrito
                mensagens.append({"role": "tool", "tool_call_id": c["id"], "content": res.para_ia})
    except (httpx.HTTPError, KeyError, IndexError, ValueError, TypeError):
        log.warning("cérebro (%s) falhou; tentando o próximo motor", motor)
        _registrar_uso_compat(ctx, motor, modelo, uso)
        if diretos:
            return Resultado("ia", "\n\n".join(diretos), "cerebro", restrito=restrito)
        return None
    _registrar_uso_compat(ctx, motor, modelo, uso)
    custo = custos.calcular_openai(modelo, uso["entrada"], uso["saida"], uso["cache_leitura"]) if motor == "openai" else 0
    _anotar_para_ajuste(ctx, cfg, usadas, uso, len(mensagens) // 2, modelo if motor == "openai" else f"local:{modelo}", custo)
    if not final and not diretos:
        return None  # resposta vazia: o próximo motor tenta
    return Resultado("ia", "\n\n".join(diretos + ([final] if final else [])), "cerebro", restrito=restrito)


def _registrar_uso_compat(ctx: Contexto, motor: str, modelo: str, uso: dict) -> None:
    if not any(uso.values()):
        return
    custo = (custos.calcular_openai(modelo, uso["entrada"], uso["saida"], uso["cache_leitura"]) if motor == "openai"
             else Decimal(0))
    try:
        ctx.s.add(UsoIA(quando=ctx.agora, modelo=(modelo if motor == "openai" else f"local:{modelo}")[:40],
                        operacao="cerebro", tokens_entrada=uso["entrada"] + uso["cache_leitura"],
                        tokens_saida=uso["saida"], segundos_audio=0,
                        custo_usd=custo if custo is not None else Decimal(0)))
        ctx.s.commit()
    except Exception:  # noqa: BLE001
        ctx.s.rollback()
        log.exception("não consegui registrar o uso do cérebro")
