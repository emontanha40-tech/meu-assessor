"""Escola Sabatina a partir do relatório de Presença do Minha ES (es.minhaes.org → Relatórios → Presença → Excel).

O "Excel" do Minha ES é uma tabela HTML com: Nível/Aluno, Email, Telefone, Bat., Tem Lição, Assinat., Discip.,
Discip. Ativo, Est. Bib., Am.Fé, Perc. O sistema repete cada pessoa numa segunda linha zerada; fica a linha com
maior presença. E-mail e telefone não são guardados aqui (o contato vem do ACMS).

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

from assessor.anp.extracao import normalizar_titulo
from assessor.indicadores.lembrete import MESES
from assessor.models import FidelidadeMembro, Igreja, IndicadorValor, LoteImportacao, Membro, PresencaES
from assessor.mordomia.fidelidade import MARCA_RESTRITA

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

def _mes(periodo: str) -> str:
    ano, mes = periodo.split("-")
    return f"{MESES[int(mes) - 1]}/{ano}"


def ultimo_periodo(s: Session, igreja_id: int | None = None) -> str | None:
    q = select(func.max(PresencaES.periodo))
    if igreja_id:
        q = q.where(PresencaES.igreja_id == igreja_id)
    return s.scalar(q)


def _pelo_powerbi(s: Session, igreja: str) -> str | None:
    """Presença e participação da igreja no Integrados (Power BI), quando não há a lista do Minha ES."""
    q = select(IndicadorValor).where(IndicadorValor.boletim == "bim", IndicadorValor.fonte == "oficial",
                                     IndicadorValor.igreja == igreja,
                                     IndicadorValor.indicador.in_(("presenca_es", "participacao_es")))
    vals = list(s.scalars(q))
    if not vals:
        return None
    periodo = max(v.periodo for v in vals)
    por = {v.indicador: v.valor for v in vals if v.periodo == periodo}
    pct = lambda x: "—" if x is None else f"{x:g}%".replace(".", ",")
    return (f"📖 *Escola Sabatina — {igreja or 'distrito'}* ({_mes(periodo)}, Power BI Integrados)\n"
            f"✅ Presença: *{pct(por.get('presenca_es'))}* · Participação: *{pct(por.get('participacao_es'))}*\n"
            f"_A lista por pessoa vem do Minha ES; a conta do pastor abre só Cornélio Procópio._")


def _distrito_por_igreja(s: Session) -> str | None:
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
    pct = lambda x: "—" if x is None else f"{x:g}%".replace(".", ",")
    dist = por.pop("", {})
    linhas = [f"📖 *Escola Sabatina — distrito por igreja* ({_mes(periodo)}, Power BI Integrados)",
              f"Distrito: presença *{pct(dist.get('presenca_es'))}* · participação "
              f"*{pct(dist.get('participacao_es'))}*", "", "_(presença · participação)_"]
    for nome in sorted(por, key=lambda n: -(por[n].get("presenca_es") or 0)):
        linhas.append(f"• {nome}: {pct(por[nome].get('presenca_es'))} · {pct(por[nome].get('participacao_es'))}")
    com_lista = sorted({s.get(Igreja, i).nome for i in s.scalars(select(PresencaES.igreja_id).distinct()) if i})
    if com_lista:
        linhas.append(f"\n📋 Lista por pessoa (Minha ES): {', '.join(com_lista)}. Peça \"Escola Sabatina de "
                      f"{com_lista[0]}\" para o detalhe.")
    return "\n".join(linhas)


def resumo_igreja(s: Session, igreja_id: int | None) -> str:
    if igreja_id is None and (por_igreja := _distrito_por_igreja(s)):
        return por_igreja
    periodo = ultimo_periodo(s, igreja_id)
    if periodo is None:
        onde = s.get(Igreja, igreja_id).nome if igreja_id else "o distrito"
        return (_pelo_powerbi(s, onde if igreja_id else "")
                or f"Ainda não tenho a Escola Sabatina de {onde}. Ela vem do relatório de Presença do Minha ES.")
    q = select(PresencaES).where(PresencaES.periodo == periodo)
    if igreja_id:
        q = q.where(PresencaES.igreja_id == igreja_id)
    regs = list(s.scalars(q))
    igrejas = sorted({s.get(Igreja, r.igreja_id).nome for r in regs if r.igreja_id})
    faixas = Counter(r.presenca for r in regs)
    n = len(regs)
    alguma = sum(1 for r in regs if r.presenca > 0)
    linhas = [f"📖 *Escola Sabatina — {', '.join(igrejas)}* ({_mes(periodo)}, Minha ES)",
              f"👥 {n} matriculados ({sum(r.batizado for r in regs)} batizados, "
              f"{sum(not r.batizado for r in regs)} interessados)",
              f"✅ Presença no mês: {alguma} vieram ao menos uma vez ({round(100 * alguma / n) if n else 0}%) · "
              f"todos os sábados: {faixas[100]} · 3/4: {faixas[75]} · metade: {faixas[50]} · 1/4: {faixas[25]} · "
              f"nenhum: {faixas[0]}",
              f"📘 Com lição: {sum(r.tem_licao for r in regs)} · assinatura: {sum(r.assinatura for r in regs)} · "
              f"amigo de fé: {sum(r.amigo_fe for r in regs)}",
              f"🤝 Discipulando: {sum(r.discipulando for r in regs)} · estudo bíblico: "
              f"{sum(r.estudo_biblico for r in regs)}"]
    if not any(r.discipulando or r.estudo_biblico for r in regs):
        linhas.append("⚠️ Ninguém marcado como discipulando ou com estudo bíblico no mês: confira se os professores "
                      "lançaram esses relatos no cartão/quiz.")
    sem_ligacao = sum(1 for r in regs if r.membro_id is None)
    if sem_ligacao:
        linhas.append(f"_{sem_ligacao} nomes do Minha ES não batem com o cadastro do ACMS (interessados ou grafia "
                      "diferente)._")
    return "\n".join(linhas)


def pessoa(s: Session, nome: str) -> str:
    from assessor.agentes.membros import buscar_por_nome  # import tardio: evita ciclo

    periodo = ultimo_periodo(s)
    if periodo is None:
        return "Ainda não tenho dados da Escola Sabatina."
    ids = {m.id for m in buscar_por_nome(s, nome)}
    regs = [r for r in s.scalars(select(PresencaES).where(PresencaES.periodo == periodo))
            if r.membro_id in ids or all(t in normalizar_titulo(r.nome) for t in normalizar_titulo(nome).split())]
    if not regs:
        return f"Não achei \"{nome}\" na Escola Sabatina de {_mes(periodo)}."
    if len(regs) > 1:
        return (f"Achei {len(regs)} pessoas com \"{nome}\" na Escola Sabatina. De qual?\n"
                + "\n".join(f"• {r.nome}" for r in regs[:10]))
    r = regs[0]
    sim = lambda v: "sim" if v else "não"  # noqa: E731
    return (f"{MARCA_RESTRITA} *{r.nome}* — Escola Sabatina ({_mes(periodo)})\n"
            f"• Presença: *{r.presenca}%* dos sábados · lição: {sim(r.tem_licao)} · assinatura: {sim(r.assinatura)}\n"
            f"• Discipulando: {sim(r.discipulando)} · estudo bíblico: {sim(r.estudo_biblico)} · "
            f"amigo de fé: {sim(r.amigo_fe)}\n_Fonte: Minha ES._")


def revisar_classificacao(s: Session, igreja_id: int | None) -> str:
    """Quem está fora de "Frequente" no ACMS mas vem à ES e/ou dizima com regularidade (candidatos a revisar)."""
    periodo_es = ultimo_periodo(s, igreja_id)
    p_fid = s.scalar(select(func.max(FidelidadeMembro.periodo)).where(FidelidadeMembro.tipo == "dizimo"))
    q = select(Membro).where(Membro.e_membro, ~Membro.classificacao.like("1.%"))
    if igreja_id:
        q = q.where(Membro.igreja_id == igreja_id)
    candidatos = []
    for m in s.scalars(q.order_by(Membro.nome)):
        es = s.scalar(select(PresencaES).filter_by(membro_id=m.id, periodo=periodo_es)) if periodo_es else None
        fid = s.scalar(select(FidelidadeMembro).filter_by(membro_id=m.id, periodo=p_fid, tipo="dizimo")) \
            if p_fid else None
        vem = es is not None and es.presenca >= 50
        dizima = fid is not None and fid.meses >= 4
        if vem or dizima:
            sinais = ([f"ES {es.presenca}%"] if vem else []) + ([f"dízimo {fid.meses}/12"] if dizima else [])
            candidatos.append((m, sinais))
    onde = s.get(Igreja, igreja_id).nome if igreja_id else "distrito"
    if not candidatos:
        return f"Ninguém fora de \"Frequente\" com sinais de frequência em {onde}."
    igrejas = {i.id: i.nome for i in s.scalars(select(Igreja))}
    linhas = [f"{MARCA_RESTRITA} *Revisar classificação — {onde}* ({len(candidatos)} pessoas)",
              "Fora de \"Frequente\" no ACMS, mas vêm à ES (metade dos sábados ou mais) e/ou dizimam 4+ meses:"]
    for m, sinais in candidatos:
        situacao = m.classificacao.split(". ", 1)[-1] or "sem classificação"
        ig = "" if igreja_id else f" ({igrejas.get(m.igreja_id, '')})"
        linhas.append(f"• {m.nome}{ig} · {situacao} · {' · '.join(sinais)}")
    linhas.append("_Se de fato frequentam, atualizar para Frequente no ACMS sobe o indicador de engajados._")
    return "\n".join(linhas)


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
