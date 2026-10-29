"""Abas de consulta do planejamento (pedido do pastor, 28/10/2026): meu itinerário, agenda da ANP por ano e
itinerário dos departamentais.

Só leitura, direto dos PDFs que o assessor já leu (nada vem do Google, nada é alterado). Em cada dia vale o PDF mais
novo que cobre aquele dia (`sincronizacao.eventos_vigentes`). Por igreja: cada compromisso do itinerário é ligado à
igreja citada no título ou no local (nome ou apelido ensinado), e o distrito tem uma linha por igreja, inclusive as
que ainda não têm atendimento no ano.
"""
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from assessor.anp import sincronizacao
from assessor.comum import normalizar
from assessor.models import AgendaFonte, Documento, EventoAnp, Igreja
from assessor.pastoral.liderancas import igreja_da_frase

TIPOS = {
    "itinerario": {"titulo": "Meu itinerário", "por_igreja": True,
                   "sem_fonte": "Ainda não tenho o seu itinerário de {ano}. Mande o PDF no grupo do WhatsApp e "
                                "responda que é o seu itinerário."},
    "anp": {"titulo": "Agenda e calendário da ANP", "por_igreja": False,
            "sem_fonte": "Ainda não tenho a agenda da ANP de {ano}. Quando a Associação publicar, mande o PDF no "
                         "grupo do WhatsApp."},
    "departamentais": {"titulo": "Itinerário dos departamentais", "por_igreja": True,
                       "sem_fonte": "Ainda não tenho o itinerário dos departamentais de {ano}. A leitura desse PDF "
                                    "está sendo preparada: por enquanto, mande o arquivo ao Claude no PC."},
}


def anos_disponiveis(s: Session, tipo: str, hoje: date) -> list[int]:
    """Os anos com eventos lidos desse tipo, mais o ano atual e o próximo (para o planejamento)."""
    anos = {hoje.year, hoje.year + 1}
    for (d,) in s.execute(select(EventoAnp.data_inicio).join(AgendaFonte, AgendaFonte.id == EventoAnp.fonte_id)
                          .where(AgendaFonte.tipo == tipo, AgendaFonte.status == "processada",
                                 EventoAnp.status != "ignorado")):
        anos.add(d.year)
    return sorted(anos)


def dados_consulta(s: Session, tipo: str, ano: int, hoje: date, igreja: Igreja | None = None) -> dict:
    info = TIPOS[tipo]
    eventos = sincronizacao.eventos_vigentes(s, tipo, date(ano, 1, 1), date(ano, 12, 31))
    nomes = [ig.nome for ig in s.scalars(select(Igreja))]
    cache: dict[str, str | None] = {}

    def igreja_do(e: EventoAnp) -> str | None:
        texto = f"{e.titulo} {e.local}"
        if texto not in cache:
            # o nome completo vale primeiro (igrejas com uma palavra em comum, ex.: "Cornélio Procópio Central" e
            # "Cornélio Procópio Vila Nova"); depois, palavra própria e apelido ensinado pelo pastor
            frase = f" {normalizar(texto)} "
            inteiras = {n for n in nomes if f" {normalizar(n)} " in frase}
            if len(inteiras) == 1:
                cache[texto] = inteiras.pop()
            else:
                ig, _ = igreja_da_frase(s, texto)
                cache[texto] = ig.nome if ig else None
        return cache[texto]

    itens = [{"inicio": e.data_inicio.isoformat(), "fim": (e.data_fim or e.data_inicio).isoformat(),
              "hora": f"{e.hora_inicio:%H:%M}" if e.hora_inicio else None,
              "hora_fim": f"{e.hora_fim:%H:%M}" if e.hora_fim else None,
              "titulo": e.titulo.strip(), "local": (e.local or "").strip(), "departamento": e.departamento or "",
              "igreja": igreja_do(e) if info["por_igreja"] else None,
              "revisar": e.status == "extraido", "fonte_id": e.fonte_id} for e in eventos]

    por_igreja = None
    if info["por_igreja"]:
        por_igreja = []
        for ig in s.scalars(select(Igreja).order_by(Igreja.nome)):
            datas = sorted(date.fromisoformat(i["inicio"]) for i in itens if i["igreja"] == ig.nome)
            por_igreja.append({"igreja": ig.nome, "atendimentos": len(datas),
                               "ultimo": max((d for d in datas if d <= hoje), default=None),
                               "proximo": min((d for d in datas if d > hoje), default=None)})
        if igreja is not None:
            itens = [i for i in itens if i["igreja"] == igreja.nome]

    fontes = []
    for fid in sorted({i["fonte_id"] for i in itens}):
        f = s.get(AgendaFonte, fid)
        periodo = sincronizacao.periodo_da_fonte(s, fid)
        fontes.append({"pdf": s.get(Documento, f.documento_id).nome, "versao": f.versao,
                       "lido_em": f.processado_em.date().isoformat() if f.processado_em else None,
                       "de": periodo[0].isoformat() if periodo else None,
                       "ate": periodo[1].isoformat() if periodo else None})
    for i in itens:
        del i["fonte_id"]
    return {"tipo": tipo, "titulo": info["titulo"], "ano": ano, "anos": anos_disponiveis(s, tipo, hoje),
            "hoje": hoje.isoformat(), "igreja": igreja.nome if igreja is not None and info["por_igreja"] else None,
            "eventos": itens, "por_igreja": por_igreja, "fontes": fontes,
            "sem_fonte": info["sem_fonte"].format(ano=ano) if not eventos else None}
