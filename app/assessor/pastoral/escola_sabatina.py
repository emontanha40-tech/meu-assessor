"""Escola Sabatina a partir do relatório de Presença do Minha ES (es.minhaes.org → Relatórios → Presença → Excel).

O "Excel" do Minha ES é uma tabela HTML com: Nível/Aluno, Email, Telefone, Bat., Tem Lição, Assinat., Discip.,
Discip. Ativo, Est. Bib., Am.Fé, Perc. O sistema repete cada pessoa numa segunda linha zerada; fica a linha com
maior presença. E-mail e telefone não são guardados aqui (o contato vem do ACMS).

As funções `dados_*` devolvem só dados (para o aplicativo); o texto do grupo é montado em
`escola_sabatina_whatsapp.py`.

Uso (dentro do container):
    python -m assessor.pastoral.escola_sabatina /app/dados/es/presenca-2026-09.xls --periodo=2026-09 --igreja="Cornélio Procópio"
"""
import sys
from collections import Counter
from datetime import date
from html.parser import HTMLParser
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from assessor.comum import buscar_por_nome, normalizar as normalizar_titulo
from assessor.models import FidelidadeMembro, Igreja, IndicadorValor, LoteImportacao, Membro, PresencaES
from assessor.pastoral import escola_sabatina_whatsapp

COLUNAS = ("nome", "email", "telefone", "batizado", "tem_licao", "assinatura", "discipulando", "discipulado_ativo",
           "estudo_biblico", "amigo_fe", "presenca")


class _Tabela(HTMLParser):
    def __init__(self):
        super().__init__()
        self.linhas: list[list[str]] = []
        self._linha: list[str] | None = None
        self._celula: list[str] = []
        self._dentro = False

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self._linha = []
        elif tag in ("td", "th"):
            self._dentro, self._celula = True, []

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self._linha is not None:
            self._linha.append("".join(self._celula).strip())
            self._dentro = False
        elif tag == "tr" and self._linha is not None:
            self.linhas.append(self._linha)
            self._linha = None

    def handle_data(self, data):
        if self._dentro:
            self._celula.append(data)


def ler(caminho: str | Path) -> list[dict]:
    """Uma linha por pessoa (a de maior presença), sem e-mail nem telefone."""
    p = _Tabela()
    p.feed(Path(caminho).read_text(encoding="utf-8", errors="ignore"))
    por_nome: dict[str, dict] = {}
    for cel in p.linhas:
        if len(cel) != len(COLUNAS) or cel[0] in ("Nível/Aluno", ""):
            continue
        d = dict(zip(COLUNAS, cel))
        reg = {"nome": d["nome"], "presenca": int(d["presenca"].rstrip("%") or 0)}
        for k in COLUNAS[3:10]:
            reg[k] = d[k].strip().lower() == "sim"
        atual = por_nome.get(d["nome"])
        if atual is None or reg["presenca"] > atual["presenca"]:
            por_nome[d["nome"]] = reg
    return list(por_nome.values())


def _membro_unico(s: Session, nome: str, igreja_id: int | None) -> Membro | None:
    alvo = normalizar_titulo(nome)
    achados = [m for m in s.scalars(select(Membro)) if normalizar_titulo(m.nome) == alvo]
    if igreja_id and len(achados) > 1:
        achados = [m for m in achados if m.igreja_id == igreja_id]
    return achados[0] if len(achados) == 1 else None


def importar(s: Session, linhas: list[dict], periodo: str, igreja: str, arquivo: str = "") -> tuple[int, int]:
    """Grava/atualiza o mês. Devolve (pessoas, ligadas ao cadastro)."""
    ig = s.scalar(select(Igreja).where(Igreja.nome == igreja))
    if ig is None:
        raise ValueError(f"igreja não encontrada: {igreja}")
    lote = LoteImportacao(fonte="minhaes_presenca", referencia=date.today(), arquivo=str(arquivo)[:255])
    s.add(lote)
    s.flush()
    ligadas = 0
    for l in linhas:
        m = _membro_unico(s, l["nome"], ig.id)
        reg = s.scalar(select(PresencaES).filter_by(nome=l["nome"], periodo=periodo))
        if reg is None:
            reg = PresencaES(nome=l["nome"][:160], periodo=periodo)
            s.add(reg)
        reg.membro_id, reg.igreja_id, reg.lote_id = (m.id if m else None), ig.id, lote.id
        for k in ("presenca", "batizado", "tem_licao", "assinatura", "discipulando", "discipulado_ativo",
                  "estudo_biblico", "amigo_fe"):
            setattr(reg, k, l[k])
        ligadas += m is not None
    lote.resumo = f"{igreja} {periodo}: {len(linhas)} pessoas, {ligadas} ligadas ao cadastro"
    s.commit()
    return len(linhas), ligadas


# ---------------- consultas ----------------

def ultimo_periodo(s: Session, igreja_id: int | None = None) -> str | None:
    q = select(func.max(PresencaES.periodo))
    if igreja_id:
        q = q.where(PresencaES.igreja_id == igreja_id)
    return s.scalar(q)


def _pelo_powerbi(s: Session, igreja: Igreja | None) -> dict | None:
    """Presença e participação da igreja (pela ligação com o cadastro) ou do distrito (None) no Integrados."""
    q = select(IndicadorValor).where(IndicadorValor.boletim == "bim", IndicadorValor.fonte == "oficial",
                                     IndicadorValor.indicador.in_(("presenca_es", "participacao_es")))
    q = q.where(IndicadorValor.igreja_id == igreja.id) if igreja else q.where(IndicadorValor.escopo == "distrito")
    vals = list(s.scalars(q))
    if not vals:
        return None
    periodo = max(v.periodo for v in vals)
    por = {v.indicador: v.valor for v in vals if v.periodo == periodo}
    return {"tipo": "igreja_powerbi", "igreja": igreja.nome if igreja else "", "periodo": periodo,
            "presenca": por.get("presenca_es"), "participacao": por.get("participacao_es")}


def _distrito_por_igreja(s: Session) -> dict | None:
    """Presença e participação de cada igreja (Power BI) e, onde houver, a lista do Minha ES."""
    vals = list(s.scalars(select(IndicadorValor).where(
        IndicadorValor.boletim == "bim", IndicadorValor.fonte == "oficial",
        IndicadorValor.indicador.in_(("presenca_es", "participacao_es")))))
    if not vals:
        return None
    periodo = max(v.periodo for v in vals)
    por: dict[str, dict[str, float | None]] = {}
    for v in vals:
        if v.periodo == periodo:
            por.setdefault(v.igreja, {})[v.indicador] = v.valor
    dist = por.pop("", {})
    return {"tipo": "distrito_powerbi", "periodo": periodo,
            "distrito": {"presenca": dist.get("presenca_es"), "participacao": dist.get("participacao_es")},
            "igrejas": [{"nome": n, "presenca": por[n].get("presenca_es"), "participacao": por[n].get("participacao_es")}
                        for n in sorted(por, key=lambda n: (-(por[n].get("presenca_es") or 0), n))],
            "com_lista": sorted({s.get(Igreja, i).nome for i in s.scalars(select(PresencaES.igreja_id).distinct())
                                 if i})}


def dados_resumo(s: Session, igreja_id: int | None) -> dict:
    """A Escola Sabatina de uma igreja ou do distrito, só dados. "tipo" diz de onde veio: lista do Minha ES,
    números do Power BI (igreja ou distrito por igreja) ou sem dados."""
    if igreja_id is None and (por_igreja := _distrito_por_igreja(s)):
        return por_igreja
    periodo = ultimo_periodo(s, igreja_id)
    if periodo is None:
        igreja = s.get(Igreja, igreja_id) if igreja_id else None
        return _pelo_powerbi(s, igreja) or {"tipo": "sem_dados", "onde": igreja.nome if igreja else "o distrito"}
    q = select(PresencaES).where(PresencaES.periodo == periodo)
    if igreja_id:
        q = q.where(PresencaES.igreja_id == igreja_id)
    regs = list(s.scalars(q))
    faixas = Counter(r.presenca for r in regs)
    return {"tipo": "minhaes", "periodo": periodo,
            "igrejas": sorted({s.get(Igreja, r.igreja_id).nome for r in regs if r.igreja_id}),
            "matriculados": len(regs), "batizados": sum(r.batizado for r in regs),
            "interessados": sum(not r.batizado for r in regs), "vieram": sum(1 for r in regs if r.presenca > 0),
            "faixas": {str(k): faixas[k] for k in (100, 75, 50, 25, 0)},
            "com_licao": sum(r.tem_licao for r in regs), "assinatura": sum(r.assinatura for r in regs),
            "amigo_fe": sum(r.amigo_fe for r in regs), "discipulando": sum(r.discipulando for r in regs),
            "estudo_biblico": sum(r.estudo_biblico for r in regs),
            "sem_ligacao": sum(1 for r in regs if r.membro_id is None)}


def resumo_igreja(s: Session, igreja_id: int | None) -> str:
    return escola_sabatina_whatsapp.resumo(dados_resumo(s, igreja_id))


def dados_pessoa(s: Session, nome: str) -> dict:
    """Só a pessoa pedida (dado restrito). Com mais de um nome parecido, só os nomes para escolher."""
    periodo = ultimo_periodo(s)
    d = {"pedido": nome, "periodo": periodo, "achados": 0, "opcoes": [], "pessoa": None}
    if periodo is None:
        return d
    ids = {m.id for m in buscar_por_nome(s, nome)}
    regs = [r for r in s.scalars(select(PresencaES).where(PresencaES.periodo == periodo))
            if r.membro_id in ids or all(t in normalizar_titulo(r.nome) for t in normalizar_titulo(nome).split())]
    d["achados"] = len(regs)
    if len(regs) > 1:
        d["opcoes"] = [r.nome for r in regs[:10]]
    elif regs:
        r = regs[0]
        d["pessoa"] = {"nome": r.nome, "presenca": r.presenca, "tem_licao": r.tem_licao, "assinatura": r.assinatura,
                       "discipulando": r.discipulando, "estudo_biblico": r.estudo_biblico, "amigo_fe": r.amigo_fe}
    return d


def pessoa(s: Session, nome: str) -> str:
    return escola_sabatina_whatsapp.pessoa(dados_pessoa(s, nome))


def dados_revisar_classificacao(s: Session, igreja_id: int | None) -> dict:
    """Quem está fora de "Frequente" no ACMS mas vem à ES e/ou dizima com regularidade (candidatos a revisar)."""
    periodo_es = ultimo_periodo(s, igreja_id)
    p_fid = s.scalar(select(func.max(FidelidadeMembro.periodo)).where(FidelidadeMembro.tipo == "dizimo"))
    q = select(Membro).where(Membro.e_membro, ~Membro.classificacao.like("1.%"))
    if igreja_id:
        q = q.where(Membro.igreja_id == igreja_id)
    igrejas = {i.id: i.nome for i in s.scalars(select(Igreja))}
    candidatos = []
    for m in s.scalars(q.order_by(Membro.nome)):
        es = s.scalar(select(PresencaES).filter_by(membro_id=m.id, periodo=periodo_es)) if periodo_es else None
        fid = s.scalar(select(FidelidadeMembro).filter_by(membro_id=m.id, periodo=p_fid, tipo="dizimo")) \
            if p_fid else None
        vem = es is not None and es.presenca >= 50
        dizima = fid is not None and fid.meses >= 4
        if vem or dizima:
            candidatos.append({"nome": m.nome, "igreja": igrejas.get(m.igreja_id, ""),
                               "situacao": m.classificacao.split(". ", 1)[-1] or "sem classificação",
                               "es_presenca": es.presenca if vem else None, "dizimo_meses": fid.meses if dizima else None})
    return {"onde": igrejas.get(igreja_id) if igreja_id else "distrito", "por_igreja": igreja_id is None,
            "candidatos": candidatos}


def revisar_classificacao(s: Session, igreja_id: int | None) -> str:
    return escola_sabatina_whatsapp.revisar_classificacao(dados_revisar_classificacao(s, igreja_id))


def main(argv: list[str]) -> None:
    from assessor.db import SessionLocal

    periodo = next((a.split("=", 1)[1] for a in argv if a.startswith("--periodo=")), None)
    igreja = next((a.split("=", 1)[1] for a in argv if a.startswith("--igreja=")), None)
    if not periodo or not igreja:
        sys.exit("Informe --periodo=AAAA-MM e --igreja=\"Nome da igreja\".")
    with SessionLocal() as s:
        n, ligadas = importar(s, ler(argv[0]), periodo, igreja, argv[0])
    print(f"{n} pessoas importadas, {ligadas} ligadas ao cadastro do ACMS.")


if __name__ == "__main__":
    main(sys.argv[1:])
