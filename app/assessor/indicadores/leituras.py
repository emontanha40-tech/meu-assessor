"""Grava a leitura mensal dos boletins do Power BI e monta o resumo para o grupo.

A leitura é feita junto com o pastor (navegador do Claude, conta da igreja) e salva num JSON:

    {"periodo": "2026-09", "boletim": "c1s1", "origem": "Power BI, atualizado em 09/10/2026",
     "distrito": {"geral": {"pontos": 493, "monte": "Monte Nebo", "nivel": 2, "variacao_mes": -19,
                            "variacao_12m": -87, "crescimento": -10.4},
                  "indicadores": {"dizimistas": {"valor": 48, "pessoas": 137, "crescimento": 2.7,
                                                 "pontos": 962, "meta": null}, ...}},
     "igrejas": [{"nome": "Sertaneja", "geral": {...}, "indicadores": {...}}, ...]}

Uso (dentro do container):

    python -m assessor.indicadores.leituras arquivo.json                      # PRÉVIA: não grava, não envia
    python -m assessor.indicadores.leituras arquivo.json --gravar             # grava (depois do ok do pastor)
    python -m assessor.indicadores.leituras arquivo.json --gravar --enviar    # grava e, se deu certo, manda ao grupo

`--enviar` sozinho é recusado: só se envia o que foi gravado com sucesso. Gravar de novo o mesmo mês substitui os
números (não duplica). Códigos de saída: 0 ok; 1 erro (nada gravado nem enviado); 2 uso errado (nada feito);
3 gravado, mas o envio ao grupo falhou.
"""
import json
import sys
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from assessor.comum import igreja_por_nome
from assessor.indicadores import boletim_whatsapp
from assessor.indicadores.catalogo import CATALOGO, indicador
from assessor.indicadores.catalogo import pontos as pontos_formula
from assessor.models import IndicadorValor

CAMPOS = ("valor", "pessoas", "crescimento", "pontos", "meta", "monte", "nivel", "variacao_mes", "variacao_12m")


def _gravar_linha(s: Session, chave: dict, dados: dict, origem: str, igreja_id: int | None = None) -> None:
    linha = s.scalar(select(IndicadorValor).filter_by(**chave))
    if linha is None:
        linha = IndicadorValor(**chave)
        s.add(linha)
    linha.igreja_id = igreja_id
    for campo in CAMPOS:
        if campo in dados and dados[campo] is not None:
            setattr(linha, campo, dados[campo])
    linha.origem = origem[:60]


def gravar(s: Session, leitura: dict) -> int:
    """Aplica a leitura e grava (commit). É a função que os demais módulos e testes usam: comportamento inalterado."""
    n = _aplicar(s, leitura)
    s.commit()
    return n


def _existentes(s: Session, leitura: dict) -> int:
    """Quantos números oficiais deste boletim e mês já estão no banco (a gravação os substitui)."""
    return s.scalar(select(func.count()).select_from(IndicadorValor).where(
        IndicadorValor.periodo == leitura["periodo"], IndicadorValor.boletim == leitura["boletim"],
        IndicadorValor.fonte == "oficial")) or 0


def _aplicar(s: Session, leitura: dict) -> int:
    """Põe os números na sessão SEM fazer commit: quem chama decide se grava (commit) ou desfaz (rollback)."""
    periodo, boletim = leitura["periodo"], leitura["boletim"]
    if boletim not in CATALOGO:
        raise ValueError(f"boletim desconhecido: {boletim}")
    origem, n = str(leitura.get("origem", "")), 0
    blocos = [("distrito", "", leitura.get("distrito") or {})]
    blocos += [("igreja", ig["nome"], ig) for ig in leitura.get("igrejas", [])]
    for escopo, igreja, bloco in blocos:
        base = {"periodo": periodo, "boletim": boletim, "escopo": escopo, "igreja": igreja, "fonte": "oficial"}
        cad = igreja_por_nome(s, igreja) if escopo == "igreja" else None
        if bloco.get("geral"):
            geral = dict(bloco["geral"])
            geral.setdefault("valor", geral.get("pontos"))
            _gravar_linha(s, {**base, "indicador": "geral"}, geral, origem, cad.id if cad else None)
            n += 1
        for codigo, dados in (bloco.get("indicadores") or {}).items():
            if indicador(boletim, codigo) is None:
                raise ValueError(f"indicador desconhecido no {boletim}: {codigo}")
            _gravar_linha(s, {**base, "indicador": codigo}, dados, origem, cad.id if cad else None)
            n += 1
    return n


def igrejas_sem_cadastro(s: Session, leitura: dict) -> list[str]:
    """Nomes de igreja da leitura que não batem com nenhuma igreja do cadastro (ficam fora da ficha da igreja)."""
    return [ig["nome"] for ig in leitura.get("igrejas", []) if igreja_por_nome(s, ig["nome"]) is None]


def _anterior(periodo: str) -> str:
    ano, mes = map(int, periodo.split("-"))
    return f"{ano - 1}-12" if mes == 1 else f"{ano}-{mes - 1:02d}"


def _linhas(s: Session, periodo: str, boletim: str, escopo: str) -> list[IndicadorValor]:
    return list(s.scalars(select(IndicadorValor).filter_by(periodo=periodo, boletim=boletim, escopo=escopo,
                                                           fonte="oficial")))


def dados_resumo(s: Session, periodo: str, boletim: str) -> dict | None:
    """Um boletim num mês, só dados: distrito, cada indicador, onde ganhar pontos e as igrejas."""
    dist = {v.indicador: v for v in _linhas(s, periodo, boletim, "distrito")}
    if not dist:
        return None
    antes = {v.indicador: v for v in _linhas(s, _anterior(periodo), boletim, "distrito")}
    g = dist.get("geral")
    d = {"boletim": boletim, "periodo": periodo,
         "geral": {"pontos": g.pontos, "monte": g.monte, "nivel": g.nivel, "variacao_mes": g.variacao_mes,
                   "variacao_12m": g.variacao_12m} if g else None,
         "indicadores": []}
    calculados: dict[str, int] = {}
    for ind in CATALOGO[boletim]:
        v = dist.get(ind.codigo)
        if v is None:
            continue
        item = {"codigo": ind.codigo, "nome": ind.nome, "valor": v.valor, "pessoas": v.pessoas, "pontos": v.pontos,
                "pontos_pela_formula": False, "variacao_pontos": None, "meta": v.meta}
        if v.valor is not None:
            if v.pontos is None and (calc := pontos_formula(v.valor, ind)) is not None:
                calculados[ind.codigo] = calc
                item.update(pontos=calc, pontos_pela_formula=True)
            a = antes.get(ind.codigo)
            if a is not None and a.pontos is not None and v.pontos is not None:
                item["variacao_pontos"] = v.pontos - a.pontos
        d["indicadores"].append(item)
    pts_por = {k: v.pontos for k, v in dist.items() if k != "geral" and v.pontos is not None} | calculados
    nomes = {i.codigo: i.nome for i in CATALOGO[boletim]}
    d["mais_pontos_a_ganhar"] = [{"codigo": k, "nome": nomes[k], "pontos": p, "pela_formula": k in calculados}
                                 for k, p in sorted(pts_por.items(), key=lambda kv: kv[1])[:3]]
    igrejas = [v for v in _linhas(s, periodo, boletim, "igreja") if v.indicador == "geral"]
    d["igrejas"] = [{"nome": v.igreja, "igreja_id": v.igreja_id, "pontos": v.pontos, "monte": v.monte, "nivel": v.nivel,
                     "variacao_mes": v.variacao_mes}
                    for v in sorted(igrejas, key=lambda v: (-(v.pontos or 0), -(v.nivel or 0), v.igreja))]
    d["comunhao_missao_zeradas"] = sorted({v.igreja for v in _linhas(s, periodo, boletim, "igreja")
                                           if v.indicador in ("comunhao", "missao") and v.valor == 0})
    return d


def resumo(s: Session, periodo: str, boletim: str) -> str | None:
    """Texto para o WhatsApp (montado em boletim_whatsapp.py a partir de dados_resumo)."""
    d = dados_resumo(s, periodo, boletim)
    return boletim_whatsapp.resumo(d) if d else None


def ultimo_periodo(s: Session, boletim: str) -> str | None:
    return s.scalar(select(IndicadorValor.periodo).filter_by(boletim=boletim, escopo="distrito", fonte="oficial")
                    .order_by(IndicadorValor.periodo.desc()).limit(1))


def consultar(s: Session) -> str:
    """Comando do WhatsApp: os últimos números oficiais de cada boletim."""
    textos = [t for b in CATALOGO if (p := ultimo_periodo(s, b)) and (t := resumo(s, p, b))]
    return "\n\n".join(textos) if textos else ("Ainda não tenho indicadores oficiais gravados. No dia em que o "
                                               "Power BI atualizar, eu te lembro e lemos juntos.")


OPCOES = {"--gravar", "--enviar"}
USO = ("Uso: python -m assessor.indicadores.leituras <arquivo.json> [--gravar [--enviar]]\n"
       "Sem opções: só mostra a prévia (nada é gravado nem enviado).")


def main(argv: list[str]) -> int:
    """Comando de terminal. PRÉVIA por padrão: calcula tudo e desfaz (rollback). Só `--gravar` persiste, e
    `--enviar` só vale junto com `--gravar`, depois que a gravação deu certo. Devolve o código de saída."""
    opcoes = [a for a in argv if a.startswith("--")]
    arquivos = [a for a in argv if not a.startswith("--")]
    if len(arquivos) != 1 or set(opcoes) - OPCOES:
        print(f"{USO}\nNada foi gravado nem enviado.")
        return 2
    com_gravar, com_enviar = "--gravar" in opcoes, "--enviar" in opcoes
    if com_enviar and not com_gravar:
        print("⛔ --enviar só vale junto com --gravar (só se envia o que foi gravado com sucesso).\n"
              "Nada foi gravado nem enviado.")
        return 2
    try:
        leitura = json.loads(Path(arquivos[0]).read_text(encoding="utf-8"))
    except (OSError, ValueError) as erro:
        print(f"⛔ Não consegui ler o arquivo: {erro}\nNada foi gravado nem enviado.")
        return 1

    from assessor.db import SessionLocal
    with SessionLocal() as s:
        try:
            existentes = _existentes(s, leitura)
            n = _aplicar(s, leitura)
            texto = resumo(s, leitura["periodo"], leitura["boletim"])
            faltam = igrejas_sem_cadastro(s, leitura)
            if com_gravar:
                s.commit()
            else:
                s.rollback()  # prévia: nada fica no banco
        except Exception as erro:  # leitura malformada ou falha do banco: desfaz tudo e não envia nada
            s.rollback()
            print(f"⛔ Nada foi gravado nem enviado: {erro!r}")
            return 1

        substitui = (f"substitui {existentes} números já gravados" if existentes
                     else "nenhum número deste mês estava gravado")
        corpo = texto or "(sem resumo: a leitura não traz os dados do distrito)"
        if com_gravar:
            print(f"{n} números gravados ({substitui}).\n\n{corpo}")
        else:
            print(f"🔎 PRÉVIA — nada foi gravado nem enviado. {n} números seriam gravados ({substitui}).\n\n{corpo}")
        if faltam:
            print(f"\n⚠️ Igrejas do Power BI sem par no cadastro (confira o nome): {', '.join(faltam)}")
        if not com_gravar:
            print("\nPara gravar, rode de novo com --gravar. Para gravar e mandar ao grupo: --gravar --enviar.")
            return 0
        if not com_enviar:
            return 0
        if not texto:
            print("\nSem resumo para enviar.")
            return 0
        try:
            from assessor.config import get_settings
            from assessor.main import obter_canal
            from assessor.processamento import enviar
            enviar(s, obter_canal(), get_settings().grupo_id, texto)
        except Exception as erro:
            print(f"\n⚠️ Gravado, mas o envio ao grupo falhou: {erro!r}. Rode o mesmo comando de novo para tentar "
                  "enviar (a gravação não duplica).")
            return 3
        print("\n(enviado ao grupo)")
        return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
