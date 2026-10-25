"""Comandos em linguagem livre (texto ou áudio) e instruções ensinadas pelo pastor.

A IA recebe o ESTADO ATUAL (o que está pendente, com números e nomes) e devolve um comando
estruturado; este módulo valida os números contra o que existe e executa. Envio a terceiros
vindo de frase livre sempre pede confirmação — a transcrição de áudio pode errar um nome.
"""
import re
import unicodedata
from datetime import date

from sqlalchemy import select

from assessor import confirmacoes
from assessor.agentes.base import Contexto, Resultado, calendario_referencia
from assessor.models import EnvioAniversario, Membro, Preferencia
from assessor.pastoral import aniversarios

MAX_INSTRUCOES = 30
PREFIXO_INSTRUCAO = "instrucao:"

COMANDOS = ("enviar", "pular", "usar", "mudar", "validar_anp", "ignorar_anp", "revisar_anp", "agenda_anp",
            "meu_itinerario", "calendario_eventos", "pdf_anp", "pdf_itinerario",
            "pausar_rotina", "pausas_rotina", "retomar_rotina",
            "aniversariantes", "aniversariantes_semana", "resumo", "rotina", "status", "ajuda", "conectar_agenda",
            "confirmar", "cancelar", "listar_instrucoes", "esquecer_instrucao", "esclarecer")

INSTRUCOES_PROMPT = """
Se o pastor pedir uma AÇÃO (por texto ou áudio, com qualquer palavra), use intencao = "comando" e preencha:
{"intencao": "comando", "comando": "<um de: enviar, pular, usar, mudar, validar_anp, ignorar_anp, revisar_anp,
agenda_anp, calendario_eventos, meu_itinerario, pdf_anp, pdf_itinerario, aniversariantes, aniversariantes_semana,
resumo, rotina, pausar_rotina, pausas_rotina, retomar_rotina, estudos, visitas_mes, relatorio_mes,
indicadores_oficiais, status, ajuda, conectar_agenda, confirmar, cancelar, listar_instrucoes, esquecer_instrucao, esclarecer>",
"numeros": [], "todos": false, "letra": "", "inicio": "", "fim": "", "motivo": "",
"texto_novo": "", "resposta": ""}
Pausas da rotina: "pausa a rotina de 10 a 12/11, viagem a Maringá" → pausar_rotina com inicio/fim AAAA-MM-DD
(use o CALENDÁRIO DE REFERÊNCIA) e motivo; "pausar a rotina" sem datas → pausar_rotina sem datas (eu procuro
férias e viagens); "quais pausas tenho?" → pausas_rotina; "tira a pausa 2"/"volta a rotina da pausa 2" →
retomar_rotina [2].
"relatório do mês"/"me manda o relatório"/"indicadores" → relatorio_mes; "meus estudos" → estudos;
"visitas do mês" → visitas_mes. (Registrar visita feita ou estudo é intencao acompanhamento, não comando.)
"meus pontos"/"como está o 7mount"/"como ficou o boletim"/"em que monte estamos" → indicadores_oficiais (SÓ
quando falar de pontos, monte ou boletim). "Visão geral do distrito", "como está Sertaneja", "quantos dizimistas
em Uraí", "como estão os batismos" NÃO são comando: são intencao pastoral (consulta cruzada ACMS + Power BI).
Exemplos: "pode mandar pra Sandra" → enviar [número da Sandra]; "manda pros dois"/"pode mandar" → enviar com
todos=true; "não manda pra ela" → pular; "o contato certo é o segundo" → usar com letra "b"; "troca o texto da
Sandra para ..." → mudar com texto_novo; "pode colocar os eventos da ANP" → validar_anp todos=true; "descarta o
13" → ignorar_anp; "me manda o resumo"/"como tá meu dia" → resumo; "quem faz aniversário hoje?" →
aniversariantes; "e na semana?" → aniversariantes_semana; "tá funcionando?" → status; "o que você sabe fazer?" →
ajuda; "pode sim"/"manda ver"/"confirmo" com confirmação pendente → confirmar; "deixa"/"esquece" → cancelar;
"o que você aprendeu?" → listar_instrucoes; "esquece a instrução 2" → esquecer_instrucao [2];
AS 4 CATEGORIAS DO PASTOR: itinerário pastoral (atendimentos dele nas igrejas locais) → meu_itinerario;
agenda da associação (agenda anual da ANP e da secretaria) → agenda_anp; calendário de eventos (atividades
anuais da Associação e do distrito) → calendario_eventos; rotina semanal (pessoal e particular) → rotina.
Com um PDF esperando: "é o calendário de eventos"/"é da associação" → pdf_anp; "é o itinerário" → pdf_itinerario. (Agenda de uma categoria num período específico — "rotina da semana", "ANP em novembro" — é
intencao agenda, não comando.)
Use o ESTADO ATUAL para transformar nomes em números: quando o pastor citar alguém, "numeros" é OBRIGATÓRIO
(procure o nome na lista de aniversariantes). Nunca use número que não está no estado.
Se não der para saber de quem ele fala, use comando "esclarecer" e escreva a pergunta em "resposta".

Se o pastor estiver ENSINANDO como ele fala ou como quer as coisas ("aprenda: quando eu disser X é Y",
"de agora em diante…", "sempre que eu falar…"), use intencao = "ensinar" e coloque em "instrucao" a regra,
escrita de forma clara e curta."""


def normalizar(texto: str) -> str:
    """Texto de comando: minúsculo, sem vocativo ('meu assessor, …'), sem pontuação nas pontas."""
    t = texto.strip().lower().lstrip("/")
    t = re.sub(r"^(oi|olá|ola|ei|e aí|e ai)?[\s,]*(meu\s+)?assessor[\s,:!.-]*", "", t)
    t = re.sub(r"\s+", " ", t)
    return t.strip(" .!?…,;")


def _sem_acento(t: str) -> str:
    return unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode()


# ---------------- estado atual ----------------

def _descrever_confirmacao(p) -> str:
    desc = {"criar_evento": lambda d: f"marcar na agenda: {d.get('resumo', '')}",
            "criar_rotina": lambda d: "colocar a rotina semanal na Google Agenda",
            "processar_pdf_anp": lambda d: "ler o PDF da agenda da ANP",
            "processar_pdf": lambda d: "ler o PDF recebido (perguntei se é a agenda da ANP ou o itinerário)",
            "sincronizar_anp": lambda d: "colocar os eventos confiáveis da ANP no calendário",
            "sincronizar_pdf": lambda d: "colocar os eventos novos e confiáveis do PDF no calendário",
            "pausar_rotina": lambda d: f"pausar a rotina em {len(d.get('periodos', []))} período(s) fora",
            "enviar_aniversarios": lambda d: f"enviar felicitações para {d.get('nomes', '')}"}
    return desc.get(p.acao, lambda d: p.acao)(p.payload or {})


def estado_atual(ctx: Contexto) -> str:
    if ctx.s is None:
        return "ESTADO ATUAL: nada pendente."
    s, hoje = ctx.s, ctx.agora.date()
    linhas = ["ESTADO ATUAL:"]
    if (p := confirmacoes.pendente(s, ctx.agora)) is not None:
        linhas.append(f"- Esperando sim/não para: {_descrever_confirmacao(p)}")
    props = aniversarios.propostas_do_dia(s, hoje)
    if props:
        partes = []
        for e in props:
            m = s.get(Membro, e.membro_id)
            item = f"{e.ordem}={m.nome} ({e.status})"
            if e.status == "escolher":
                opcoes = " ".join(f"{l}) {g.nome_contato}" for l, g in zip(aniversarios.LETRAS,
                                                                           aniversarios._sugestoes(s, m)))
                item += f" opções: {opcoes}"
            partes.append(item)
        linhas.append("- Aniversariantes de hoje: " + "; ".join(partes))
    from assessor.agentes import institucional  # import tardio: evita ciclo
    if pend := institucional._pendentes(s)[:15]:
        linhas.append("- Eventos da ANP para revisar: " + "; ".join(f"#{e.id} {e.titulo}" for e in pend))
    from assessor.agenda import pausas  # import tardio: evita ciclo
    if lista := pausas.pausas(s, hoje):
        linhas.append("- Pausas da rotina: " + "; ".join(f"{n}={p.inicio:%d/%m}–{p.fim:%d/%m} {p.motivo}"
                                                          for n, p in enumerate(lista, start=1)))
    if len(linhas) == 1:
        linhas.append("- nada pendente")
    linhas.append("\nCALENDÁRIO DE REFERÊNCIA:\n" + calendario_referencia(ctx.agora, dias=60))
    if ins := instrucoes(s):
        linhas.append("\nINSTRUÇÕES QUE O PASTOR ENSINOU (siga sempre):")
        linhas += [f"{i}. {texto}" for i, texto in enumerate(ins, start=1)]
    return "\n".join(linhas)


# ---------------- instruções ensinadas ----------------

def _prefs_instrucao(s) -> list[Preferencia]:
    return list(s.scalars(select(Preferencia).where(Preferencia.chave.like(PREFIXO_INSTRUCAO + "%"))
                          .order_by(Preferencia.id)))


def instrucoes(s) -> list[str]:
    return [p.valor for p in _prefs_instrucao(s)]


def ensinar(ctx: Contexto, instrucao: str) -> Resultado:
    instrucao = instrucao.strip()
    if not instrucao:
        return Resultado("ensinar", "Não entendi o que é pra eu aprender. Fala assim: \"aprenda: quando eu disser "
                                    "X, é pra fazer Y\".")
    atuais = _prefs_instrucao(ctx.s)
    if len(atuais) >= MAX_INSTRUCOES:
        return Resultado("ensinar", f"Já tenho {MAX_INSTRUCOES} instruções guardadas. Manda \"o que você "
                                    "aprendeu?\" e me diz qual posso esquecer.")
    proximo = max((int(p.chave.split(":")[1]) for p in atuais), default=0) + 1
    ctx.s.add(Preferencia(chave=f"{PREFIXO_INSTRUCAO}{proximo}", valor=instrucao[:500], origem="pastor"))
    ctx.s.commit()
    return Resultado("ensinar", f"Aprendido! 📝 Vou lembrar disso: \"{instrucao}\"")


def listar_instrucoes(ctx: Contexto) -> str:
    ins = instrucoes(ctx.s)
    if not ins:
        return "Você ainda não me ensinou nenhuma instrução. É só falar: \"aprenda: quando eu disser X, é Y\"."
    return "*O que você me ensinou:*\n" + "\n".join(f"{i}. {t}" for i, t in enumerate(ins, start=1)) + \
        "\n\nPra eu esquecer: \"esquece a 2\"."


def esquecer(ctx: Contexto, numeros: list[int]) -> str:
    prefs = _prefs_instrucao(ctx.s)
    removidas = [prefs[n - 1] for n in numeros if 1 <= n <= len(prefs)]
    if not removidas:
        return "Não achei essa instrução. Manda \"o que você aprendeu?\" pra ver a lista."
    for p in removidas:
        ctx.s.delete(p)
    ctx.s.commit()
    return f"Esqueci {len(removidas)} instrução(ões). ✅"


# ---------------- execução ----------------

def numeros_por_nome(ctx: Contexto, texto: str, so_escolher: bool = False) -> list[int]:
    """Quando a IA não trouxe o número: acha a pessoa pelo nome citado na frase. Para 'usar', se só uma
    pessoa espera escolha de contato, é ela."""
    props = aniversarios.propostas_do_dia(ctx.s, ctx.agora.date())
    if so_escolher:
        props = [e for e in props if e.status == "escolher"]
    palavras = set(_sem_acento(normalizar(texto)).split())
    achados = []
    for e in props:
        nome = _sem_acento(ctx.s.get(Membro, e.membro_id).nome.lower()).split()
        if nome and nome[0] in palavras:
            achados.append(e.ordem)
    if not achados and so_escolher and len(props) == 1:
        achados = [props[0].ordem]
    return achados


def data_de(v) -> date | None:
    try:
        return date.fromisoformat(str(v)[:10])
    except (TypeError, ValueError):
        return None


def _numeros(r: dict) -> list[int]:
    saida = []
    for n in r.get("numeros") or []:
        try:
            saida.append(int(n))
        except (TypeError, ValueError):
            continue
    return saida


def propor_envio(ctx: Contexto, r: dict) -> str:
    """Envio pedido em frase livre: confere quem é e pede confirmação antes de mandar."""
    hoje = ctx.agora.date()
    pendentes = [e for e in aniversarios.propostas_do_dia(ctx.s, hoje) if e.status == "proposto"]
    alvo = pendentes if r.get("todos") else [e for e in pendentes if e.ordem in set(_numeros(r))]
    if not alvo:
        return "Não tenho felicitação pendente pra enviar agora. Manda \"aniversariantes\" pra ver a lista de hoje."
    nomes = ", ".join(f"{ctx.s.get(Membro, e.membro_id).nome.split()[0]} ({e.ordem})" for e in alvo)
    confirmacoes.criar(ctx.s, "enviar_aniversarios", {"data": hoje.isoformat(), "ordens": [e.ordem for e in alvo],
                                                       "nomes": nomes}, ctx.agora, minutos=30)
    return f"Vou enviar a felicitação pra {nomes}. Confirma? Responde *sim* ou *não*."


def exec_enviar_aniversarios(ctx: Contexto, payload: dict) -> str:
    from datetime import date

    if ctx.canal is None:
        return "Não consigo enviar agora: o WhatsApp não está disponível."
    ordens = " ".join(str(o) for o in payload["ordens"])
    return aniversarios.enviar(ctx.s, ctx.canal, date.fromisoformat(payload["data"]), f"enviar {ordens}", ctx.avisar)


EXECUTORES = {"enviar_aniversarios": exec_enviar_aniversarios}


def letra_de(r: dict) -> str:
    letra = _sem_acento(str(r.get("letra") or "")).strip().lower()
    return letra if letra in aniversarios.LETRAS or letra == "nenhum" else ""
