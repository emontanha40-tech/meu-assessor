"""Valores mensais de dízimo e oferta por membro (pedido do pastor, 28/10/2026) — dado 🔒 máximo.

Regras: o valor é gravado CIFRADO; só é aberto na resposta individual que o pastor pede ("fidelidade da Maria",
"oferta do João"); nunca vai para listas, rankings, relatórios, PDFs, alertas, logs ou para a IA externa; cada
consulta fica na auditoria (quem chama: fidelidade.dados_pessoa, que já é restrita).

O relatório mensal vem do ACMS (o pastor exporta; nada de login automático). Como o formato exato ainda não foi
visto, a leitura aceita os dois jeitos comuns de planilha:
- "um mês por linha": colunas de nome, nascimento, mês (ou data) e valor — e, se houver, tipo/fundo;
- "um mês por coluna": colunas de nome, nascimento e uma coluna por mês (jan/2026, 2026-01, Janeiro…);
- o "Relatório Anual de Dizimistas e Ofertantes" do ACMS (Entradas), exportado em Excel: colunas "Nome da Igreja",
  "Nome" e M01…M12 = os 12 meses que terminam no Período escolhido (M12 = o próprio Período). Gerar um com só
  "1-Dízimo" marcado (tipo dizimo) e outro com as ofertas (tipo oferta), igreja por igreja.

Importar: python -m assessor.mordomia.contribuicoes <arquivo.xlsx|csv> --tipo=dizimo|oferta [--periodo=AAAA-MM]
"""
import csv
import re
import sys
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from assessor import seguranca
from assessor.comum import MESES, normalizar
from assessor.models import ContribuicaoMensal, LoteImportacao, Membro

TIPOS = ("dizimo", "oferta")
MESES_NORM = [normalizar(m) for m in MESES]


def _periodo(valor) -> str | None:
    """'2026-01', '01/2026', 'jan/2026', 'Janeiro 2026', datas → 'AAAA-MM'."""
    if isinstance(valor, (datetime, date)):
        return f"{valor.year}-{valor.month:02d}"
    t = str(valor or "").strip().lower()  # números como vieram ("09/2026"); a normalização tiraria a barra
    if m := re.search(r"\b(20\d\d)\s*[-/ ]\s*(\d{1,2})\b", t):
        return f"{m.group(1)}-{int(m.group(2)):02d}"
    if m := re.search(r"\b(\d{1,2})\s*[-/ ]\s*(20\d\d)\b", t):
        return f"{m.group(2)}-{int(m.group(1)):02d}"
    if m := re.search(r"\b(\d{1,2})[-/](\d{1,2})[-/](20\d\d)\b", t):  # 15/01/2026 → mês da data
        return f"{m.group(3)}-{int(m.group(2)):02d}"
    t = normalizar(t)  # nomes de mês sem acento ("março" → "marco")
    ano = re.search(r"\b(20\d\d)\b", t)
    for n, mes in enumerate(MESES_NORM, start=1):
        if ano and (re.search(rf"\b{mes}\b", t) or re.search(rf"\b{mes[:3]}\b", t)):
            return f"{ano.group(1)}-{n:02d}"
    return None


def _valor(v) -> Decimal | None:
    if v is None or v == "":
        return None
    if isinstance(v, (int, float, Decimal)):
        return Decimal(str(v)).quantize(Decimal("0.01"))
    t = re.sub(r"[^\d,.\-]", "", str(v))
    if "," in t:  # 1.234,56 (padrão brasileiro)
        t = t.replace(".", "").replace(",", ".")
    try:
        return Decimal(t).quantize(Decimal("0.01"))
    except InvalidOperation:
        return None


def _tipo(texto: str, padrao: str) -> str:
    t = normalizar(texto or "")
    return "oferta" if "ofert" in t else "dizimo" if "dizim" in t else padrao


def _coluna(cab: list[str], *chaves: str, fora: tuple = ()) -> int | None:
    """A primeira coluna que tem a palavra mais importante (na ordem das chaves), sem repetir as já usadas."""
    for k in chaves:
        for i, c in enumerate(cab):
            if i not in fora and k in normalizar(c):
                return i
    return None


def _menos_meses(periodo: str, n: int) -> str:
    ano, mes = map(int, periodo.split("-"))
    total = ano * 12 + (mes - 1) - n
    return f"{total // 12}-{total % 12 + 1:02d}"


def ler(caminho: str | Path, tipo_padrao: str = "dizimo", periodo_final: str | None = None) -> list[dict]:
    """Linhas {nome, nascimento, igreja, periodo, tipo, valor}, a partir do relatório mensal (xlsx ou csv)."""
    caminho = Path(caminho)
    if caminho.suffix.lower() == ".xlsx":
        import openpyxl
        linhas = [list(r) for r in openpyxl.load_workbook(caminho, read_only=True).active.iter_rows(values_only=True)]
    else:
        texto = caminho.read_text(encoding="utf-8-sig")
        sep = ";" if texto.count(";") > texto.count(",") else ","
        linhas = list(csv.reader(texto.splitlines(), delimiter=sep))
    linhas = [l for l in linhas if any(c not in (None, "") for c in l)]
    cab = [str(c or "").strip() for c in linhas[0]]
    i_igreja = _coluna(cab, "nome da igreja", "igreja")
    i_nome = _coluna(cab, "member name", "nome do membro", "nome", fora=(i_igreja,))
    i_nasc = _coluna(cab, "nascimento")
    if i_nome is None:
        raise ValueError("não achei a coluna do nome da pessoa no relatório")
    colunas_mes = {i: p for i, c in enumerate(cab) if i not in (i_nome, i_nasc) and (p := _periodo(c))}
    relativas = {i: int(c[1:]) for i, c in enumerate(cab) if re.fullmatch(r"M\d{2}", c)}  # ACMS: M01…M12
    if relativas:
        if not periodo_final:
            raise ValueError("relatório do ACMS com M01…M12: informe o Período usado (--periodo=AAAA-MM)")
        colunas_mes = {i: _menos_meses(periodo_final, 12 - n) for i, n in relativas.items()}
    out = []
    if colunas_mes:  # um mês por coluna
        for l in linhas[1:]:
            for i, p in colunas_mes.items():
                if (v := _valor(l[i] if i < len(l) else None)) is not None:
                    out.append({"nome": l[i_nome], "nascimento": l[i_nasc] if i_nasc is not None else None,
                                "igreja": l[i_igreja] if i_igreja is not None else None,
                                "periodo": p, "tipo": tipo_padrao, "valor": v})
        return [o for o in out if o["valor"] > 0]
    usadas = (i_nome, i_nasc)
    i_mes = _coluna(cab, "mes", "competencia", "periodo", "data do lancamento", "data", fora=usadas)
    i_val = _coluna(cab, "valor", fora=usadas)
    i_tipo = _coluna(cab, "tipo", "fundo", "categoria", "fund", fora=usadas)
    if i_mes is None or i_val is None:
        raise ValueError("não achei as colunas de mês e valor (nem uma coluna por mês) no relatório")
    for l in linhas[1:]:
        p, v = _periodo(l[i_mes]), _valor(l[i_val])
        if p and v is not None and l[i_nome]:
            out.append({"nome": l[i_nome], "nascimento": l[i_nasc] if i_nasc is not None else None,
                        "igreja": l[i_igreja] if i_igreja is not None else None, "periodo": p,
                        "tipo": _tipo(str(l[i_tipo]) if i_tipo is not None else "", tipo_padrao), "valor": v})
    return out


def importar(s: Session, linhas: list[dict], arquivo: str = "") -> tuple[int, list[str]]:
    """Grava (cifrado) a soma do mês por pessoa e tipo. Devolve (gravados, nomes sem par no cadastro)."""
    from assessor.mordomia.fidelidade import _chave
    lote = LoteImportacao(fonte="acms_contrib", referencia=date.today(), arquivo=str(arquivo)[:255])
    s.add(lote)
    s.flush()
    from assessor.models import Igreja
    membros = {m.chave: m for m in s.scalars(select(Membro).where(Membro.chave.is_not(None)))}
    igrejas = {i.id: normalizar(i.nome) for i in s.scalars(select(Igreja))}
    por_nome = {}
    for m in s.scalars(select(Membro)):
        por_nome.setdefault(normalizar(m.nome), []).append(m)
    somas: dict[tuple[int, str, str], Decimal] = {}
    sem_par = []
    for l in linhas:
        m = membros.get(_chave(str(l["nome"]), l["nascimento"])) if l["nascimento"] else None
        if m is None:  # sem nascimento no relatório: nome único no cadastro (ou único naquela igreja)
            mesmos = por_nome.get(normalizar(str(l["nome"])), [])
            if len(mesmos) > 1 and l.get("igreja"):
                mesmos = [x for x in mesmos if igrejas.get(x.igreja_id) == normalizar(str(l["igreja"]))]
            m = mesmos[0] if len(mesmos) == 1 else None
        if m is None:
            sem_par.append(str(l["nome"]))
            continue
        chave = (m.id, l["periodo"], l["tipo"])
        somas[chave] = somas.get(chave, Decimal(0)) + l["valor"]
    for (mid, periodo, tipo), total in somas.items():
        reg = s.scalar(select(ContribuicaoMensal).filter_by(membro_id=mid, periodo=periodo, tipo=tipo))
        if reg is None:
            reg = ContribuicaoMensal(membro_id=mid, periodo=periodo, tipo=tipo, valor_cifrado="")
            s.add(reg)
        reg.valor_cifrado, reg.lote_id = seguranca.cifrar(str(total)), lote.id
    lote.resumo = f"contribuições mensais: {len(somas)} meses gravados, {len(set(sem_par))} nomes sem par"  # sem valores
    s.commit()
    return len(somas), sorted(set(sem_par))


def mensal(s: Session, membro_id: int, tipo: str, meses: int = 12) -> list[dict]:
    """🔒 Os últimos `meses` meses (até o mais recente importado) de UMA pessoa, com o valor aberto.
    Mês sem lançamento aparece com valor None. Só para a resposta individual que o pastor pediu."""
    regs = {r.periodo: r for r in s.scalars(select(ContribuicaoMensal).filter_by(membro_id=membro_id, tipo=tipo))}
    if not regs:
        return []
    # a janela termina no mês mais recente importado (o Período do relatório), igual para todos — não no último
    # lançamento da pessoa (senão quem parou de contribuir apareceria com meses antigos)
    ultimo = s.scalar(select(func.max(ContribuicaoMensal.periodo)).where(ContribuicaoMensal.tipo == tipo))
    ano, mes = map(int, ultimo.split("-"))
    out = []
    for _ in range(meses):
        p = f"{ano}-{mes:02d}"
        out.append({"periodo": p, "valor": Decimal(seguranca.decifrar(regs[p].valor_cifrado)) if p in regs else None})
        ano, mes = (ano - 1, 12) if mes == 1 else (ano, mes - 1)
    return list(reversed(out))


def main(argv: list[str]) -> None:
    from assessor.db import SessionLocal
    arquivos = [a for a in argv if not a.startswith("--")]
    tipo = next((a.split("=", 1)[1] for a in argv if a.startswith("--tipo=")), "dizimo")
    periodo = next((a.split("=", 1)[1] for a in argv if a.startswith("--periodo=")), None)
    if len(arquivos) != 1 or tipo not in TIPOS:
        print(__doc__)
        return
    linhas = ler(arquivos[0], tipo, periodo)
    with SessionLocal() as s:
        gravados, sem_par = importar(s, linhas, arquivos[0])
    print(f"{gravados} meses gravados (cifrados). Sem par no cadastro: {len(sem_par)}")  # nunca imprime valores


if __name__ == "__main__":
    main(sys.argv[1:])
