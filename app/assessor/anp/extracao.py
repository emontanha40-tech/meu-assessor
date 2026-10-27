"""Leitura do PDF da agenda oficial da ANP: texto + imagem por página → eventos estruturados.

A IA recebe as duas fontes de cada página (o texto extraído pode embaralhar tabelas;
a imagem cobre PDFs escaneados) e é instruída a não inventar: campo ausente = null.
"""
import io
import re
from collections import Counter
from dataclasses import dataclass
from datetime import date, time

from assessor.comum import normalizar
from assessor.config import get_settings
from assessor.ia.provedor import ProvedorIA

MAX_PAGINAS = 40
CONFIANCAS = ("alta", "media", "baixa")


@dataclass
class Pagina:
    numero: int
    texto: str
    imagem_jpeg: bytes


@dataclass
class EventoLido:
    titulo: str
    data_inicio: date
    data_fim: date | None
    hora_inicio: time | None
    hora_fim: time | None
    local: str
    departamento: str
    pagina: int
    confianca: str
    duvida: str

    @property
    def chave(self) -> str:
        return normalizar_titulo(self.titulo)


def ler_pdf(conteudo: bytes, resolucao: int = 150) -> list[Pagina]:
    import pdfplumber  # import tardio: só o processamento de PDF precisa

    paginas = []
    with pdfplumber.open(io.BytesIO(conteudo)) as pdf:
        for i, p in enumerate(pdf.pages[:MAX_PAGINAS], start=1):
            # layout=True mantém as colunas: num calendário em grade, cada nome fica embaixo do seu dia
            texto = (p.extract_text(layout=True) or "").replace("(cid:127)", "•")
            texto = "\n".join(l.rstrip() for l in texto.splitlines() if l.strip())
            for tabela in p.extract_tables() or []:
                texto += "\n[TABELA]\n" + "\n".join(" | ".join(c or "" for c in linha) for linha in tabela)
            buf = io.BytesIO()
            p.to_image(resolution=resolucao).original.convert("RGB").save(buf, format="JPEG", quality=80)
            paginas.append(Pagina(i, texto.strip(), buf.getvalue()))
    return paginas


def detectar_ano(textos: list[str], nome_arquivo: str = "") -> int | None:
    anos = Counter(int(a) for t in [nome_arquivo, *textos] for a in re.findall(r"\b(20[2-4]\d)\b", t))
    return anos.most_common(1)[0][0] if anos else None


normalizar_titulo = normalizar  # nome antigo, usado pela agenda da ANP


_ASSOC = f"{get_settings().associacao_nome} ({get_settings().associacao_sigla})"  # do .env: outro distrito, outra
PROMPT = "Você extrai eventos de UMA página da agenda oficial da " + _ASSOC + """
da Igreja Adventista do Sétimo Dia. Você recebe o texto extraído da página e a imagem dela.
Ano de referência do documento: {ano}.

Responda SOMENTE com JSON:
{{"eventos": [{{"titulo": "", "data_inicio": "AAAA-MM-DD", "data_fim": "AAAA-MM-DD ou null",
"hora_inicio": "HH:MM ou null", "hora_fim": "HH:MM ou null", "local": "texto ou null",
"departamento": "texto ou null", "confianca": "alta|media|baixa", "duvida": "texto curto ou null"}}]}}

Regras obrigatórias:
- Só eventos escritos nesta página. Não invente, não complete, não deduza.
- Campo que não está escrito = null. Nunca suponha horário ou local.
- Evento de vários dias: data_inicio e data_fim. Evento de um dia: data_fim = null.
- Departamento só se estiver escrito (ex.: Jovens, Ministério da Mulher, Desbravadores, Tesouraria).
- confianca: alta = tudo legível e claro; media = algum campo duvidoso; baixa = data ou título incertos.
  Sempre que não for alta, explique em "duvida" o que está incerto.
- Se o ano não estiver na página, use o ano de referência e marque confianca no máximo media.
- Página sem eventos (capa, índice, avisos): {{"eventos": []}}.

Calendário mensal em GRADE (colunas DOMINGO…SÁBADO): o texto extraído mantém as colunas — o que está
embaixo de um número pertence àquele dia (mesma coluna). Use a imagem para confirmar.
- Percorra TODAS as semanas e TODOS os dias; cada dia que tiver algo escrito vira evento(s). Não pule nenhum.
- Se num dia houver um nome de igreja/lugar E uma atividade com horário (ex.: "Santa Mariana" e
  "15h30 • Comissão de Nomeações"), são DOIS eventos: um sem horário para a igreja/lugar e outro com o horário
  para a atividade (título = a atividade, local = a igreja do mesmo dia).
- Evento de vários dias marcado em sequência (ex.: "Escola de Evangelismo" repetido de 25 a 31) é UM evento
  com data_inicio e data_fim.
- Se a página escrever o período completo (ex.: "Férias pastorais: 15/12/2026 a 03/01/2027"), use essas datas,
  mesmo que o fim caia no mês ou ano seguinte."""


def _data(v) -> date | None:
    try:
        return date.fromisoformat(str(v)[:10])
    except (TypeError, ValueError):
        return None


def _hora(v) -> time | None:
    m = re.match(r"^(\d{1,2})[:hH](\d{2})?", str(v or "").strip())
    if not m:
        return None
    h, mi = int(m.group(1)), int(m.group(2) or 0)
    return time(h, mi) if h < 24 and mi < 60 else None


def _texto(v) -> str:
    v = "" if v is None else str(v).strip()
    return "" if v.lower() in ("null", "none", "-") else v


def interpretar_resposta(r: dict, pagina: int) -> list[EventoLido]:
    eventos = []
    for e in r.get("eventos") or []:
        titulo, ini = _texto(e.get("titulo")), _data(e.get("data_inicio"))
        if not titulo or ini is None:
            continue  # sem título ou data não dá para usar; não tentamos adivinhar
        fim = _data(e.get("data_fim"))
        if fim is not None and fim <= ini:
            fim = None
        conf = _texto(e.get("confianca")).lower()
        eventos.append(EventoLido(
            titulo=titulo[:255], data_inicio=ini, data_fim=fim,
            hora_inicio=_hora(e.get("hora_inicio")), hora_fim=_hora(e.get("hora_fim")),
            local=_texto(e.get("local"))[:255], departamento=_texto(e.get("departamento"))[:120],
            pagina=pagina, confianca=conf if conf in CONFIANCAS else "media", duvida=_texto(e.get("duvida")),
        ))
    return eventos


PROMPT_ITINERARIO = PROMPT.replace(
    f"Você extrai eventos de UMA página da agenda oficial da {_ASSOC}\n"
    "da Igreja Adventista do Sétimo Dia.",
    "Você extrai compromissos de UMA página do ITINERÁRIO pessoal de um pastor adventista (viagens, pregações,\n"
    "semanas de oração, batismos, reuniões, programações em igrejas, com local quando houver).",
).replace("Departamento só se estiver escrito (ex.: Jovens, Ministério da Mulher, Desbravadores, Tesouraria).",
          "Departamento: o tipo de compromisso, só se estiver escrito (ex.: Pregação, Viagem, Semana de Oração).") + """
- No itinerário, um dia que só tem o nome de uma igreja é a igreja onde o pastor estará: título
  "Culto em <igreja>" (ou "Santa Ceia em <igreja>" se estiver escrito Santa Ceia), local = a igreja, sem horário."""
PROMPTS = {"anp": PROMPT, "itinerario": PROMPT_ITINERARIO}


def extrair_eventos(paginas: list[Pagina], ia: ProvedorIA, ano: int | None, tipo: str = "anp",
                    falhas: list[int] | None = None) -> list[EventoLido]:
    """Lê página por página. Uma página que a IA não consegue ler entra em `falhas` e as outras seguem."""
    ano_txt = str(ano) if ano else "não identificado (marque confianca baixa se a página não disser o ano)"
    vistos: dict[tuple, EventoLido] = {}
    ordem = {"alta": 0, "media": 1, "baixa": 2}
    for p in paginas:
        r = ia.json_chat_imagens(PROMPTS[tipo].format(ano=ano_txt),
                                 f"Página {p.numero}. Texto extraído:\n{p.texto[:12000]}", [p.imagem_jpeg])
        if "_falha" in r:
            if falhas is not None:
                falhas.append(p.numero)
            continue
        for e in interpretar_resposta(r, p.numero):
            k = (e.chave, e.data_inicio)
            if k not in vistos or ordem[e.confianca] < ordem[vistos[k].confianca]:
                vistos[k] = e  # mesmo evento repetido em outra página: fica a leitura mais confiável
    return sorted(vistos.values(), key=lambda e: (e.data_inicio, e.hora_inicio or time(0), e.titulo))
