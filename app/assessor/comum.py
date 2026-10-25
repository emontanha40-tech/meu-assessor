"""Peças comuns a todos os módulos: meses, porcentagens, nomes e buscas de igreja e de pessoa.

Antes cada módulo tinha a sua cópia; agora todos usam estas, e a resposta sai igual em qualquer canal.
"""
import re
import unicodedata

from sqlalchemy import select
from sqlalchemy.orm import Session

from assessor.models import Igreja, Membro

MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro",
         "novembro", "dezembro"]

_LIGACOES = {"da", "de", "do", "dos", "das"}

# Começo das respostas com dado individual restrito: o histórico enviado à IA externa troca o texto por
# "[dado restrito]" (ver processamento.py).
MARCA_RESTRITA = "🔒"


def mes_extenso(periodo: str) -> str:
    """"2026-09" → "setembro/2026"."""
    ano, mes = periodo.split("-")
    return f"{MESES[int(mes) - 1]}/{ano}"


def mes_curto(periodo: str) -> str:
    """"2026-09" → "set/2026"."""
    ano, mes = periodo.split("-")
    return f"{MESES[int(mes) - 1][:3]}/{ano}"


def pct(v: float | None) -> str:
    """45.7 → "45,7%"; 66.0 → "66%"; sem valor → "—"."""
    return "—" if v is None else f"{v:.1f}".rstrip("0").rstrip(".").replace(".", ",") + "%"


def normalizar(t: str) -> str:
    """Sem acento, minúsculo, só letras e números: "Cornélio Procópio" → "cornelio procopio"."""
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", t).strip()[:200]


def telefone_legivel(numero: str) -> str:
    """(43) 99999-1234. O WhatsApp guarda muitos celulares sem o 9 extra; para ler, ele volta."""
    d = numero[2:] if numero.startswith("55") else numero
    if len(d) == 10 and d[2] in "6789":
        d = d[:2] + "9" + d[2:]
    return f"({d[:2]}) {d[2:-4]}-{d[-4:]}" if len(d) >= 10 else numero


def igreja_por_nome(s: Session, nome: str) -> Igreja | None:
    """A igreja do cadastro com esse nome (sem diferença de acento ou maiúscula). Com duas de mesmo nome
    (ex.: "Central" em distritos diferentes), não adivinha: devolve None."""
    alvo = normalizar(nome or "")
    if not alvo:
        return None
    achadas = [i for i in s.scalars(select(Igreja)) if normalizar(i.nome) == alvo]
    return achadas[0] if len(achadas) == 1 else None


def buscar_por_nome(s: Session, nome: str) -> list[Membro]:
    """Todas as palavras ditas precisam aparecer no nome (aceita começo de palavra: 'Joaq' acha 'Joaquim')."""
    termos = [t for t in normalizar(nome).split() if len(t) >= 2 and t not in _LIGACOES]
    if not termos:
        return []
    achados = []
    for m in s.scalars(select(Membro).order_by(Membro.nome)):
        palavras = normalizar(m.nome).split()
        if all(any(p.startswith(t) for p in palavras) for t in termos):
            achados.append(m)
    return achados
