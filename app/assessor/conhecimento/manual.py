"""Manual da Igreja (edição do arquivo do pastor) como base de consulta: trechos com capítulo e página impressa.

O PDF fica em app/dados/conhecimento/ (fora do Git: o livro tem direitos autorais — CPB/Associação Geral). Aqui
só o índice de busca, gerado no computador do pastor; o cérebro consulta e responde citando a página.

Indexar (uma vez por edição): python -m assessor.conhecimento.manual /app/dados/conhecimento/manual-iasd-2025.pdf
"""
import json
import math
import re
import sys
from collections import Counter
from functools import lru_cache
from pathlib import Path

from assessor.comum import normalizar
from assessor.config import get_settings

ARQUIVO_INDICE = "manual_indice.jsonl"
TAMANHO_TRECHO = 1100  # caracteres por trecho (com sobreposição, para não cortar uma regra ao meio)
SOBRA = 200
PARADAS = set("a o as os de da do das dos e em no na nos nas um uma uns umas para por com sem ao aos que se "
              "sua seu suas seus como mais ou ser ter pode deve devem sao sobre pela pelo pelas pelos entre "
              "quando qual quais isso esta este essa esse foi tem nao sim ja so the of".split())


def _limpar(texto: str) -> str:
    # ligadura "fi" perdida no PDF: o"ciais → oficiais, "nalmente → finalmente
    t = re.sub(r'(?<=[A-Za-zÀ-ÿ])"(?=[a-zà-ÿ])', "fi", texto)
    t = re.sub(r'(?<=[\s(])"(?=[a-zà-ÿ]+\b)', "fi", t)  # também "el → fiel, "m → fim
    t = re.sub(r"-\n(?=[a-zà-ÿ])", "", t)  # palavra quebrada no fim da linha
    linhas = [l for l in t.split("\n") if not re.fullmatch(r"\s*(\d+\s+Manual da Igreja|.*\s[IVXL]+|\d+)\s*", l)]
    return re.sub(r"\s+", " ", " ".join(linhas)).strip()


def _pagina_impressa(texto: str) -> int | None:
    """Número impresso no cabeçalho: "120 Manual da Igreja" (par) ou "Eleições na igreja 125" (ímpar)."""
    primeira = (texto.strip().split("\n") or [""])[0].strip()
    m = re.match(r"^(\d{1,3})\s+Manual da Igreja", primeira) or re.match(r"^\D{3,80}?\s(\d{1,3})$", primeira)
    return int(m.group(1)) if m else None


def _nao_e_conteudo(bruto: str) -> bool:
    """Sumário (pontinhos), índice remissivo (listas de páginas, "Ver também") e páginas quase vazias."""
    return (bruto.count("....") > 5 or len(re.findall(r"\d+, \d+", bruto)) > 8 or bruto.count("Ver também") > 1
            or bruto.count("Ver ") > 6 or ("Sumário" in bruto and len(re.sub(r"\s+", "", bruto)) < 400))


def indexar(caminho_pdf: str, destino: Path | None = None) -> int:
    import pdfplumber
    destino = destino or Path(get_settings().dados_dir, "conhecimento", ARQUIVO_INDICE)
    capitulo, trechos = "", []
    with pdfplumber.open(caminho_pdf) as pdf:
        brutos = [pg.extract_text() or "" for pg in pdf.pages]
    # página impressa = página do PDF + deslocamento (o mais comum entre as páginas com número no cabeçalho)
    desvios = Counter(n - i for i, b in enumerate(brutos) if (n := _pagina_impressa(b)) is not None)
    desvio = desvios.most_common(1)[0][0] if desvios else 0
    if True:
        for i, bruto in enumerate(brutos):
            if _nao_e_conteudo(bruto):
                continue
            if m := re.search(r"CAP[ÍI]TULO\s+(\d+)\s*\n(.+?)(?:\n(.+?))?\n", bruto):
                capitulo = f"Capítulo {m.group(1)} — {m.group(2).strip()}" + (
                    f" {m.group(3).strip()}" if m.group(3) and len(m.group(3)) < 60 and not m.group(3)[0].isupper()
                    else "")
            texto = _limpar(bruto)
            if len(texto) < 80:
                continue
            pag = i + desvio
            ini = 0
            while ini < len(texto):
                trechos.append({"pagina": pag, "capitulo": capitulo, "texto": texto[ini:ini + TAMANHO_TRECHO]})
                ini += TAMANHO_TRECHO - SOBRA
    destino.parent.mkdir(parents=True, exist_ok=True)
    with open(destino, "w", encoding="utf-8") as f:
        for t in trechos:
            f.write(json.dumps(t, ensure_ascii=False) + "\n")
    _carregar.cache_clear()
    return len(trechos)


# palavras da mesma família viram o mesmo radical ("dízimos", "dizimista" → "dizim"; "líder", "liderança" → "lider")
TAMANHO_RADICAL = 5
# parentes de sentido: a pergunta "dízimo de quem é líder" também procura "fiel", "oficial", "mordomia"…
SINONIMOS = {"lider": ("ofici", "anciao"), "ofici": ("lider",), "dizim": ("fiel", "mordo", "devol"),
             "oferta": ("mordo", "fiel"), "grupo": ("congr",), "membr": ("rol",), "batis": ("batiz",),
             "nomea": ("eleic", "comis"), "eleic": ("nomea",), "discip": ("censu", "remoc"),
             "casam": ("matri",), "transf": ("carta",), "eleit": ("eleic", "manda", "perio"),
             "anos": ("perio", "manda"), "ancia": ("ofici", "lider"), "mandat": ("perio",),
             "comis": ("diret",), "reuni": ("admin",), "presid": ("presi",)}


def _radical(p: str) -> str:
    if p.endswith("s") and len(p) > 4:
        p = p[:-1]
    return p[:TAMANHO_RADICAL] if len(p) > TAMANHO_RADICAL else p


def _termos(texto: str) -> list[str]:
    return [_radical(p) for p in normalizar(texto).split() if p not in PARADAS and len(p) >= 3]


@lru_cache(maxsize=1)
def _carregar(caminho: str) -> tuple[list[dict], list[Counter], Counter]:
    trechos = [json.loads(l) for l in open(caminho, encoding="utf-8")]
    tfs = [Counter(_termos(t["texto"] + " " + t["capitulo"])) for t in trechos]
    df = Counter(term for tf in tfs for term in tf)
    return trechos, tfs, df


def disponivel() -> bool:
    return Path(get_settings().dados_dir, "conhecimento", ARQUIVO_INDICE).is_file()


def buscar(consulta: str, n: int = 4) -> list[dict]:
    """Os trechos mais relevantes (BM25 simples), com página e capítulo."""
    caminho = Path(get_settings().dados_dir, "conhecimento", ARQUIVO_INDICE)
    if not caminho.is_file():
        return []
    trechos, tfs, df = _carregar(str(caminho))
    termos = {t: 1.0 for t in _termos(consulta)}
    if not termos:
        return []
    for t in list(termos):  # parentes de sentido valem metade
        for s in SINONIMOS.get(t, ()):
            termos.setdefault(s, 0.5)
    total, media = len(trechos), sum(sum(tf.values()) for tf in tfs) / max(len(tfs), 1)
    notas = []
    for i, tf in enumerate(tfs):
        tam = sum(tf.values()) or 1
        nota = 0.0
        achados = 0
        for t, peso in termos.items():
            if t in tf:
                idf = math.log(1 + (total - df[t] + 0.5) / (df[t] + 0.5))
                nota += peso * idf * tf[t] * 2.2 / (tf[t] + 1.2 * (0.25 + 0.75 * tam / media))
                achados += peso == 1.0
        nota *= 1 + achados  # trecho que tem VÁRIOS termos da pergunta vale mais que um que repete um só
        if nota:
            notas.append((nota, i))
    escolhidos, paginas = [], set()
    for nota, i in sorted(notas, reverse=True):
        if trechos[i]["pagina"] in paginas:  # um trecho por página, para variar as referências
            continue
        paginas.add(trechos[i]["pagina"])
        # a IA lê a página inteira (a regra pode continuar no trecho vizinho: "...exceto quando...")
        escolhidos.append({**trechos[i], "relevancia": round(nota, 2),
                           "pagina_completa": _pagina_inteira(trechos, trechos[i]["pagina"])})
        if len(escolhidos) == n:
            break
    return escolhidos


def _pagina_inteira(trechos: list[dict], pagina: int) -> str:
    """Junta os trechos da página, sem repetir a sobreposição entre eles."""
    partes = [t["texto"] for t in trechos if t["pagina"] == pagina]
    return partes[0] + "".join(p[SOBRA:] for p in partes[1:]) if partes else ""


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
    else:
        print(f"{indexar(sys.argv[1])} trechos indexados")
