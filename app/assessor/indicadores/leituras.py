"""Grava a leitura mensal dos boletins do Power BI e monta o resumo para o grupo.

A leitura é feita junto com o pastor (navegador do Claude, conta da igreja) e salva num JSON:

    {"periodo": "2026-09", "boletim": "c1s1", "origem": "Power BI, atualizado em 09/10/2026",
     "distrito": {"geral": {"pontos": 493, "monte": "Monte Nebo", "nivel": 2, "variacao_mes": -19,
                            "variacao_12m": -87, "crescimento": -10.4},
                  "indicadores": {"dizimistas": {"valor": 48, "pessoas": 137, "crescimento": 2.7,
                                                 "pontos": 962, "meta": null}, ...}},
     "igrejas": [{"nome": "Sertaneja", "geral": {...}, "indicadores": {...}}, ...]}

Uso (dentro do container):  python -m assessor.indicadores.leituras arquivo.json [--enviar]
Gravar de novo o mesmo mês substitui os números (não duplica).
"""
import json
import sys

from sqlalchemy import select
from sqlalchemy.orm import Session

from assessor.indicadores.catalogo import BOLETINS, CATALOGO, indicador
from assessor.indicadores.catalogo import pontos as pontos_formula
from assessor.indicadores.lembrete import MESES
from assessor.models import IndicadorValor

CAMPOS = ("valor", "pessoas", "crescimento", "pontos", "meta", "monte", "nivel", "variacao_mes", "variacao_12m")


def _gravar_linha(s: Session, chave: dict, dados: dict, origem: str) -> None:
    linha = s.scalar(select(IndicadorValor).filter_by(**chave))
    if linha is None:
        linha = IndicadorValor(**chave)
        s.add(linha)
    for campo in CAMPOS:
        if campo in dados and dados[campo] is not None:
            setattr(linha, campo, dados[campo])
    linha.origem = origem[:60]


def gravar(s: Session, leitura: dict) -> int:
    periodo, boletim = leitura["periodo"], leitura["boletim"]
    if boletim not in CATALOGO:
        raise ValueError(f"boletim desconhecido: {boletim}")
    origem, n = str(leitura.get("origem", "")), 0
    blocos = [("distrito", "", leitura.get("distrito") or {})]
    blocos += [("igreja", ig["nome"], ig) for ig in leitura.get("igrejas", [])]
    for escopo, igreja, bloco in blocos:
        base = {"periodo": periodo, "boletim": boletim, "escopo": escopo, "igreja": igreja, "fonte": "oficial"}
        if bloco.get("geral"):
            geral = dict(bloco["geral"])
            geral.setdefault("valor", geral.get("pontos"))
            _gravar_linha(s, {**base, "indicador": "geral"}, geral, origem)
            n += 1
        for codigo, dados in (bloco.get("indicadores") or {}).items():
            if indicador(boletim, codigo) is None:
                raise ValueError(f"indicador desconhecido no {boletim}: {codigo}")
            _gravar_linha(s, {**base, "indicador": codigo}, dados, origem)
            n += 1
    s.commit()
    return n


def _mes(periodo: str) -> str:
    ano, mes = periodo.split("-")
    return f"{MESES[int(mes) - 1]}/{ano}"


def _anterior(periodo: str) -> str:
    ano, mes = map(int, periodo.split("-"))
    return f"{ano - 1}-12" if mes == 1 else f"{ano}-{mes - 1:02d}"


def _num(v: float | None, casas: int = 1) -> str:
    if v is None:
        return "—"
    return (f"{v:.{casas}f}".rstrip("0").rstrip(".") if casas else f"{v:.0f}").replace(".", ",")


def _linhas(s: Session, periodo: str, boletim: str, escopo: str) -> list[IndicadorValor]:
    return list(s.scalars(select(IndicadorValor).filter_by(periodo=periodo, boletim=boletim, escopo=escopo,
                                                           fonte="oficial")))


def resumo(s: Session, periodo: str, boletim: str) -> str | None:
    """Texto para o WhatsApp: distrito, cada indicador, onde ganhar pontos e as igrejas."""
    dist = {v.indicador: v for v in _linhas(s, periodo, boletim, "distrito")}
    if not dist:
        return None
    antes = {v.indicador: v for v in _linhas(s, _anterior(periodo), boletim, "distrito")}
    out = [f"📊 *{BOLETINS[boletim]} — {_mes(periodo)}*"]
    if g := dist.get("geral"):
        nivel = f" (nível {g.nivel})" if g.nivel is not None else ""
        partes = [f"*{_num(g.pontos, 0)} pontos*", f"{g.monte}{nivel}" if g.monte else ""]
        if g.variacao_mes is not None:
            partes.append(f"{g.variacao_mes:+d} no mês")
        if g.variacao_12m is not None:
            partes.append(f"{g.variacao_12m:+d} em 12 meses")
        out.append("Distrito: " + " · ".join(p for p in partes if p))
    out.append("")
    calculados: dict[str, int] = {}
    for ind in CATALOGO[boletim]:
        v = dist.get(ind.codigo)
        if v is None:
            continue
        if v.valor is None:
            out.append(f"• {ind.nome}: sem número no boletim")
            continue
        pessoas = f" ({v.pessoas})" if v.pessoas is not None else ""
        pts = f" — {v.pontos} pts" if v.pontos is not None else ""
        if v.pontos is None and (calc := pontos_formula(v.valor, ind)) is not None:
            calculados[ind.codigo] = calc
            pts = f" — ≈{calc} pts (pela fórmula)"
        a = antes.get(ind.codigo)
        if a is not None and a.pontos is not None and v.pontos is not None:
            pts += f" ({v.pontos - a.pontos:+d})"
        meta = ""
        if v.meta is not None and v.valor is not None:
            meta = f" · meta {_num(v.meta)}% {'✅' if v.valor >= v.meta else '⚠️'}"
        out.append(f"• {ind.nome}: {_num(v.valor)}%{pessoas}{pts}{meta}")
    pts_por = {k: v.pontos for k, v in dist.items() if k != "geral" and v.pontos is not None} | calculados
    if pts_por:
        nomes = {i.codigo: i.nome for i in CATALOGO[boletim]}
        fracos = sorted(pts_por.items(), key=lambda kv: kv[1])[:3]
        out += ["", "🎯 *Onde há mais pontos a ganhar:* " + ", ".join(
            f"{nomes[k]} ({'≈' if k in calculados else ''}{p})" for k, p in fracos)]
    igrejas = [v for v in _linhas(s, periodo, boletim, "igreja") if v.indicador == "geral"]
    if igrejas:
        out += ["", "⛪ *Igrejas:*"]
        for v in sorted(igrejas, key=lambda v: (-(v.pontos or 0), -(v.nivel or 0), v.igreja)):
            partes = [f"{v.pontos} pts" if v.pontos is not None else "",
                      v.monte or (f"nível {v.nivel}" if v.nivel is not None else "")]
            var = f" ({v.variacao_mes:+d} no mês)" if v.variacao_mes is not None else ""
            out.append(f"• {v.igreja}: {' · '.join(p for p in partes if p) or '—'}{var}")
    zerados = sorted({v.igreja for v in _linhas(s, periodo, boletim, "igreja")
                      if v.indicador in ("comunhao", "missao") and v.valor == 0})
    if zerados:
        out += ["", "⚠️ Comunhão/Missão em 0% (provável chamada da ES não lançada): " + ", ".join(zerados)]
    return "\n".join(out)


def ultimo_periodo(s: Session, boletim: str) -> str | None:
    return s.scalar(select(IndicadorValor.periodo).filter_by(boletim=boletim, escopo="distrito", fonte="oficial")
                    .order_by(IndicadorValor.periodo.desc()).limit(1))


def consultar(s: Session) -> str:
    """Comando do WhatsApp: os últimos números oficiais de cada boletim."""
    textos = [t for b in CATALOGO if (p := ultimo_periodo(s, b)) and (t := resumo(s, p, b))]
    return "\n\n".join(textos) if textos else ("Ainda não tenho indicadores oficiais gravados. No dia em que o "
                                               "Power BI atualizar, eu te lembro e lemos juntos.")


def main(argv: list[str]) -> None:
    from assessor.config import get_settings
    from assessor.db import SessionLocal
    from assessor.main import obter_canal
    from assessor.processamento import enviar

    leitura = json.loads(open(argv[0], encoding="utf-8").read())
    with SessionLocal() as s:
        n = gravar(s, leitura)
        texto = resumo(s, leitura["periodo"], leitura["boletim"])
        print(f"{n} números gravados.\n\n{texto}")
        if "--enviar" in argv and texto:
            enviar(s, obter_canal(), get_settings().grupo_id, texto)
            print("\n(enviado ao grupo)")


if __name__ == "__main__":
    main(sys.argv[1:])
