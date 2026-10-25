"""Fidelidade no dízimo e na oferta (relatório "Fidelidade da Igreja" do ACMS), por igreja e por pessoa.

O que se guarda e se mostra é a REGULARIDADE: em quantos dos últimos 12 meses houve lançamento identificado.
Valores em dinheiro nunca entram aqui. Faixas do próprio ACMS: 4 a 12 meses (regular), 1 a 3 (ocasional), zero.
"Fidelidade" é o nome do relatório oficial do ACMS; não é avaliação espiritual de ninguém.

Proteção: as respostas começam com MARCA_RESTRITA, e o histórico enviado à IA externa troca esse texto por
"[dado restrito]". Cada consulta fica na auditoria.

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

from assessor.anp.extracao import normalizar_titulo
from assessor.indicadores.lembrete import MESES
from assessor.models import FidelidadeMembro, Igreja, LoteImportacao, Membro

MARCA_RESTRITA = "🔒"
TIPOS = {"dizimo": "dízimo", "oferta": "oferta"}
NO_NA = {"dizimo": "no dízimo", "oferta": "na oferta"}
CLASSES = (("1.", "Frequente"), ("2.", "Não frequente"), ("3.", "A transferir"), ("5.", "A resgatar"))


def _faixa(meses: int) -> str:
    return "regular (4 a 12 meses)" if meses >= 4 else "ocasional (1 a 3 meses)" if meses >= 1 else "sem registro"


def _janela(periodo: str) -> str:
    ano, mes = map(int, periodo.split("-"))
    ini_mes, ini_ano = (mes % 12) + 1, ano - 1 if mes < 12 else ano
    return f"{MESES[ini_mes - 1][:3]}/{str(ini_ano)[2:]} a {MESES[mes - 1][:3]}/{str(ano)[2:]}"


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


def _linha(c: Counter, total: int) -> str:
    pct = round(100 * c["r"] / total) if total else 0
    return f"{c['r']} regulares ({pct}%) · {c['o']} ocasionais · {c['z']} sem registro · de {total}"


def por_igreja(s: Session, igreja_id: int | None = None, tipo: str = "dizimo") -> str:
    """Faixas por igreja e, dentro de cada igreja, por classificação do ACMS (só contagens)."""
    periodo = ultimo_periodo(s, tipo)
    if periodo is None:
        return f"Ainda não tenho os dados de fidelidade {NO_NA[tipo]}. Eles vêm do relatório do ACMS."
    regs = _registros(s, periodo, tipo, igreja_id)
    igrejas = {i.id: i.nome for i in s.scalars(select(Igreja))}
    por: dict[str, dict[str, Counter]] = {}
    for f, m in regs:
        faixa = "r" if f.meses >= 4 else "o" if f.meses >= 1 else "z"
        por.setdefault(igrejas.get(m.igreja_id, "sem igreja"), {}).setdefault(_classe(m), Counter())[faixa] += 1
    onde = igrejas.get(igreja_id, "distrito") if igreja_id else "distrito"
    linhas = [f"{MARCA_RESTRITA} *Fidelidade {NO_NA[tipo]} — {onde}* ({_janela(periodo)}, ACMS)"]
    total_geral = Counter()
    for igreja in sorted(por, key=lambda n: -sum(sum(c.values()) for c in por[n].values())):
        cls = por[igreja]
        soma = sum(cls.values(), Counter())
        total_geral += soma
        linhas.append(f"\n⛪ *{igreja}*: {_linha(soma, sum(soma.values()))}")
        for _, rot in CLASSES + (("", "Sem classificação"),):
            if rot in cls:
                linhas.append(f"   • {rot}: {_linha(cls[rot], sum(cls[rot].values()))}")
    if not igreja_id and len(por) > 1:
        linhas.append(f"\n*Distrito*: {_linha(total_geral, sum(total_geral.values()))}")
    linhas.append("\n_Regular = lançamento identificado em 4 a 12 dos 12 meses (régua do ACMS e do 7Mount). "
                  "Sem valores._")
    return "\n".join(linhas)


def pessoa(s: Session, nome: str, tipo: str | None = None) -> str:
    """Só a pessoa pedida. Com mais de um nome parecido, pergunta qual — sem mostrar dado de ninguém."""
    from assessor.agentes.membros import buscar_por_nome  # import tardio: evita ciclo

    achados = [m for m in buscar_por_nome(s, nome) if m.e_membro]
    if not achados:
        return f"Não achei ninguém com \"{nome}\" no cadastro."
    if len(achados) > 1:
        igrejas = {i.id: i.nome for i in s.scalars(select(Igreja))}
        opcoes = "\n".join(f"• {m.nome} ({igrejas.get(m.igreja_id, '')})" for m in achados[:10])
        mais = f"\n… e mais {len(achados) - 10}. Me diga o sobrenome." if len(achados) > 10 else ""
        return f"Achei {len(achados)} pessoas com \"{nome}\". De qual você quer a fidelidade?\n{opcoes}{mais}"
    m = achados[0]
    igreja = s.get(Igreja, m.igreja_id).nome if m.igreja_id else ""
    linhas = [f"{MARCA_RESTRITA} *{m.nome}* — {igreja} · {_classe(m)}"]
    achou = False
    for t in ([tipo] if tipo else list(TIPOS)):
        p = ultimo_periodo(s, t)
        reg = s.scalar(select(FidelidadeMembro).filter_by(membro_id=m.id, periodo=p, tipo=t)) if p else None
        if reg is not None:
            achou = True
            linhas.append(f"• {TIPOS[t].capitalize()}: *{reg.meses} de 12 meses* ({_janela(p)}) — {_faixa(reg.meses)}")
    if not achou:
        linhas.append("• Sem dado de fidelidade importado para esta pessoa.")
    linhas.append("_Fonte: ACMS, Fidelidade da Igreja. Só regularidade, sem valores._")
    return "\n".join(linhas)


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
