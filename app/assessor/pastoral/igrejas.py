"""Tipo (igreja organizada ou grupo) e cidade de cada igreja, lidos do relatório de oficiais do ACMS.

No ACMS: "Tipo de Igreja" = Church (igreja organizada: dirigida por anciãos) ou Group (grupo: dirigido por um
diretor, e "Diretor(a)" na Diretoria é o cargo certo — regra do pastor, 28/10/2026). Vale para qualquer distrito:
basta ler o relatório do distrito novo.

Uso: python -m assessor.pastoral.igrejas /app/dados/acms/oficiais-igreja-AAAA-MM-DD.xlsx
"""
import sys

import openpyxl
from sqlalchemy.orm import Session

from assessor.comum import igreja_por_nome

TIPOS = {"church": "igreja", "igreja": "igreja", "group": "grupo", "grupo": "grupo"}


def ler_tipos(caminho: str) -> dict[str, tuple[str, str]]:
    """{igreja: (tipo, cidade)} do relatório de oficiais (colunas Igreja, Tipo de Igreja, Cidade da Igreja)."""
    ws = openpyxl.load_workbook(caminho, read_only=True).active
    linhas = ws.iter_rows(values_only=True)
    cab = [str(c or "").strip() for c in next(linhas)]
    try:
        i, t = cab.index("Igreja"), cab.index("Tipo de Igreja")
    except ValueError as e:
        raise ValueError("o arquivo não tem as colunas 'Igreja' e 'Tipo de Igreja' do relatório de oficiais") from e
    c = cab.index("Cidade da Igreja") if "Cidade da Igreja" in cab else None
    tipos = {}
    for r in linhas:
        if r[i] and r[t]:
            cidade = str(r[c] or "").rsplit("-", 1)[0].strip() if c is not None else ""  # "Uraí-PR" → "Uraí"
            tipos[str(r[i]).strip()] = (TIPOS.get(str(r[t]).strip().lower(), ""), cidade)
    return tipos


def atualizar(s: Session, tipos: dict[str, tuple[str, str]]) -> list[str]:
    """Grava tipo e cidade nas igrejas do cadastro. Devolve o que mudou (para o resumo)."""
    mudancas = []
    for nome, (tipo, cidade) in sorted(tipos.items()):
        ig = igreja_por_nome(s, nome)
        if ig is None:
            mudancas.append(f"{nome}: não está no cadastro (importe o ACMS antes)")
            continue
        if tipo and ig.tipo != tipo:
            mudancas.append(f"{ig.nome}: {tipo}")
            ig.tipo = tipo
        if cidade and not ig.cidade:
            ig.cidade = cidade
    s.commit()
    return mudancas


def main(argv: list[str]) -> None:
    from assessor.db import SessionLocal
    if len(argv) != 1:
        print(__doc__)
        return
    with SessionLocal() as s:
        for linha in atualizar(s, ler_tipos(argv[0])) or ["nada mudou"]:
            print(linha)


if __name__ == "__main__":
    main(sys.argv[1:])
