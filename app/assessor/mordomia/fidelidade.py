"""Fidelidade no dízimo e na oferta (relatório "Fidelidade da Igreja" do ACMS), por igreja e por pessoa.

O que se guarda e se mostra é a REGULARIDADE: em quantos dos últimos 12 meses houve lançamento identificado.
Valores em dinheiro nunca entram aqui. Categorias do Power BI (Fidelidade Institucional, BIM-08): recorrente
(8 a 12 meses), sazonal (4 a 7), pontual (1 a 3) e não dizimista (nenhum). Regular = 4 ou mais meses
(recorrente + sazonal), a régua de "membros engajados" no 7Mount.
"Fidelidade" é o nome do relatório oficial do ACMS; não é avaliação espiritual de ninguém.

As funções `dados_*` devolvem só dados (para o aplicativo); o texto do grupo é montado em
`fidelidade_whatsapp.py`. Proteção: as respostas começam com MARCA_RESTRITA (assessor/comum.py), e o histórico
enviado à IA externa troca esse texto por "[dado restrito]". Cada consulta fica na auditoria.

Importação (dentro do container), a partir do Excel "Nome de Membros" do ACMS ou do CSV já extraído:
    python -m assessor.mordomia.fidelidade /app/dados/acms/fidelidade.xlsx --periodo=2026-09 [--tipo=oferta]
"""
import csv
import sys
from collections import Counter
from datetime import date, datetime
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from assessor.comum import buscar_por_nome, normalizar as normalizar_titulo
from assessor.mordomia import fidelidade_whatsapp
from assessor.models import FidelidadeMembro, Igreja, LoteImportacao, Membro

TIPOS = {"dizimo": "dízimo", "oferta": "oferta"}
CATEGORIAS = ("recorrentes", "sazonais", "pontuais", "nenhum")
CLASSES = (("1.", "Frequente"), ("2.", "Não frequente"), ("3.", "A transferir"), ("5.", "A resgatar"))


def categoria(meses: int) -> str:
    """Faixas do Power BI: recorrente 8–12 meses, sazonal 4–7, pontual 1–3, nenhum 0."""
    return "recorrentes" if meses >= 8 else "sazonais" if meses >= 4 else "pontuais" if meses >= 1 else "nenhum"


def contar(meses: list[int]) -> dict:
    """Quantos em cada categoria, mais os regulares (4+ meses) e o total."""
    c = Counter(categoria(m) for m in meses)
    return {**{k: c[k] for k in CATEGORIAS}, "regulares": c["recorrentes"] + c["sazonais"], "total": len(meses)}


def _classe(m: Membro) -> str:
    return next((rot for pre, rot in CLASSES if m.classificacao.startswith(pre)), "Sem classificação")


# ---------------- importação ----------------

def ler_linhas(caminho: str | Path) -> list[dict]:
    """Aceita o Excel do ACMS (colunas 'MEMBER NAME', 'Data Nascimento', 'N', 'Nome da Igreja') ou o CSV extraído
    (igreja;nome;nascimento;meses_dizimo). Valores em dinheiro do Excel são ignorados."""
    caminho = Path(caminho)
    if caminho.suffix.lower() == ".xlsx":
        import openpyxl

        linhas = list(openpyxl.load_workbook(caminho, read_only=True).active.iter_rows(values_only=True))
        h = list(linhas[0])
        i = {k: h.index(k) for k in ("Nome da Igreja", "MEMBER NAME", "Data Nascimento", "N")}
        return [{"igreja": r[i["Nome da Igreja"]], "nome": r[i["MEMBER NAME"]], "nascimento": r[i["Data Nascimento"]],
                 "meses": r[i["N"]]} for r in linhas[1:] if r[i["MEMBER NAME"]]]
    with open(caminho, encoding="utf-8") as f:
        return [{"igreja": l["igreja"], "nome": l["nome"], "nascimento": l["nascimento"],
                 "meses": l.get("meses_dizimo") or l.get("meses")} for l in csv.DictReader(f, delimiter=";")]


def _chave(nome: str, nascimento) -> str:
    if isinstance(nascimento, datetime):
        nascimento = nascimento.date()
    if isinstance(nascimento, str) and nascimento:
        nascimento = datetime.strptime(nascimento[:10], "%d/%m/%Y").date()
    return f"{normalizar_titulo(nome)}|{nascimento.isoformat() if isinstance(nascimento, date) else ''}"


def importar(s: Session, linhas: list[dict], periodo: str, tipo: str = "dizimo", referencia: date | None = None,
             arquivo: str = "") -> tuple[int, list[str]]:
    """Grava/atualiza a regularidade de cada membro. Devolve (gravados, nomes sem par no cadastro)."""
    if tipo not in TIPOS:
        raise ValueError(f"tipo inválido: {tipo}")
    lote = LoteImportacao(fonte=f"acms_fid_{tipo}", referencia=referencia or date.today(),  # até 20 caracteres
                          arquivo=str(arquivo)[:255])
    s.add(lote)
    s.flush()
    membros = {m.chave: m for m in s.scalars(select(Membro).where(Membro.chave.is_not(None)))}
    gravados, sem_par = 0, []
    for l in linhas:
        m = membros.get(_chave(str(l["nome"]), l["nascimento"]))
        if m is None:
            sem_par.append(str(l["nome"]))
            continue
        meses = max(0, min(12, int(l["meses"] or 0)))
        reg = s.scalar(select(FidelidadeMembro).filter_by(membro_id=m.id, periodo=periodo, tipo=tipo))
        if reg is None:
            reg = FidelidadeMembro(membro_id=m.id, periodo=periodo, tipo=tipo, meses=meses)
            s.add(reg)
        reg.meses, reg.lote_id = meses, lote.id
        gravados += 1
    lote.resumo = f"{tipo} {periodo}: {gravados} membros, {len(sem_par)} sem par"
    s.commit()
    return gravados, sem_par


# ---------------- consultas ----------------

def ultimo_periodo(s: Session, tipo: str = "dizimo") -> str | None:
    return s.scalar(select(func.max(FidelidadeMembro.periodo)).where(FidelidadeMembro.tipo == tipo))


def _registros(s: Session, periodo: str, tipo: str, igreja_id: int | None):
    q = (select(FidelidadeMembro, Membro).join(Membro, Membro.id == FidelidadeMembro.membro_id)
         .where(FidelidadeMembro.periodo == periodo, FidelidadeMembro.tipo == tipo, Membro.e_membro))
    if igreja_id:
        q = q.where(Membro.igreja_id == igreja_id)
    return list(s.execute(q))


def dados_por_igreja(s: Session, igreja_id: int | None = None, tipo: str = "dizimo") -> dict:
    """Faixas por igreja e, dentro de cada igreja, por classificação do ACMS (só contagens, nunca valores)."""
    periodo = ultimo_periodo(s, tipo)
    igrejas = {i.id: i.nome for i in s.scalars(select(Igreja))}
    d = {"tipo": tipo, "periodo": periodo, "onde": igrejas.get(igreja_id, "distrito") if igreja_id else "distrito",
         "igrejas": [], "distrito": None}
    if periodo is None:
        return d
    por: dict[str, dict[str, list[int]]] = {}
    for f, m in _registros(s, periodo, tipo, igreja_id):
        por.setdefault(igrejas.get(m.igreja_id, "sem igreja"), {}).setdefault(_classe(m), []).append(f.meses)
    todos = []
    for igreja in sorted(por, key=lambda n: -sum(len(v) for v in por[n].values())):
        cls = por[igreja]
        meses = [x for v in cls.values() for x in v]
        todos += meses
        d["igrejas"].append({"nome": igreja, **contar(meses),
                             "classes": [{"classe": rot, **contar(cls[rot])}
                                         for _, rot in CLASSES + (("", "Sem classificação"),) if rot in cls]})
    if not igreja_id and len(por) > 1:
        d["distrito"] = contar(todos)
    return d


def por_igreja(s: Session, igreja_id: int | None = None, tipo: str = "dizimo") -> str:
    return fidelidade_whatsapp.por_igreja(dados_por_igreja(s, igreja_id, tipo))


def dados_pessoa(s: Session, nome: str, tipo: str | None = None) -> dict:
    """Só a pessoa pedida. Com mais de um nome parecido, só os nomes para escolher, sem dado de ninguém."""
    achados = [m for m in buscar_por_nome(s, nome) if m.e_membro]
    d = {"pedido": nome, "achados": len(achados), "opcoes": [], "pessoa": None, "registros": []}
    igrejas = {i.id: i.nome for i in s.scalars(select(Igreja))}
    if len(achados) > 1:
        d["opcoes"] = [{"nome": m.nome, "igreja": igrejas.get(m.igreja_id, "")} for m in achados[:10]]
    if len(achados) != 1:
        return d
    m = achados[0]
    d["pessoa"] = {"nome": m.nome, "igreja": igrejas.get(m.igreja_id, "") if m.igreja_id else "",
                   "classe": _classe(m)}
    from assessor.mordomia import contribuicoes
    for t in ([tipo] if tipo else list(TIPOS)):
        p = ultimo_periodo(s, t)
        reg = s.scalar(select(FidelidadeMembro).filter_by(membro_id=m.id, periodo=p, tipo=t)) if p else None
        mensal = contribuicoes.mensal(s, m.id, t)  # 🔒 mês e valor (pedido do pastor, 28/10/2026)
        if reg is not None or mensal:
            meses = reg.meses if reg is not None else sum(1 for x in mensal if x["valor"])
            d["registros"].append({"tipo": t, "periodo": p if reg is not None else None, "meses": meses,
                                   "categoria": categoria(meses),
                                   "mensal": [{"periodo": x["periodo"],
                                               "valor": None if x["valor"] is None else str(x["valor"])}
                                              for x in mensal]})
    return d


def pessoa(s: Session, nome: str, tipo: str | None = None) -> str:
    return fidelidade_whatsapp.pessoa(dados_pessoa(s, nome, tipo))


def main(argv: list[str]) -> None:
    from assessor.db import SessionLocal

    periodo = next((a.split("=", 1)[1] for a in argv if a.startswith("--periodo=")), None)
    tipo = next((a.split("=", 1)[1] for a in argv if a.startswith("--tipo=")), "dizimo")
    if not periodo:
        sys.exit("Informe --periodo=AAAA-MM (último mês da janela de 12 meses do relatório).")
    with SessionLocal() as s:
        n, sem_par = importar(s, ler_linhas(argv[0]), periodo, tipo, arquivo=argv[0])
    print(f"{n} membros gravados ({tipo}, {periodo}). Sem par no cadastro: {len(sem_par)}")


if __name__ == "__main__":
    main(sys.argv[1:])
