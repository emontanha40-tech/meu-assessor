"""Assistente da Comissão Intencional (7Mount) — pedido do pastor, 14/11/2026.

Estrutura do "Comissão Intencional — Plano Anual" (arquivo original em
app/dados/conhecimento/comissao-intencional-plano-anual.pdf; aqui só a estrutura, nenhum número do exemplo): a agenda
anual, as pautas e o que cada pauta pede. Para cada igreja, o assessor já preenche o que tem no banco (cadastro do
ACMS, Minha ES, Power BI e fidelidade do ACMS) e diz, item por item, o que falta e onde buscar.

Só consulta: a análise e as "ações propostas" são da comissão. Nenhum número é inventado; sem fonte = "falta".
Fidelidade aparece só em contagens (nunca valores, nunca por pessoa).
"""
import re
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from assessor.comum import MESES, mes_extenso, normalizar, pct
from assessor.models import (FidelidadeMembro, Igreja, IndicadorValor, Lider, LoteImportacao, Membro, PresencaES)

# ---------------- estrutura do plano anual ----------------

# código → (título, verbo do plano, o que a pauta propõe — resumo do texto do plano)
PAUTAS: dict[str, tuple[str, str, str]] = {
    "novos_na_fe": ("Novos na Fé", "analisar",
                    "Analisar a situação espiritual dos batizados nos últimos 24 meses e organizar ações contínuas "
                    "para a integração deles nas atividades da igreja e o crescimento espiritual e missional."),
    "novas_geracoes": ("Novas Gerações", "analisar",
                       "Analisar as atividades dos ministérios que apoiam as Novas Gerações (Criança e Adolescente, "
                       "Desbravadores e Aventureiros, Jovem e Família) no último trimestre e promover ações contínuas."),
    "roda_discipulado": ("Roda do Discipulado / Escola Sabatina", "analisar",
                         "Analisar os índices da Roda do Discipulado do último trimestre, mês a mês."),
    "relatorio_integrado": ("Relatório Integrado", "analisar",
                            "Registrar a análise do último Relatório Integrado dos departamentos, apresentado pela "
                            "secretaria da igreja."),
    "classificacao": ("Classificação de Membros", "registrar",
                      "Registrar a classificação de membros, com a data em que foi emitida."),
    "dizimistas": ("Dizimistas regulares", "registrar",
                   "Registrar o índice de crescimento na fidelidade: porcentagem atual de dizimistas e a meta de "
                   "crescimento da igreja."),
    "ofertantes": ("Ofertantes regulares", "registrar",
                   "Registrar o índice de crescimento na fidelidade: porcentagem atual de pactuantes/ofertantes e a "
                   "meta de crescimento da igreja."),
}

# Agenda anual: 1º mês do trimestre (jan, abr, jul, out), 2º (fev, mai, ago, nov) e 3º (mar, jun, set, dez).
AGENDA: dict[int, tuple[str, ...]] = {1: ("novos_na_fe", "novas_geracoes", "roda_discipulado"),
                                      2: ("relatorio_integrado", "classificacao"),
                                      0: ("dizimistas", "ofertantes")}

# O que a comissão escreve (o assessor deixa o espaço em branco)
CAMPOS_COMISSAO: dict[str, tuple[str, ...]] = {
    "novos_na_fe": ("Ações propostas para melhorar",),
    "novas_geracoes": ("Ações propostas para melhorar",),
    "roda_discipulado": ("Análise da comissão",),
    "relatorio_integrado": ("Destaque para os departamentos", "Análise de como a igreja trabalha cada área",
                            "Ministérios a serem fortalecidos", "Ações propostas para fortalecer as áreas mais necessárias"),
    "classificacao": (),
    "dizimistas": ("Meta de crescimento da igreja (%)",),
    "ofertantes": ("Meta de crescimento da igreja (%)",),
}

IDADE_NOVAS_GERACOES = (10, 30)  # a mesma faixa do painel (indicadores/painel.py)
DIAS_NOVOS_NA_FE = 730  # "batizados nos últimos 24 meses"
REGULAR = 4  # meses com lançamento em 12 (régua do 7Mount; ver mordomia/fidelidade.py)

# Índices da Roda do Discipulado, na ordem do plano: (código, nome, boletim do Power BI, indicador do catálogo).
# "Discipulando" não está nos boletins: vem da lista da Minha ES (marcados como discipulando ÷ matriculados).
RODA = (("presenca", "Presença", "bim", "presenca_es"),
        ("comunhao", "Comunhão", "c1s1", "comunhao"),
        ("missao", "Missão", "c1s1", "missao"),
        ("discipulando", "Discipulando", "", ""),
        ("batizando", "Batizando", "c1s1", "batizando"),
        ("ensinando", "Ensinando", "c1s1", "ensinando"))

# Classificação do ACMS (prefixo) → linha do plano. "3. A transferir" = quem assiste em outra igreja adventista.
CLASSIFICACAO = (("3.", "Assiste em outra igreja adventista"), ("5.", "Membros a resgatar"),
                 ("4.", "Publicação de desaparecidos"), ("1.", "Frequente"), ("2.", "Não frequente"))
SEM_DADOS = "Sem dados"


def pautas_do_mes(mes: int) -> tuple[str, ...]:
    """As pautas do mês pela agenda anual (1 = janeiro … 12 = dezembro)."""
    return AGENDA[mes % 3]


def trimestre_anterior(hoje: date) -> list[str]:
    """Os três meses (AAAA-MM) do trimestre fechado antes do atual: em novembro/2026 → jul, ago e set/2026."""
    inicio = date(hoje.year, 3 * ((hoje.month - 1) // 3) + 1, 1) - timedelta(days=1)  # último dia do trimestre anterior
    return [f"{inicio.year}-{m:02d}" for m in range(inicio.month - 2, inicio.month + 1)]


def _item(rotulo: str, valor, fonte: str, detalhe: str = "") -> dict:
    """Uma linha da pauta. valor None = falta (a comissão levanta); a fonte diz de onde veio ou onde buscar."""
    return {"rotulo": rotulo, "valor": valor, "detalhe": detalhe, "fonte": fonte, "tem": valor is not None}


def _idade(nasc: date, hoje: date) -> int:
    return hoje.year - nasc.year - ((hoje.month, hoje.day) < (nasc.month, nasc.day))


def _membros(s: Session, igreja: Igreja) -> list[Membro]:
    return list(s.scalars(select(Membro).where(Membro.e_membro, Membro.igreja_id == igreja.id)))


def _ultima_es(s: Session, igreja: Igreja) -> tuple[str | None, list[PresencaES]]:
    periodo = s.scalar(select(func.max(PresencaES.periodo)).where(PresencaES.igreja_id == igreja.id))
    if periodo is None:
        return None, []
    return periodo, list(s.scalars(select(PresencaES).filter_by(igreja_id=igreja.id, periodo=periodo)))


def _fidelidade(s: Session, ids: set[int], tipo: str) -> tuple[str | None, dict[int, int]]:
    """(período, membro → meses com lançamento em 12) da última importação; só contagens."""
    periodo = s.scalar(select(func.max(FidelidadeMembro.periodo)).where(FidelidadeMembro.tipo == tipo))
    if periodo is None or not ids:
        return periodo, {}
    q = select(FidelidadeMembro).where(FidelidadeMembro.tipo == tipo, FidelidadeMembro.periodo == periodo,
                                       FidelidadeMembro.membro_id.in_(ids))
    return periodo, {f.membro_id: f.meses for f in s.scalars(q)}


def _oficial(s: Session, igreja: Igreja, boletim: str, codigo: str, periodo: str | None = None) -> IndicadorValor | None:
    """O número oficial da igreja num mês (ou no último mês que tiver)."""
    q = (select(IndicadorValor).filter_by(boletim=boletim, indicador=codigo, fonte="oficial", escopo="igreja",
                                          igreja_id=igreja.id).where(IndicadorValor.valor.is_not(None)))
    q = q.filter_by(periodo=periodo) if periodo else q.order_by(IndicadorValor.periodo.desc())
    return s.scalar(q.limit(1))


def _mais_recente(s: Session, igreja: Igreja, codigo: str) -> IndicadorValor | None:
    """O mesmo indicador nos dois boletins: vale o mês mais recente (empate: C1S1)."""
    achados = [v for b in ("c1s1", "bim") if (v := _oficial(s, igreja, b, codigo)) is not None]
    return max(achados, key=lambda v: (v.periodo, v.boletim == "c1s1")) if achados else None


def _rotulo_boletim(v: IndicadorValor) -> str:
    return f"Power BI {'C1S1' if v.boletim == 'c1s1' else 'Integrados'}, {mes_extenso(v.periodo)}"


def _nome_indicador(codigo: str) -> str:
    from assessor.indicadores.catalogo import indicador
    ind = indicador("c1s1", codigo) or indicador("bim", codigo)
    return ind.nome if ind else codigo


def _referencia_acms(s: Session) -> date | None:
    return s.scalar(select(LoteImportacao.referencia).where(LoteImportacao.fonte == "acms")
                    .order_by(LoteImportacao.referencia.desc(), LoteImportacao.id.desc()).limit(1))


def _acms(s: Session) -> str:
    ref = _referencia_acms(s)
    return f"ACMS de {ref:%d/%m/%Y}" if ref else "ACMS"


# ---------------- base de análise (sempre da igreja pedida) ----------------
# Frases montadas pelo código só com os números DA IGREJA pedida (nunca do distrito nem de outra igreja), para cada
# relatório sair diferente conforme a realidade daquela igreja. "💡" = sugestão para a comissão, nunca decisão.

def _pl(n: int, singular: str, plural: str) -> str:
    return f"{n} {singular if n == 1 else plural}"


def _pc(a: int, b: int) -> int:
    return round(100 * a / b) if b else 0


def _valor(corpo: dict, rotulo: str):
    return next((i["valor"] for i in corpo["itens"] if i["rotulo"] == rotulo and i["tem"]), None)


def _analise_novos(nome: str, lista: list[dict]) -> list[str]:
    if not lista:
        return [f"Nenhum batismo nos últimos 24 meses em {nome}.",
                "💡 Planejar classe bíblica e batismo para os próximos meses."]
    n = len(lista)
    out = [f"{_pl(n, 'novo na fé', 'novos na fé')} em {nome}."]
    if nf := sum(not x["frequente"] for x in lista):
        out.append(f"{nf} de {n} não estão como frequentes no ACMS.")
    if any(x["presenca_es"] is not None for x in lista) and (sem := sum(1 for x in lista if not x["presenca_es"])):
        out.append(f"{sem} de {n} não vieram à Escola Sabatina no último mês.")
    if sc := sum(not x["com_cargo"] for x in lista):
        out.append(f"💡 {sc} de {n} ainda sem função: uma tarefa ajuda a integrar.")
    if len(out) > 1:  # o ponto mais importante primeiro
        out[0], out[1] = out[1], out[0]
    return out


def _analise_novas_geracoes(nome: str, corpo: dict) -> list[str]:
    base = corpo["base"]
    if base is None:
        return [f"Cadastro do ACMS de {nome} ainda não importado."]
    if base == 0:
        return [f"Sem membros de {IDADE_NOVAS_GERACOES[0]} a {IDADE_NOVAS_GERACOES[1]} anos no cadastro de {nome}."]
    taxas = []
    for rotulo, curto in (("Matriculados na Escola Sabatina", "matriculados na ES"),
                          ("Possuem a Lição da Escola Sabatina", "com a lição"),
                          ("Participam ativamente apoiando algum ministério", "com cargo"),
                          ("Possuem registro de fidelidade nos dízimos", "dizimistas regulares"),
                          ("Envolvimento na Missão", "envolvidos na missão")):
        if (v := _valor(corpo, rotulo)) is not None:
            taxas.append((_pc(v, base), curto, v))
    out = [f"{v} de {base} {curto} ({p}%)." for p, curto, v in taxas]
    if taxas:
        p, curto, _ = min(taxas)
        out.insert(0, f"💡 Ponto mais fraco em {nome}: {curto} ({p}%).")
    return out or [f"{nome}: {base} pessoas de 10 a 30 anos; faltam os dados da Minha ES e da fidelidade."]


def _analise_roda(nome: str, linhas: list[dict], trimestre: str) -> list[str]:
    com = [(r["nome"], [v["valor"] for v in r["meses"] if v["valor"] is not None]) for r in linhas]
    com = [(n, vs) for n, vs in com if vs]
    if not com:
        return [f"{nome} sem índices da Roda no trimestre.",
                f"Período: {trimestre}. Igreja fora dos boletins ou chamada da ES não lançada."]
    menor = min(com, key=lambda x: x[1][-1])
    out = [f"💡 Menor índice em {nome}: {menor[0]} ({pct(menor[1][-1])})."]
    for n, vs in com:
        if len(vs) >= 2 and abs(vs[-1] - vs[0]) >= 5:
            out.append(f"{n} {'subiu' if vs[-1] > vs[0] else 'caiu'} de {pct(vs[0])} para {pct(vs[-1])} no trimestre.")
    if sem := [r["nome"] for r in linhas if not any(v["valor"] is not None for v in r["meses"])]:
        out.append("Sem dado no trimestre: " + ", ".join(sem) + ".")
    return out


# ---------------- pautas ----------------

def _novos_na_fe(s: Session, igreja: Igreja, hoje: date, membros: list[Membro]) -> dict:
    desde = hoje - timedelta(days=DIAS_NOVOS_NA_FE)
    novos = sorted((m for m in membros if m.data_batismo and desde <= m.data_batismo <= hoje),
                   key=lambda m: (m.data_batismo, m.nome))
    periodo_es, es = _ultima_es(s, igreja)
    na_es = {r.membro_id: r.presenca for r in es if r.membro_id}
    cargos = set(s.scalars(select(Lider.membro_id).where(Lider.igreja_id == igreja.id)))
    lista = [{"nome": m.nome, "batismo": m.data_batismo.isoformat(),
              "classificacao": (m.classificacao.split(". ", 1)[-1] if m.classificacao else SEM_DADOS),
              "frequente": (m.classificacao or "").startswith("1."),
              "presenca_es": na_es.get(m.id, 0) if periodo_es else None, "com_cargo": m.id in cargos}
             for m in novos]
    itens = [_item("Batizados nos últimos 24 meses", len(novos) if membros else None, _acms(s),
                   f"desde {desde:%d/%m/%Y}")]
    if membros:
        itens.append(_item("Frequentes (classificação do ACMS)", sum(x["frequente"] for x in lista), _acms(s)))
        itens.append(_item("Com cargo na igreja", sum(x["com_cargo"] for x in lista), _acms(s)))
        itens.append(_item("Vieram à Escola Sabatina no mês",
                           sum(1 for x in lista if (x["presenca_es"] or 0) > 0) if periodo_es else None,
                           f"Minha ES, {mes_extenso(periodo_es)}" if periodo_es else "Minha ES (lista de presença "
                                                                                     "ainda não importada)"))
    return {"itens": itens, "lista": lista, "analise": _analise_novos(igreja.nome, lista),
            "nota": "O cadastro importado do ACMS não separa batismo de rebatismo: confira na comissão."}


def _novas_geracoes(s: Session, igreja: Igreja, hoje: date, membros: list[Membro]) -> dict:
    ini, fim = IDADE_NOVAS_GERACOES
    ng = {m.id for m in membros if m.data_nascimento and ini <= _idade(m.data_nascimento, hoje) <= fim}
    periodo_es, es = _ultima_es(s, igreja)
    es_ng = [r for r in es if r.membro_id in ng]
    fonte_es = f"Minha ES, {mes_extenso(periodo_es)}" if periodo_es else "Minha ES (ainda não importada)"
    tem_es = periodo_es is not None
    cargos = set(s.scalars(select(Lider.membro_id).where(Lider.igreja_id == igreja.id)))
    comunhao = _oficial(s, igreja, "c1s1", "comunhao")
    sem_fonte, familia = "sem fonte: levantar com o ministério", "sem fonte: levantar com o Min. da Família"
    itens = [
        _item("Matriculados na Escola Sabatina", len(es_ng) if tem_es else None, fonte_es),
        _item("Possuem a Lição da Escola Sabatina", sum(r.tem_licao for r in es_ng) if tem_es else None, fonte_es),
        _item("Estudam a Bíblia e a Lição diariamente", None, sem_fonte,
              f"referência: Comunhão da igreja {pct(comunhao.valor)} ({_rotulo_boletim(comunhao)})" if comunhao else ""),
        _item("Famílias que realizam o Culto Familiar diário", None, familia),
        _item("Famílias que realizam o culto de pôr do sol", None, familia),
        _item("Participam das atividades do Ministério Jovem", None, sem_fonte),
        _item("Participam das atividades do Clube de Desbravadores", None, sem_fonte),
        _item("Participam das atividades do Clube de Aventureiros", None, sem_fonte),
        _item("Participam ativamente apoiando algum ministério", len(ng & cargos) if membros else None,
              f"cargos no {_acms(s)}"),
    ]
    for tipo, rotulo in (("dizimo", "nos dízimos"), ("oferta", "nas ofertas")):
        periodo, meses = _fidelidade(s, ng, tipo)
        itens.append(_item(f"Possuem registro de fidelidade {rotulo}",
                           sum(1 for n in meses.values() if n >= REGULAR) if periodo and membros else None,
                           f"fidelidade do ACMS, 12 meses até {mes_extenso(periodo)}" if periodo
                           else "fidelidade do ACMS (ainda não importada)", f"{REGULAR}+ meses com lançamento"))
    itens.append(_item("Envolvimento na Missão", sum(r.discipulando or r.estudo_biblico for r in es_ng) if tem_es else None,
                       fonte_es, "discipulando ou com estudo bíblico"))
    corpo = {"itens": itens, "base": len(ng) if membros else None}
    return {**corpo, "analise": _analise_novas_geracoes(igreja.nome, corpo),
            "nota": f"Novas Gerações = membros de {ini} a {fim} anos no cadastro do ACMS ({len(ng)} pessoas)."
            if membros else "Cadastro do ACMS ainda não importado para esta igreja."}


def _roda(s: Session, igreja: Igreja, hoje: date) -> dict:
    meses = trimestre_anterior(hoje)
    linhas, itens = [], []
    for cod, nome, boletim, indicador in RODA:
        valores = []
        for p in meses:
            if boletim:
                v = _oficial(s, igreja, boletim, indicador, p)
                valores.append({"periodo": p, "valor": v.valor if v else None, "pessoas": v.pessoas if v else None})
            else:
                regs = list(s.scalars(select(PresencaES).filter_by(igreja_id=igreja.id, periodo=p)))
                n = sum(r.discipulando for r in regs)
                valores.append({"periodo": p, "valor": round(100 * n / len(regs), 1) if regs else None,
                                "pessoas": n if regs else None, "base": len(regs) if regs else None})
        fonte = ("Minha ES" if not boletim else
                 f"Power BI {'C1S1' if boletim == 'c1s1' else 'Integrados'}")
        linhas.append({"codigo": cod, "nome": nome, "fonte": fonte, "meses": valores})
        ultimo = next((v for v in reversed(valores) if v["valor"] is not None), None)
        itens.append(_item(nome, pct(ultimo["valor"]) if ultimo else None, fonte,
                           mes_extenso(ultimo["periodo"]) if ultimo else ""))
    from assessor.pastoral import escola_sabatina
    es = escola_sabatina.dados_resumo(s, igreja.id)
    if es["tipo"] == "minhaes":
        itens.append(_item("Escola Sabatina: matriculados / vieram no mês", f"{es['matriculados']} / {es['vieram']}",
                           f"Minha ES, {mes_extenso(es['periodo'])}", f"{es['com_licao']} com lição"))
    elif es["tipo"] == "igreja_powerbi":
        itens.append(_item("Escola Sabatina: participação", pct(es["participacao"]),
                           f"Power BI Integrados, {mes_extenso(es['periodo'])}"))
    trimestre = f"{mes_extenso(meses[0])} a {mes_extenso(meses[-1])}"
    return {"meses": meses, "trimestre": trimestre, "roda": linhas, "itens": itens,
            "analise": _analise_roda(igreja.nome, linhas, trimestre), "nota": "Discipulando = marcados como discipulando ÷ matriculados na Minha ES. Entre "
                                    "parênteses, o número de pessoas."}


def _relatorio_integrado(s: Session, igreja: Igreja) -> dict:
    from assessor.pastoral import nomeacoes
    itens = []
    geral = s.scalar(select(IndicadorValor).filter_by(boletim="bim", indicador="geral", fonte="oficial",
                                                      escopo="igreja", igreja_id=igreja.id)
                     .where(IndicadorValor.pontos.is_not(None)).order_by(IndicadorValor.periodo.desc()).limit(1))
    itens.append(_item("Integrados na Missão",
                       (f"{geral.pontos} pts" + (f" · {geral.monte}" if geral.monte else "")) if geral else None,
                       _rotulo_boletim(geral) if geral else "Power BI Integrados (igreja fora do boletim)"))
    c1s1 = s.scalars(select(IndicadorValor).filter_by(boletim="c1s1", fonte="oficial", escopo="igreja",
                                                      igreja_id=igreja.id)
                     .where(IndicadorValor.pontos.is_not(None), IndicadorValor.indicador != "geral"))
    por_periodo: dict[str, list[IndicadorValor]] = {}
    for v in c1s1:
        por_periodo.setdefault(v.periodo, []).append(v)
    fracos = sorted(por_periodo[max(por_periodo)], key=lambda v: v.pontos)[:3] if por_periodo else []
    itens.append(_item("Mais pontos a ganhar",
                       ", ".join(f"{_nome_indicador(v.indicador)} ({v.pontos} pts)" for v in fracos) or None,
                       f"Power BI C1S1, {mes_extenso(fracos[0].periodo)}" if fracos else "Power BI C1S1",
                       "sugestão de áreas a fortalecer"))
    quadro = nomeacoes.dados_quadro(s, igreja)
    sem_ninguem = [d["departamento"] for sec in quadro["secoes"] for d in sec["departamentos"]
                   if all(c["vago"] for c in d["cargos"])]
    itens.append(_item("Departamentos sem nenhum líder no ACMS", ", ".join(sem_ninguem) or "nenhum",
                       f"cargos no {_acms(s)}", f"{len(sem_ninguem)} departamento(s)"))
    itens.append(_item("Relatório Integrado dos departamentos", None, "a secretaria apresenta na reunião"))
    analise = []
    if fracos:
        analise.append(f"💡 Em {igreja.nome}, mais pontos a ganhar: "
                       + ", ".join(_nome_indicador(v.indicador) for v in fracos) + ".")
    if geral and geral.variacao_mes:
        analise.append(f"Integrados {'subiu' if geral.variacao_mes > 0 else 'caiu'} "
                       f"{abs(geral.variacao_mes)} pontos no mês.")
    if sem_ninguem:
        analise.append(f"{_pl(len(sem_ninguem), 'departamento', 'departamentos')} sem líder no ACMS: "
                       "confirmar se funcionam.")
    if not fracos and not geral:
        analise.insert(0, f"{igreja.nome} não aparece nos boletins: a análise parte do relatório da secretaria.")
    return {"itens": itens, "analise": analise,
            "nota": "O Relatório Integrado é apresentado pela secretaria; o assessor traz os boletins e a liderança "
                    "como apoio para a análise."}


def _classificacao(s: Session, igreja: Igreja, membros: list[Membro]) -> dict:
    from assessor.pastoral import escola_sabatina
    ref = _referencia_acms(s)
    if not membros:
        return {"itens": [_item("Classificação de membros", None, "ACMS (cadastro ainda não importado)")],
                "emitido_em": None, "analise": [f"Cadastro do ACMS de {igreja.nome} ainda não importado."]}
    contagem = {rot: 0 for _, rot in CLASSIFICACAO} | {SEM_DADOS: 0}
    for m in membros:
        rot = next((r for pre, r in CLASSIFICACAO if (m.classificacao or "").startswith(pre)), SEM_DADOS)
        contagem[rot] += 1
    fonte = _acms(s)
    itens = [_item(rot, n, fonte) for rot, n in contagem.items()] + [_item("Total", len(membros), fonte)]
    total, freq = len(membros), contagem["Frequente"]
    analise = [f"{_pc(freq, total)}% de frequentes em {igreja.nome} ({freq} de {total})."]
    if fora := contagem["Não frequente"] + contagem["Membros a resgatar"]:
        analise.append(f"💡 {fora} não frequentes ou a resgatar: montar plano de visitas.")
    if contagem[SEM_DADOS]:
        analise.append(f"{contagem[SEM_DADOS]} sem classificação: atualizar no ACMS.")
    if rev := len(escola_sabatina.dados_revisar_classificacao(s, igreja.id)["candidatos"]):
        analise.append(f"💡 {rev} fora de Frequente, mas vêm à ES ou dizimam: revisar a classificação.")
    return {"itens": itens, "emitido_em": ref.isoformat() if ref else None, "analise": analise,
            "nota": "\"3. A transferir\" do ACMS foi contado como \"assiste em outra igreja adventista\"."}


def _fidelidade_pauta(s: Session, igreja: Igreja, membros: list[Membro], codigo: str, tipo: str) -> dict:
    v = _mais_recente(s, igreja, codigo)
    nome = "dizimistas" if tipo == "dizimo" else "ofertantes"
    itens = [_item(f"Porcentagem atual de {nome} (mês)", pct(v.valor) if v else None,
                   _rotulo_boletim(v) if v else "Power BI (igreja fora do boletim)",
                   (f"{v.pessoas} pessoas" if v and v.pessoas is not None else "")
                   + (f" · {v.crescimento:+.1f}% sobre o ano anterior".replace(".", ",")
                      if v and v.crescimento is not None else ""))]
    periodo, meses = _fidelidade(s, {m.id for m in membros}, tipo)
    regulares = sum(1 for n in meses.values() if n >= REGULAR)
    itens.append(_item(f"Regulares no {'dízimo' if tipo == 'dizimo' else 'ofertório'} ({REGULAR}+ meses em 12)",
                       f"{round(100 * regulares / len(membros))}% ({regulares} de {len(membros)})"
                       if periodo and membros else None,
                       f"fidelidade do ACMS até {mes_extenso(periodo)}" if periodo
                       else "fidelidade do ACMS (ainda não importada)"))
    itens.append(_item("Meta de crescimento da igreja", pct(v.meta) if v and v.meta is not None else None,
                       "meta do Power BI" if v and v.meta is not None else "definir na comissão"))
    nota = "Só regularidade e porcentagens, nunca valores. Ausência de registro não significa ausência de contribuição."
    if tipo == "oferta":
        nota += " O sistema não tem o número de pactuantes: o mais próximo são os ofertantes."
    analise = []
    reg_pc = _pc(regulares, len(membros)) if periodo and membros else None
    if v or reg_pc is not None:
        partes = ([f"{pct(v.valor)} no mês"] if v else []) + ([f"{reg_pc}% regulares"] if reg_pc is not None else [])
        analise.append(f"{nome.capitalize()} em {igreja.nome}: " + " · ".join(partes) + ".")
    else:
        analise.append(f"Sem dados de {nome} de {igreja.nome}: a comissão registra o número da tesouraria.")
    if v and v.meta is not None and v.valor is not None and v.meta > v.valor:
        analise.append(f"💡 Faltam {v.meta - v.valor:.0f} pontos percentuais para a meta ({pct(v.meta)}).")
    if v and v.crescimento is not None:
        analise.append(f"{'Cresceu' if v.crescimento >= 0 else 'Caiu'} {pct(abs(v.crescimento))} sobre o ano anterior.")
    if v and reg_pc is not None and v.valor is not None and reg_pc < v.valor - 5:
        analise.append("💡 Mais gente devolve no mês do que com constância: incentivar a regularidade.")
    if periodo and (fnr := sum(1 for m in membros if (m.classificacao or "").startswith("1.")
                                and meses.get(m.id, 0) < REGULAR)):
        analise.append(f"💡 {fnr} frequentes ainda sem {'dízimo' if tipo == 'dizimo' else 'oferta'} regular.")
    return {"itens": itens, "nota": nota, "analise": analise}


# ---------------- montagem ----------------

def dados_pauta(s: Session, igreja: Igreja, hoje: date, mes: int | None = None, todas: bool = False) -> dict:
    """A pauta da Comissão Intencional de uma igreja, já preenchida com o que o banco tem (WhatsApp, app e PDF).

    mes: 1–12 (padrão: o mês de hoje); todas=True traz as sete pautas do plano anual.
    """
    mes = mes or hoje.month
    codigos = tuple(PAUTAS) if todas else pautas_do_mes(mes)
    membros = _membros(s, igreja)
    pautas = []
    for cod in codigos:
        if cod == "novos_na_fe":
            corpo = _novos_na_fe(s, igreja, hoje, membros)
        elif cod == "novas_geracoes":
            corpo = _novas_geracoes(s, igreja, hoje, membros)
        elif cod == "roda_discipulado":
            corpo = _roda(s, igreja, hoje)
        elif cod == "relatorio_integrado":
            corpo = _relatorio_integrado(s, igreja)
        elif cod == "classificacao":
            corpo = _classificacao(s, igreja, membros)
        else:
            corpo = _fidelidade_pauta(s, igreja, membros, cod, "dizimo" if cod == "dizimistas" else "oferta")
        titulo, verbo, proposta = PAUTAS[cod]
        pautas.append({"codigo": cod, "titulo": titulo, "verbo": verbo, "proposta": proposta,
                       "campos_comissao": list(CAMPOS_COMISSAO[cod]), **corpo})
    itens = [i for p in pautas for i in p["itens"]]
    return {"igreja": {"id": igreja.id, "nome": igreja.nome}, "mes": mes, "mes_nome": MESES[mes - 1],
            "todas": todas, "pautas": pautas, "com_dados": sum(i["tem"] for i in itens), "total": len(itens),
            "faltam": [f"{p['titulo']}: {i['rotulo']}" for p in pautas for i in p["itens"] if not i["tem"]],
            "agenda": [{"mes": m, "mes_nome": MESES[m - 1], "pautas": [PAUTAS[c][0] for c in pautas_do_mes(m)]}
                       for m in range(1, 13)],
            "fonte": "Comissão Intencional - Plano Anual (7Mount) + ACMS, Minha ES, Power BI e fidelidade do ACMS"}


def dados_resumo(s: Session, igreja: Igreja, hoje: date) -> dict:
    """Para a ficha da igreja e a coluna do distrito: as pautas do mês e quantos itens já têm dado."""
    d = dados_pauta(s, igreja, hoje)
    return {"mes": d["mes"], "mes_nome": d["mes_nome"], "pautas": [p["titulo"] for p in d["pautas"]],
            "com_dados": d["com_dados"], "total": d["total"]}


# ---------------- pedido pelo grupo ----------------

MESES_SEM_ACENTO = [normalizar(m) for m in MESES]
RE_PEDIDO = re.compile(r"\bcomissao\s+intencional\b(?P<resto>.*)$")


def entender(texto: str) -> dict | None:
    """"comissão intencional de Sertaneja", "comissão intencional de março", "... em PDF", "plano anual".
    Devolve {"onde", "mes", "pdf", "todas"} ou None se não for pedido da comissão intencional."""
    t = normalizar(texto)
    if not (m := RE_PEDIDO.search(t)):
        return None
    resto = f" {m['resto']} "
    pdf = re.search(r"\s(em\s+)?pdf\s", resto) is not None
    resto = re.sub(r"\s(em\s+)?pdf\s", " ", resto)
    todas = re.search(r"\s(plano\s+anual|completa|todas(\s+as\s+pautas)?|ano\s+todo)\s", resto) is not None
    resto = re.sub(r"\s(plano\s+anual|completa|todas(\s+as\s+pautas)?|ano\s+todo)\s", " ", resto)
    mes = None
    for n, nome in enumerate(MESES_SEM_ACENTO, 1):
        if re.search(rf"\s{nome}\s", resto):
            mes, resto = n, re.sub(rf"\s((de|do|em|para)\s+)?{nome}\s", " ", resto)
            break
    onde = re.sub(r"^((de|da|do|em|na|no|para)\s+)+", "", " ".join(resto.split())).strip()
    return {"onde": "" if onde in ("distrito", "o distrito") else onde, "mes": mes, "pdf": pdf, "todas": todas}


# ---------------- WhatsApp (curto: a pauta completa fica no app e no PDF) ----------------

LINHA_MAX = 60  # WhatsApp: nada de linha comprida


# No WhatsApp, as linhas que mais dizem de cada pauta (as outras: primeiro item com dado)
DESTAQUE_WHATSAPP = {"classificacao": ("Frequente", "Total")}


def _linha_item(i: dict) -> str:
    linha = f"• {i['rotulo']}: {i['valor'] if i['tem'] else '_falta_'}"
    if len(linha) <= LINHA_MAX:
        return linha
    corte = linha[:LINHA_MAX - 1]
    return (corte.rsplit(", ", 1)[0] if ", " in corte else corte.rstrip(" ,·")) + " …"


def _curta(texto: str) -> str:
    """Uma linha do WhatsApp: corta na palavra, sem passar do limite."""
    if len(texto) <= LINHA_MAX:
        return texto
    return texto[:LINHA_MAX - 1].rsplit(" ", 1)[0].rstrip(" ,·:") + "…"


def texto_pauta(d: dict) -> str:
    """Até ~15 linhas, só da igreja pedida: o principal de cada pauta e o ponto mais importante da análise."""
    nome = d["igreja"]["nome"]
    rodape = (f"✅ {d['com_dados']} de {d['total']} itens preenchidos · ⚠️ {len(d['faltam'])} a levantar\n"
              "📱 Completa no app · 📄 peça *em PDF*")
    if len(d["pautas"]) > 3:  # plano anual: só o resumo; a análise de cada pauta vai no PDF e no app
        linhas = "\n".join(f"• {p['titulo']}: {sum(i['tem'] for i in p['itens'])}/{len(p['itens'])}"
                           for p in d["pautas"])
        return f"🎯 *Comissão Intencional — {nome}*\nPlano anual (todas as pautas)\n\n{linhas}\n\n{rodape}"
    blocos = [f"🎯 *Comissão Intencional — {nome}*\nPauta de {d['mes_nome']}"]
    for p in d["pautas"]:
        linhas = []
        if len(d["pautas"]) <= 2:  # com poucas pautas cabem os números principais
            com_dado = [i for i in p["itens"] if i["tem"]]
            destaque = [i for i in com_dado if i["rotulo"] in DESTAQUE_WHATSAPP.get(p["codigo"], ())]
            linhas += [_linha_item(i) for i in (destaque or com_dado)[:2] or p["itens"][:1]]
        if p.get("analise"):
            a = p["analise"][0]
            linhas.append(_curta(a if a.startswith("💡") else f"🔎 {a}"))
        blocos.append(f"*{p['titulo']}*\n" + "\n".join(linhas))
    blocos.append(rodape)
    return "\n\n".join(blocos)


def texto_distrito(pautas: list[dict]) -> str:
    if not pautas:
        return "🎯 *Comissão Intencional*\n\nNenhuma igreja no cadastro."
    d0 = pautas[0]
    linhas = "\n".join(f"• {d['igreja']['nome']}: {d['com_dados']} de {d['total']}" for d in pautas)
    titulo = "plano anual" if d0["todas"] else d0["mes_nome"]
    pautas_mes = "\n".join(f"• {p['titulo']}" for p in d0["pautas"])
    return (f"🎯 *Comissão Intencional — {titulo}*\n\n*Pautas*\n{pautas_mes}\n\n*Itens já preenchidos*\n{linhas}\n\n"
            f"Uma igreja: *comissão intencional de {d0['igreja']['nome']}*\n📱 Pauta completa no app")
