"""Novos na fé: membros batizados (batismo, rebatismo ou profissão de fé) nos últimos 12 meses.

Critério: o mesmo dos boletins Integrados na Missão ("Batismos Quantidade — 12 meses" e "Batismos Qualidade"),
que olham quem foi batizado nos últimos 12 meses. O ACMS não tem um campo "novo na fé"; o que ele guarda é a
"Data de Batismo" de cada membro. É ela que este módulo usa, a partir do cadastro já importado
(pastoral/importar_acms), sem acessar o ACMS e sem gravar nada.

Classificação (GER): os valores são **exatamente** os que o cadastro importado traz (ex.: "1. Frequente",
"5. A resgatar"). Nada é renomeado, agrupado ou inventado; quem veio sem classificação aparece como "" (vazio) e
só é chamado de "sem classificação" na hora de mostrar o texto.

Por igreja, sempre: uma igreja citada responde só por ela; sem igreja, uma linha por igreja mais o total.
Só leitura. Não expõe telefone, e-mail, endereço, histórico disciplinar nem finanças.
"""
from calendar import monthrange
from collections import Counter
from datetime import date

from sqlalchemy import distinct, select
from sqlalchemy.orm import Session

from assessor.models import Igreja, LoteImportacao, Membro

JANELA_MESES = 12
MAX_MESES = 60

CRITERIO = ("membros com Data de Batismo (batismo, rebatismo ou profissão de fé) dentro da janela, "
            "contada de hoje para trás")


def inicio_da_janela(hoje: date, meses: int = JANELA_MESES) -> date:
    """Mesmo dia, `meses` meses atrás (dia 31 vira o último dia do mês que não o tem). O dia inicial conta."""
    ano, mes = divmod(hoje.year * 12 + hoje.month - 1 - meses, 12)
    mes += 1
    return date(ano, mes, min(hoje.day, monthrange(ano, mes)[1]))


def classificacoes_existentes(s: Session) -> list[str]:
    """Os valores de classificação que existem hoje no cadastro de membros, exatamente como o ACMS os trouxe."""
    return sorted(c for c in s.scalars(select(distinct(Membro.classificacao)).where(Membro.e_membro)) if c)


def _fonte(s: Session) -> dict:
    """De onde vem o número: o cadastro do ACMS e a data da última importação (a "foto" que ele representa)."""
    lote = s.scalars(select(LoteImportacao).where(LoteImportacao.fonte == "acms")
                     .order_by(LoteImportacao.referencia.desc(), LoteImportacao.id.desc())).first()
    return {"sistema": "ACMS", "campo": "Data de Batismo", "cadastro_importado_em":
            lote.referencia.isoformat() if lote else None}


def _por_classificacao(contagem: Counter) -> list[dict]:
    """Uma linha por valor real, na ordem do próprio valor ("1. …", "2. …"); sem classificação ("") por último."""
    return [{"classificacao": c, "total": n} for c, n in sorted(contagem.items(), key=lambda kv: (kv[0] == "", kv[0]))]


def _linha_da_igreja(s: Session, igreja: Igreja, inicio: date, hoje: date, classificacao: str) -> dict:
    membros = list(s.scalars(select(Membro).where(Membro.e_membro, Membro.igreja_id == igreja.id)))
    na_janela = sorted((m for m in membros if m.data_batismo and inicio <= m.data_batismo <= hoje),
                       key=lambda m: (m.data_batismo, m.nome), reverse=True)
    contagem = Counter(m.classificacao for m in na_janela)  # sempre sobre toda a janela, com ou sem filtro
    novos = [m for m in na_janela if not classificacao or m.classificacao == classificacao]
    return {
        "id": igreja.id, "nome": igreja.nome, "membros": len(membros), "total": len(novos),
        "total_na_janela": len(na_janela),
        "por_classificacao": _por_classificacao(contagem),
        "sem_classificacao": contagem.get("", 0),
        "sem_data_batismo": sum(1 for m in membros if not m.data_batismo),
        "data_batismo_futura": sum(1 for m in membros if m.data_batismo and m.data_batismo > hoje),
        "pessoas": [{"id": m.id, "nome": m.nome, "data_batismo": m.data_batismo.isoformat(),
                     "classificacao": m.classificacao} for m in novos],
    }


def dados_novos_na_fe(s: Session, hoje: date, igreja_id: int | None = None, meses: int = JANELA_MESES,
                      classificacao: str = "") -> dict:
    """Quem são os novos na fé: de uma igreja (`igreja_id`) ou de todas, uma linha por igreja.

    `classificacao` (opcional) filtra pelo valor EXATO do cadastro; um valor que não existe é recusado, com a lista
    dos que existem. `total` obedece ao filtro; `total_na_janela` e `por_classificacao` mostram sempre a janela inteira.

    `lacunas` diz, sem esconder, o que o número não cobre: igrejas sem membros importados, membros sem Data de
    Batismo (não dá para saber se são novos), novos sem classificação e datas no futuro (erro de cadastro, não
    contadas)."""
    if not 1 <= meses <= MAX_MESES:
        raise ValueError(f"meses deve ficar entre 1 e {MAX_MESES}")
    if classificacao and classificacao not in (existentes := classificacoes_existentes(s)):
        raise ValueError(f"classificação não existe no cadastro: {classificacao!r}. Existentes: "
                         f"{', '.join(existentes) or 'nenhuma'}")
    inicio = inicio_da_janela(hoje, meses)
    consulta = select(Igreja).order_by(Igreja.nome)
    if igreja_id:
        consulta = consulta.where(Igreja.id == igreja_id)
    linhas = [_linha_da_igreja(s, i, inicio, hoje, classificacao) for i in s.scalars(consulta)]
    lacunas = []
    if sem := [ln["nome"] for ln in linhas if ln["membros"] == 0]:
        lacunas.append(f"sem membros importados do ACMS: {', '.join(sem)}")
    for ln in linhas:
        if ln["membros"] and ln["sem_data_batismo"]:
            lacunas.append(f"{ln['nome']}: {ln['sem_data_batismo']} membro(s) sem Data de Batismo no cadastro")
        if ln["sem_classificacao"]:
            lacunas.append(f"{ln['nome']}: {ln['sem_classificacao']} novo(s) na fé sem classificação no cadastro")
        if ln["data_batismo_futura"]:
            lacunas.append(f"{ln['nome']}: {ln['data_batismo_futura']} Data(s) de Batismo no futuro (ignoradas)")
    geral = Counter()
    for ln in linhas:
        geral.update({x["classificacao"]: x["total"] for x in ln["por_classificacao"]})
    return {
        "igreja": linhas[0]["nome"] if igreja_id and linhas else None,
        "classificacao": classificacao or None,
        "janela": {"inicio": inicio.isoformat(), "fim": hoje.isoformat(), "meses": meses},
        "criterio": CRITERIO,
        "fonte": _fonte(s),
        "total": sum(ln["total"] for ln in linhas),
        "total_na_janela": sum(ln["total_na_janela"] for ln in linhas),
        "por_classificacao": _por_classificacao(geral),
        "por_igreja": linhas,
        "lacunas": lacunas,
    }


def total_da_igreja(s: Session, igreja_id: int, hoje: date, meses: int = JANELA_MESES) -> dict:
    """Só o número (e a divisão por classificação), para a ficha da igreja e a coluna da visão do distrito."""
    d = dados_novos_na_fe(s, hoje, igreja_id, meses)
    linha = d["por_igreja"][0] if d["por_igreja"] else {"total": 0, "sem_data_batismo": 0, "por_classificacao": []}
    return {"total": linha["total"], "meses": meses, "sem_data_batismo": linha["sem_data_batismo"],
            "por_classificacao": linha["por_classificacao"]}
