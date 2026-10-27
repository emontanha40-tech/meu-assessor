"""Agente 10 (parte de consulta) — perguntas sobre membros, cargos e igrejas pelo WhatsApp.

A IA só traduz a pergunta num pedido estruturado, escolhendo nomes EXATOS de igrejas,
cargos e departamentos a partir das listas do banco. A consulta é feita aqui, só leitura:
a IA nunca inventa nomes ou números.
"""
import json
from collections import Counter
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from assessor import auditoria
from assessor.agentes import membros_whatsapp
from assessor.agentes.base import Contexto, Resultado, com_historico
from assessor.comum import buscar_por_nome, igreja_por_nome, normalizar as normalizar_titulo
from assessor.indicadores import leituras, painel
from assessor.mordomia import fidelidade
from assessor.pastoral import escola_sabatina, liderancas
from assessor.ia.provedor import ProvedorIA
from assessor.models import Igreja, Lider, Membro
from assessor.pastoral.aniversarios import _idade, aniversariantes


PROMPT = """Você traduz perguntas de um pastor sobre os membros do distrito num pedido estruturado.
Hoje é {hoje}. Use SOMENTE os valores exatos das listas abaixo (copie igual, inclusive maiúsculas).

Igrejas: {igrejas}
Classificações: {classificacoes}
Cargos: {cargos}
Departamentos: {departamentos}

Indicadores oficiais (código: nome): {indicadores}

Responda SOMENTE com JSON:
{{"acao": "pessoa|cargo|oficiais|contar|listar|aniversarios|igrejas|igreja|indicador|boletim|fidelidade|
fidelidade_pessoa|escola_sabatina|es_pessoa|revisar_classificacao|outro", "nome": "", "igreja": "", "cargos": [], "departamentos": [], "classificacao": "", "sexo": "",
"mes": 0, "indicador": "", "tipo": ""}}

- pessoa: perguntas sobre alguém pelo nome ("telefone da Keila", "quem é o Joaquim"). nome = como foi dito.
- cargo: quem ocupa um cargo/departamento ("anciãos de Sertaneja", "diretor de jovens", "tesoureiros").
  Preencha cargos e/ou departamentos com TODOS os valores das listas que correspondem
  (ex.: diretor → "Diretor" e "Diretor(a)"; jovens → "Sociedade de Jovens Adventistas" e "Ministério Jovem";
  mulher → "WOMEN'S MINISTRIES"; crianças → "CHILDREN'S MINISTRIES"; ancião → cargo "Ancião(a)").
- oficiais: a liderança em geral de uma igreja ou do distrito ("quem são os líderes/oficiais de Sertaneja",
  "liderança de Uraí", "quem tem cargo em Congonhas"). NÃO liste cargos: deixe cargos e departamentos vazios.
- contar: "quantos membros/frequentes/homens…". listar: "quem está a resgatar em X", "lista de não frequentes".
- aniversarios: aniversariantes de um mês (mes = 1 a 12; "este mês" = mês de hoje).
- igrejas: visão geral do distrito ("como está o distrito", "resumo das igrejas", "visão geral").
- igreja: tudo sobre UMA igreja ("como está Sertaneja", "situação de Uraí", "me fala de Congonhas",
  "raio-x de Nova Fátima"). igreja = a igreja.
- indicador: um índice oficial ("quantos dizimistas em Uraí", "comunhão do distrito", "como estão os batismos",
  "estudos bíblicos de Sertaneja", "ofertantes"). indicador = código da lista; igreja = vazio para o distrito.
  "batismos"/"quantos batismos" → b_quant; "batismos de qualidade" → b_quali; "instrutores" → instrutores.
- fidelidade: regularidade no dízimo/oferta por igreja e classificação ("fidelidade no dízimo", "dizimistas por
  classificação em Sertaneja", "quantos dizimam regularmente", "dizimistas recorrentes, sazonais e pontuais",
  "quantos não dizimistas em Uraí"). igreja = vazio para o distrito.
  tipo = "dizimo" ou "oferta" (vazio = dizimo).
- fidelidade_pessoa: a fidelidade de UMA pessoa pelo nome ("fidelidade do João Pereira", "a Keila dizima?",
  "quantos meses o Pedro dizimou"). nome = como foi dito; tipo = "dizimo", "oferta" ou vazio (os dois).
- escola_sabatina: a Escola Sabatina de uma igreja ou do distrito ("como está a Escola Sabatina", "presença na ES
  de Cornélio", "quantos vieram à ES", "quem tem lição"). igreja = vazio para o distrito.
- es_pessoa: a participação de UMA pessoa na ES ("o Pedro vem à Escola Sabatina?", "presença da Maria na ES").
- revisar_classificacao: quem está fora de "Frequente" mas vem à ES ou dizima ("quem devo reclassificar",
  "revisar classificação", "quem está como não frequente mas vem").
- boletim: SÓ quando falar de pontos, monte, 7Mount ou boletim ("como ficou o boletim", "meus pontos", "em que
  monte estamos"). "Visão geral do distrito", "como está o distrito", "resumo das igrejas" → igrejas (não boletim).
- igreja: SEMPRE que a frase citar uma igreja da lista, em qualquer ação (inclusive fidelidade e
  escola_sabatina), igreja = o nome exato da lista ("dízimos de Nova Fátima" → "Nova Fátima").
  igreja = vazio quando for o distrito todo ou "por igreja". sexo = "M" ou "F" ou vazio.
- Se a mensagem for continuação ("e de Uraí?", "o segundo"), use a conversa recente."""


def _listas(s: Session) -> dict[str, list[str]]:
    return {
        "igrejas": list(s.scalars(select(Igreja.nome).order_by(Igreja.nome))),
        "classificacoes": [c for c in s.scalars(select(Membro.classificacao).distinct()) if c],
        "cargos": [c for c in s.scalars(select(Lider.cargo).distinct()) if c],
        "departamentos": [d for d in s.scalars(select(Lider.departamento).distinct()) if d],
    }


def _igreja_id(s: Session, nome: str) -> int | None:
    if not nome:
        return None
    igreja = igreja_por_nome(s, nome)
    return igreja.id if igreja else -1  # -1: pediu uma igreja que não existe


def _igreja_citada(texto: str, igrejas: list[str]) -> str:
    """A igreja citada na frase, quando a IA não preencheu (nome inteiro ou palavra própria, como "Fátima")."""
    frase = f" {normalizar_titulo(texto)} "
    achadas = [i for i in igrejas if f" {normalizar_titulo(i)} " in frase
               or any(len(p) >= 6 and f" {p} " in frase for p in normalizar_titulo(i).split())]
    return achadas[0] if len(achadas) == 1 else ""


def _nome_igreja(s: Session, igreja_id: int | None) -> str:
    return s.get(Igreja, igreja_id).nome if igreja_id else "Distrito"


def responder(texto: str, ctx: Contexto, ia: ProvedorIA) -> Resultado:
    s = ctx.s
    listas = _listas(s)
    if not listas["igrejas"]:
        return Resultado("pastoral", "Ainda não tenho o cadastro de membros. Ele vem da importação do ACMS.", "membros")
    sistema = PROMPT.format(hoje=ctx.agora.date().isoformat(),
                            indicadores=json.dumps(painel.nomes_indicadores(), ensure_ascii=False),
                            **{k: json.dumps(v, ensure_ascii=False) for k, v in listas.items()})
    r = ia.json_chat(sistema, com_historico(ctx, texto))
    acao = str(r.get("acao", "outro"))
    if not r.get("igreja") and acao not in ("pessoa", "fidelidade_pessoa", "es_pessoa"):
        r["igreja"] = _igreja_citada(texto, listas["igrejas"])
    igreja_id = _igreja_id(s, str(r.get("igreja") or ""))
    if igreja_id == -1:
        return Resultado("pastoral", f"Não achei a igreja \"{r.get('igreja')}\". As do distrito são: "
                                     f"{', '.join(listas['igrejas'])}.", "membros")
    classificacao = r.get("classificacao") if r.get("classificacao") in listas["classificacoes"] else ""
    sexo = r.get("sexo") if r.get("sexo") in ("M", "F") else ""

    if acao in ("oficiais", "cargo") and (pedido := liderancas.interpretar(texto)) and pedido["categorias"]:
        # a frase cita um grupo (anciãos, diáconos…): vem só esse grupo, nunca a liderança inteira
        return Resultado("pastoral", liderancas.responder(s, texto), "membros")
    if acao == "pessoa":
        texto_r = pessoa(s, str(r.get("nome") or ""), ctx.agora.date())
    elif acao == "cargo":
        cargos = [c for c in r.get("cargos") or [] if c in listas["cargos"]]
        deptos = [d for d in r.get("departamentos") or [] if d in listas["departamentos"]]
        texto_r = por_cargo(s, cargos, deptos, igreja_id)
    elif acao == "oficiais":
        texto_r = por_cargo(s, [], [], igreja_id, todos=True)
    elif acao == "contar":
        texto_r = contar(s, igreja_id, classificacao, sexo)
    elif acao == "listar":
        texto_r = listar(s, igreja_id, classificacao, sexo)
    elif acao == "aniversarios":
        mes = int(r.get("mes") or ctx.agora.month)
        texto_r = aniversarios_do_mes(s, mes if 1 <= mes <= 12 else ctx.agora.month, ctx.agora.year, igreja_id)
    elif acao == "igrejas":
        texto_r = painel.visao_distrito(s, ctx.agora.date())
    elif acao == "igreja" and igreja_id:
        texto_r = painel.ficha_igreja(s, s.get(Igreja, igreja_id), ctx.agora.date())
    elif acao == "igreja":
        texto_r = painel.visao_distrito(s, ctx.agora.date())
    elif acao == "boletim":
        texto_r = leituras.consultar(s)
    elif acao == "escola_sabatina":
        texto_r = escola_sabatina.resumo_igreja(s, igreja_id)
    elif acao == "es_pessoa":
        texto_r = escola_sabatina.pessoa(s, str(r.get("nome") or ""))
        auditoria.registrar(s, "es.pessoa", str(r.get("nome") or "")[:120], "consulta individual")
    elif acao == "revisar_classificacao":
        texto_r = escola_sabatina.revisar_classificacao(s, igreja_id)
    elif acao == "fidelidade":
        tipo = r.get("tipo") if r.get("tipo") in fidelidade.TIPOS else "dizimo"
        texto_r = fidelidade.por_igreja(s, igreja_id, tipo)
    elif acao == "fidelidade_pessoa":
        tipo = r.get("tipo") if r.get("tipo") in fidelidade.TIPOS else None
        texto_r = fidelidade.pessoa(s, str(r.get("nome") or ""), tipo)
        auditoria.registrar(s, "fidelidade.pessoa", str(r.get("nome") or "")[:120], "consulta individual")
    elif acao == "indicador":
        texto_r = painel.consultar_indicador(s, str(r.get("indicador") or ""),
                                             s.get(Igreja, igreja_id) if igreja_id else None)
    else:
        texto_r = ("Não entendi a pergunta sobre os membros. Tenta assim: \"anciãos de Sertaneja\", "
                   "\"telefone da Keila\", \"quantos frequentes em Uraí\" ou \"como está Sertaneja\".")
    if acao in ("contar", "listar", "cargo", "oficiais", "aniversarios"):
        texto_r += "\n\n" + painel.referencias(s)
    auditoria.registrar(s, f"membros.{acao}", _nome_igreja(s, igreja_id) if igreja_id else "distrito",
                        str(r.get("indicador") or r.get("classificacao") or "")[:80])
    return Resultado("pastoral", texto_r, "membros")


# ---------------- consultas (só leitura) ----------------
# Cada consulta tem a parte de dados (dados_*, lista completa, para o aplicativo) e o texto do grupo
# (membros_whatsapp.py, que mostra até MAX_LISTA nomes).

def _dados_ficha(s: Session, m: Membro, hoje: date) -> dict:
    cargos = [{"cargo": l.cargo, "departamento": l.departamento,
               "outra_igreja": _nome_igreja(s, l.igreja_id) if l.igreja_id != m.igreja_id else None}
              for l in s.scalars(select(Lider).where(Lider.membro_id == m.id).order_by(Lider.departamento))]
    return {"id": m.id, "nome": m.nome, "igreja": _nome_igreja(s, m.igreja_id),
            "nascimento": m.data_nascimento.isoformat() if m.data_nascimento else None,
            "idade": _idade(m, hoje) if m.data_nascimento else None,
            "whatsapp": m.wa_destino or None,
            "telefones_acms": ", ".join(t for t in (m.celular, m.outros_telefones) if t),
            "email": m.email or "", "cargos": cargos,
            "situacao": m.classificacao.split(". ", 1)[-1] if m.classificacao else "",
            "batismo": m.data_batismo.isoformat() if m.data_batismo else None, "e_membro": m.e_membro}


def dados_pessoa(s: Session, nome: str, hoje: date) -> dict:
    """A ficha da pessoa pedida; com vários nomes parecidos (até 8), só os nomes para escolher."""
    achados = buscar_por_nome(s, nome)
    d = {"pedido": nome, "achados": len(achados), "opcoes": [], "pessoa": None}
    if len(achados) == 1:
        d["pessoa"] = _dados_ficha(s, achados[0], hoje)
    elif 1 < len(achados) <= 8:
        d["opcoes"] = [{"nome": m.nome, "igreja": _nome_igreja(s, m.igreja_id)} for m in achados]
    return d


def pessoa(s: Session, nome: str, hoje: date) -> str:
    return membros_whatsapp.pessoa(dados_pessoa(s, nome, hoje))


MAX_CARGOS_NO_TITULO = 4


def dados_por_cargo(s: Session, cargos: list[str], deptos: list[str], igreja_id: int | None,
                    todos: bool = False, titulo: str | None = None) -> dict:
    """Quem ocupa os cargos pedidos. Cada pessoa aparece uma vez, com os cargos dela."""
    if titulo:
        pass  # título dado por quem pediu (ex.: "Anciãos" para o departamento Ancionato/Diretoria)
    elif todos or len(cargos) + len(deptos) > MAX_CARGOS_NO_TITULO:
        titulo = "Líderes e oficiais"
    else:
        titulo = " / ".join(cargos) + (" de " if cargos and deptos else "") + " / ".join(deptos)
    d = {"valido": bool(todos or cargos or deptos), "titulo": titulo, "por_igreja": not igreja_id,
         "onde": _nome_igreja(s, igreja_id) if igreja_id else "distrito", "pessoas": []}
    if not d["valido"]:
        return d
    q = select(Lider).join(Membro, Membro.id == Lider.membro_id)
    if cargos:
        q = q.where(Lider.cargo.in_(cargos))
    if deptos:
        q = q.where(Lider.departamento.in_(deptos))
    if igreja_id:
        q = q.where(Lider.igreja_id == igreja_id)
    por_pessoa: dict[int, list[Lider]] = {}
    for l in s.scalars(q.order_by(Lider.departamento, Lider.cargo)):
        por_pessoa.setdefault(l.membro_id, []).append(l)
    from assessor.pastoral import liderancas
    tipos = {i.id: i.tipo for i in s.scalars(select(Igreja))}  # igreja organizada ou grupo (do ACMS)
    d["tipo_igreja"] = tipos.get(igreja_id, "") if igreja_id else ""
    for mid in sorted(por_pessoa, key=lambda mid: normalizar_titulo(s.get(Membro, mid).nome)):
        m = s.get(Membro, mid)
        cargos, vistos = [], set()
        for l in sorted(por_pessoa[mid], key=lambda l: liderancas.ordem_departamento(
                liderancas.rotulo_departamento(l.departamento, tipos.get(l.igreja_id, "")))):
            tipo = tipos.get(l.igreja_id, "")
            cargo, dep = liderancas.rotulo_cargo(l.cargo), liderancas.rotulo_departamento(l.departamento, tipo)
            if (cargo, dep) in vistos:  # o mesmo cargo repetido no ACMS aparece uma vez
                continue
            vistos.add((cargo, dep))
            cargos.append({"cargo": cargo, "departamento": dep, "cargo_acms": l.cargo,
                           "departamento_acms": l.departamento or "", "tipo_igreja": tipo,
                           "outra_igreja": _nome_igreja(s, l.igreja_id) if l.igreja_id != m.igreja_id else None})
        d["pessoas"].append({"id": m.id, "nome": m.nome, "igreja": _nome_igreja(s, m.igreja_id),
                             "whatsapp": m.wa_destino or None, "cargos": cargos})
    # por categoria (departamento do ACMS), na ordem dos departamentos centrais da igreja
    grupos: dict[str, list] = {}
    for p in d["pessoas"]:
        for c in p["cargos"]:
            lista = grupos.setdefault(c["departamento"], [])
            mesma = next((x for x in lista if x["id"] == p["id"]), None)
            if mesma is not None:  # dois cargos no mesmo departamento: uma linha, os cargos juntos
                mesma["cargo"] += f", {c['cargo']}"
                continue
            lista.append({**{k: p[k] for k in ("id", "nome", "igreja", "whatsapp")},
                          "cargo": c["cargo"], "outra_igreja": c["outra_igreja"]})
    d["por_departamento"] = [{"departamento": dep, "pessoas": grupos[dep]}
                             for dep in sorted(grupos, key=liderancas.ordem_departamento)]
    d["todos"] = todos
    d["avisos"] = liderancas.avisos_acms(d["pessoas"], todos, d["onde"], d["tipo_igreja"])
    return d


def por_cargo(s: Session, cargos: list[str], deptos: list[str], igreja_id: int | None, todos: bool = False,
              titulo: str | None = None) -> str:
    return membros_whatsapp.por_cargo(dados_por_cargo(s, cargos, deptos, igreja_id, todos, titulo))


def _filtrar(s: Session, igreja_id: int | None, classificacao: str, sexo: str):
    q = select(Membro).where(Membro.e_membro)
    if igreja_id:
        q = q.where(Membro.igreja_id == igreja_id)
    if classificacao:
        q = q.where(Membro.classificacao == classificacao)
    if sexo:
        q = q.where(Membro.sexo == sexo)
    return q


def _descr(s, igreja_id, classificacao, sexo) -> str:
    partes = ["membros"]
    if sexo:
        partes = ["homens" if sexo == "M" else "mulheres"]
    if classificacao:
        rotulo = classificacao.split(". ", 1)[-1].lower()
        partes.append(rotulo + "s" if rotulo.endswith("frequente") else rotulo)  # frequentes / a resgatar
    partes.append(f"em {_nome_igreja(s, igreja_id)}" if igreja_id else "no distrito")
    return " ".join(partes)


def _filtros(s: Session, igreja_id: int | None, classificacao: str, sexo: str) -> dict:
    return {"igreja": _nome_igreja(s, igreja_id) if igreja_id else None, "classificacao": classificacao,
            "sexo": sexo, "descricao": _descr(s, igreja_id, classificacao, sexo)}


def dados_contar(s: Session, igreja_id: int | None, classificacao: str, sexo: str) -> dict:
    pessoas = list(s.scalars(_filtrar(s, igreja_id, classificacao, sexo)))
    por = []
    if not classificacao and pessoas:
        cont = Counter(p.classificacao.split(". ", 1)[-1] or "sem classificação" for p in pessoas)
        por = [{"classificacao": k, "total": v} for k, v in sorted(cont.items(), key=lambda kv: -kv[1])]
    return {**_filtros(s, igreja_id, classificacao, sexo), "total": len(pessoas), "por_classificacao": por}


def contar(s: Session, igreja_id: int | None, classificacao: str, sexo: str) -> str:
    return membros_whatsapp.contar(dados_contar(s, igreja_id, classificacao, sexo))


def dados_listar(s: Session, igreja_id: int | None, classificacao: str, sexo: str) -> dict:
    pessoas = s.scalars(_filtrar(s, igreja_id, classificacao, sexo).order_by(Membro.igreja_id, Membro.nome))
    return {**_filtros(s, igreja_id, classificacao, sexo), "por_igreja": not igreja_id,
            "pessoas": [{"id": m.id, "nome": m.nome, "igreja": _nome_igreja(s, m.igreja_id)} for m in pessoas]}


def listar(s: Session, igreja_id: int | None, classificacao: str, sexo: str) -> str:
    return membros_whatsapp.listar(dados_listar(s, igreja_id, classificacao, sexo))


def dados_aniversarios_mes(s: Session, mes: int, ano: int, igreja_id: int | None) -> dict:
    d = {"mes": mes, "ano": ano, "igreja": _nome_igreja(s, igreja_id) if igreja_id else None, "aniversariantes": []}
    for dia in (date(ano, mes, n) for n in range(1, 32) if _valida(ano, mes, n)):
        for m in aniversariantes(s, dia):
            if igreja_id and m.igreja_id != igreja_id:
                continue
            d["aniversariantes"].append({"data": dia.isoformat(), "id": m.id, "nome": m.nome,
                                         "idade": _idade(m, dia), "igreja": _nome_igreja(s, m.igreja_id)})
    return d


def aniversarios_do_mes(s: Session, mes: int, ano: int, igreja_id: int | None) -> str:
    return membros_whatsapp.aniversarios_do_mes(dados_aniversarios_mes(s, mes, ano, igreja_id))


def _valida(ano: int, mes: int, dia: int) -> bool:
    try:
        date(ano, mes, dia)
        return True
    except ValueError:
        return False

