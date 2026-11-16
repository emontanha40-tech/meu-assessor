"""Rotas /api/v1 do aplicativo (Pastor One): SÓ LEITURA, sobre as mesmas funções dados_* que o WhatsApp usa.

- Toda rota (menos o login) exige a sessão (cookie HttpOnly, SameSite=Strict).
- Dado restrito (🔒: fidelidade, finanças pessoais, Escola Sabatina por pessoa, "quem reclassificar", detalhe de
  visita) exige o código de 6 dígitos confirmado nos últimos 10 minutos e fica na auditoria (canal "app").
- Nenhuma rota altera dados do assessor (as ações virão depois, com confirmação).
- As portas só atendem este computador (127.0.0.1, ver docker-compose.yml).
"""
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from assessor import alertas, auditoria, automacoes
from assessor.agentes import acompanhamento, agenda, membros, registro
from assessor.agentes.base import FUSO, Contexto
from assessor.api import acesso
from assessor.autorizacao import ContextoAutorizado
from assessor.config import get_settings
from assessor.ia import custos
from assessor.indicadores import leituras, lembrete, painel
from assessor.indicadores.catalogo import CATALOGO
from assessor.models import Igreja, SessaoApp, UsuarioApp
from assessor.mordomia import fidelidade
from assessor.pastoral import aniversarios, escola_sabatina, novos_na_fe
from assessor.planejamento import consulta as planejamento
from assessor.relatorios import pdf

COOKIE = "pastorone_sessao"
router = APIRouter(prefix="/api/v1", tags=["aplicativo"])


# ---------------- dependências ----------------

def obter_sessao_factory():
    from assessor.db import SessionLocal
    return SessionLocal


def obter_agenda_factory():
    from assessor.main import agenda_google  # import tardio: main inclui estas rotas
    return agenda_google


def banco(fabrica=Depends(obter_sessao_factory)) -> Iterator[Session]:
    with fabrica() as s:
        yield s


def agora() -> datetime:
    return datetime.now(FUSO)


@dataclass(frozen=True)
class IdentidadeAutenticada:
    sessao: SessaoApp
    contexto: ContextoAutorizado


def identidade_autenticada(request: Request, s: Session = Depends(banco)) -> IdentidadeAutenticada:
    token = request.cookies.get(COOKIE) or request.headers.get("authorization", "").removeprefix("Bearer ").strip()
    se = acesso.sessao(s, token, agora())
    if se is None:
        raise HTTPException(401, "entre no aplicativo de novo")
    contexto = acesso.contexto_da_sessao(s, se)
    if contexto is None:
        raise HTTPException(401, "entre no aplicativo de novo")
    return IdentidadeAutenticada(se, contexto)


def contexto_autorizado(identidade: IdentidadeAutenticada = Depends(identidade_autenticada)) -> ContextoAutorizado:
    """Dependência inicial para operações com propriedade explícita, sem tenant inventado."""
    return identidade.contexto


def sessao_valida(identidade: IdentidadeAutenticada = Depends(identidade_autenticada),
                  s: Session = Depends(banco)) -> SessaoApp:
    # As consultas pastorais legadas ainda são globais. Recusar ambiguidade em vez
    # de escolher o primeiro usuário ou sugerir que já existe isolamento por tenant.
    ativos = s.scalar(select(func.count()).select_from(UsuarioApp).where(UsuarioApp.ativo))
    if ativos != 1:
        raise HTTPException(403, "acesso individual indisponível: configuração de usuários precisa de revisão")
    return identidade.sessao


def restrito(acao: str):
    """Dado 🔒: exige o código confirmado há pouco e registra na auditoria."""
    def checar(se: SessaoApp = Depends(sessao_valida), s: Session = Depends(banco)) -> SessaoApp:
        if not acesso.confirmado_recentemente(se, agora()):
            raise HTTPException(403, {"precisa_confirmar": True, "mensagem": "confirme o código de 6 dígitos"})
        auditoria.registrar(s, acao, "", "consulta no aplicativo", canal="app",
                            usuario=s.get(UsuarioApp, se.usuario_id).nome)
        return se
    return checar


def _igreja(s: Session, igreja_id: int | None) -> Igreja | None:
    if igreja_id is None:
        return None
    if (ig := s.get(Igreja, igreja_id)) is None:
        raise HTTPException(404, "igreja não encontrada")
    return ig


def _data(texto: str | None, padrao: date) -> date:
    try:
        return date.fromisoformat(texto) if texto else padrao
    except ValueError as e:
        raise HTTPException(422, "data no formato AAAA-MM-DD") from e


# ---------------- entrada e saída ----------------

class Entrada(BaseModel):
    usuario: str
    senha: str
    codigo: str


class Codigo(BaseModel):
    codigo: str


@router.post("/entrar")
def entrar(dados: Entrada, resposta: Response, s: Session = Depends(banco)) -> dict:
    token = acesso.login(s, dados.usuario, dados.senha, dados.codigo, agora())
    auditoria.registrar(s, "app.entrar", "", "ok" if token else "recusado", canal="app", usuario=dados.usuario[:80])
    if token is None:
        raise HTTPException(401, "usuário, senha ou código não conferem (ou acesso bloqueado por 15 minutos)")
    resposta.set_cookie(COOKIE, token, httponly=True, samesite="strict", secure=get_settings().app_cookie_seguro,
                        max_age=int(acesso.SESSAO_MAXIMA.total_seconds()), path="/api")
    return {"ok": True}


@router.post("/confirmar")
def confirmar(dados: Codigo, se: SessaoApp = Depends(sessao_valida), s: Session = Depends(banco)) -> dict:
    if not acesso.confirmar(s, se, dados.codigo, agora()):
        raise HTTPException(401, "código não confere")
    return {"ok": True, "vale_por_minutos": int(acesso.CONFIRMACAO_RESTRITO.total_seconds() // 60)}


@router.post("/sair")
def sair(resposta: Response, contexto: ContextoAutorizado = Depends(contexto_autorizado),
         identidade: IdentidadeAutenticada = Depends(identidade_autenticada), s: Session = Depends(banco)) -> dict:
    # Sair continua disponível mesmo se houver ambiguidade de usuários na beta.
    acesso.encerrar_sessao_autorizada(s, contexto, identidade.sessao.id)
    from assessor.api import conversas
    conversas.encerrar(identidade.sessao.id)  # a conversa com o assistente unificado acaba junto com a sessão
    resposta.delete_cookie(COOKIE, path="/api")
    return {"ok": True}


@router.get("/eu")
def eu(se: SessaoApp = Depends(sessao_valida), s: Session = Depends(banco)) -> dict:
    return {"usuario": s.get(UsuarioApp, se.usuario_id).nome,
            "restrito_liberado": acesso.confirmado_recentemente(se, agora()),
            "demo": get_settings().modo_demo}  # o app mostra a faixa "DADOS DE TESTE"


# ---------------- igrejas e indicadores ----------------

@router.get("/igrejas")
def igrejas(_=Depends(sessao_valida), s: Session = Depends(banco)) -> list[dict]:
    return [{"id": i.id, "nome": i.nome} for i in s.scalars(select(Igreja).order_by(Igreja.nome))]


@router.get("/distrito")
def distrito(_=Depends(sessao_valida), s: Session = Depends(banco)) -> dict:
    return painel.dados_distrito(s, agora().date())


@router.get("/igrejas/{igreja_id}")
def ficha_igreja(igreja_id: int, _=Depends(sessao_valida), s: Session = Depends(banco)) -> dict:
    return painel.dados_ficha_igreja(s, _igreja(s, igreja_id), agora().date())


@router.get("/catalogo")
def catalogo(_=Depends(sessao_valida)) -> dict:
    """Boletins e indicadores (código e nome), para os seletores do aplicativo."""
    return {"boletins": [{"codigo": b, "indicadores": [{"codigo": i.codigo, "nome": i.nome} for i in CATALOGO[b]]}
                         for b in CATALOGO]}


@router.get("/indicadores/{codigo}/historico")
def indicador_historico(codigo: str, igreja_id: int | None = None, _=Depends(sessao_valida),
                        s: Session = Depends(banco)) -> dict:
    return painel.dados_historico(s, codigo, _igreja(s, igreja_id))


@router.get("/indicadores/{codigo}")
def indicador(codigo: str, igreja_id: int | None = None, _=Depends(sessao_valida),
              s: Session = Depends(banco)) -> dict:
    return painel.dados_indicador(s, codigo, _igreja(s, igreja_id))


@router.get("/boletins/{boletim}")
def boletim(boletim: str, periodo: str | None = None, _=Depends(sessao_valida), s: Session = Depends(banco)) -> dict:
    if boletim not in CATALOGO:
        raise HTTPException(404, "boletim desconhecido (c1s1 ou bim)")
    periodo = periodo or leituras.ultimo_periodo(s, boletim)
    if not periodo or (d := leituras.dados_resumo(s, periodo, boletim)) is None:
        raise HTTPException(404, "boletim sem leitura gravada nesse mês")
    return d


@router.get("/leituras")
def leituras_mensais(_=Depends(sessao_valida), s: Session = Depends(banco)) -> dict:
    return lembrete.dados_leituras(s, agora().date())


@router.get("/fontes")
def fontes(_=Depends(sessao_valida), s: Session = Depends(banco)) -> dict:
    return painel.dados_referencias(s)


# ---------------- mordomia e Escola Sabatina (restritos) ----------------

@router.get("/fidelidade")
def fidelidade_por_igreja(tipo: str = "dizimo", igreja_id: int | None = None,
                          _=Depends(restrito("app.fidelidade")), s: Session = Depends(banco)) -> dict:
    if tipo not in fidelidade.TIPOS:
        raise HTTPException(422, "tipo: dizimo ou oferta")
    return fidelidade.dados_por_igreja(s, _igreja(s, igreja_id).id if igreja_id else None, tipo)


@router.get("/fidelidade/pessoa")
def fidelidade_pessoa(nome: str, tipo: str | None = None, _=Depends(restrito("app.fidelidade.pessoa")),
                      s: Session = Depends(banco)) -> dict:
    return fidelidade.dados_pessoa(s, nome, tipo if tipo in fidelidade.TIPOS else None)


class ConsultaPessoa(BaseModel):
    nome: str
    tipo: str | None = None


@router.post("/fidelidade/pessoa")
def fidelidade_pessoa_consulta(c: ConsultaPessoa, _=Depends(restrito("app.fidelidade.pessoa")),
                               s: Session = Depends(banco)) -> dict:
    """A mesma consulta 🔒 (inclui mês e valor, se importados), com o nome no corpo do pedido: nome de membro
    não aparece no endereço nem nos registros do servidor. Não altera dados."""
    if len(c.nome.strip()) < 2:
        raise HTTPException(422, "escreva o nome")
    return fidelidade.dados_pessoa(s, c.nome.strip()[:120], c.tipo if c.tipo in fidelidade.TIPOS else None)


@router.get("/escola-sabatina")
def escola_sabatina_resumo(igreja_id: int | None = None, _=Depends(sessao_valida),
                           s: Session = Depends(banco)) -> dict:
    return escola_sabatina.dados_resumo(s, _igreja(s, igreja_id).id if igreja_id else None)


@router.get("/escola-sabatina/pessoa")
def escola_sabatina_pessoa(nome: str, _=Depends(restrito("app.es.pessoa")), s: Session = Depends(banco)) -> dict:
    return escola_sabatina.dados_pessoa(s, nome)


@router.get("/escola-sabatina/reclassificar")
def reclassificar(igreja_id: int | None = None, _=Depends(restrito("app.revisar_classificacao")),
                  s: Session = Depends(banco)) -> dict:
    return escola_sabatina.dados_revisar_classificacao(s, _igreja(s, igreja_id).id if igreja_id else None)


# ---------------- membros e aniversários ----------------

@router.get("/membros/pessoa")
def membro_pessoa(nome: str, _=Depends(sessao_valida), s: Session = Depends(banco)) -> dict:
    return membros.dados_pessoa(s, nome, agora().date())


def _sexo(texto: str) -> str:
    """"masculino", "homens", "M" → "M" (como no cadastro): a MESMA regra do cérebro do WhatsApp. Antes a rota comparava o
    texto cru e "masculino" dava zero (achado na equivalência WhatsApp × Voice, 13/11/2026). Valor que não é homem nem mulher
    dá 422: nunca vira "sem filtro" (o total de membros passaria por resposta de homens ou mulheres)."""
    from assessor.ia.ferramentas import _sexo as regra_do_cerebro
    sexo = regra_do_cerebro(texto)
    if (texto or "").strip() and not sexo:
        raise HTTPException(422, "sexo inválido: use homens/masculino/M ou mulheres/feminino/F")
    return sexo


@router.get("/membros/contagem")
def membros_contagem(igreja_id: int | None = None, classificacao: str = "", sexo: str = "",
                     _=Depends(sessao_valida), s: Session = Depends(banco)) -> dict:
    return membros.dados_contar(s, _igreja(s, igreja_id).id if igreja_id else None, classificacao, _sexo(sexo))


@router.get("/membros")
def membros_lista(igreja_id: int | None = None, classificacao: str = "", sexo: str = "",
                  _=Depends(sessao_valida), s: Session = Depends(banco)) -> dict:
    return membros.dados_listar(s, _igreja(s, igreja_id).id if igreja_id else None, classificacao, _sexo(sexo))


@router.get("/lideres")
def lideres(igreja_id: int | None = None, cargo: list[str] | None = Query(None),
            departamento: list[str] | None = Query(None),
            _=Depends(sessao_valida), s: Session = Depends(banco)) -> dict:
    cargos, deptos = cargo or [], departamento or []
    return membros.dados_por_cargo(s, cargos, deptos, _igreja(s, igreja_id).id if igreja_id else None,
                                   todos=not cargos and not deptos)


@router.get("/aniversarios/hoje")
def aniversarios_hoje(_=Depends(sessao_valida), s: Session = Depends(banco)) -> dict:
    return aniversarios.dados_lista_do_dia(s, agora().date())


@router.get("/aniversarios/proximos")
def aniversarios_proximos(dias: int = 7, _=Depends(sessao_valida), s: Session = Depends(banco)) -> dict:
    return aniversarios.dados_semana(s, agora().date(), max(1, min(dias, 60)))


@router.get("/aniversarios/mes/{mes}")
def aniversarios_mes(mes: int, igreja_id: int | None = None, _=Depends(sessao_valida),
                     s: Session = Depends(banco)) -> dict:
    if not 1 <= mes <= 12:
        raise HTTPException(422, "mês de 1 a 12")
    return membros.dados_aniversarios_mes(s, mes, agora().year, _igreja(s, igreja_id).id if igreja_id else None)


@router.get("/novos-na-fe")
def novos_na_fe_rota(igreja_id: int | None = None, meses: int = novos_na_fe.JANELA_MESES, classificacao: str = "",
                     _=Depends(sessao_valida), s: Session = Depends(banco)) -> dict:
    if not 1 <= meses <= novos_na_fe.MAX_MESES:
        raise HTTPException(422, f"meses de 1 a {novos_na_fe.MAX_MESES}")
    try:  # classificacao é o valor EXATO do cadastro (ex.: "1. Frequente"); outro valor é recusado
        return novos_na_fe.dados_novos_na_fe(s, agora().date(), _igreja(s, igreja_id).id if igreja_id else None,
                                             meses, classificacao)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


# ---------------- acompanhamento pastoral ----------------

@router.get("/visitas")
def visitas(inicio: str | None = None, fim: str | None = None, _=Depends(sessao_valida),
            s: Session = Depends(banco)) -> dict:
    hoje = agora().date()
    return acompanhamento.dados_visitas_periodo(s, _data(inicio, hoje.replace(day=1)), _data(fim, hoje))


@router.get("/visitas/{numero}/detalhes")
def visita_detalhes(numero: int, _=Depends(restrito("app.visita.detalhes")), s: Session = Depends(banco)) -> dict:
    return acompanhamento.dados_detalhes_visita(s, numero)


@router.get("/sem-visita")
def sem_visita(igreja_id: int | None = None, _=Depends(sessao_valida), s: Session = Depends(banco)) -> dict:
    return acompanhamento.dados_sem_visita(s, _igreja(s, igreja_id).id if igreja_id else None, agora().date())


@router.get("/estudos")
def estudos(_=Depends(sessao_valida), s: Session = Depends(banco)) -> dict:
    return acompanhamento.dados_estudos(s)


@router.get("/relatorio-pastoral")
def relatorio_pastoral(inicio: str | None = None, fim: str | None = None, _=Depends(sessao_valida),
                       s: Session = Depends(banco)) -> dict:
    hoje = agora().date()
    return acompanhamento.dados_relatorio(s, _data(inicio, hoje.replace(day=1)), _data(fim, hoje))


# ---------------- agenda e finanças pessoais ----------------

@router.get("/agenda")
def agenda_periodo(inicio: str | None = None, fim: str | None = None, categoria: str | None = None,
                   _=Depends(sessao_valida), s: Session = Depends(banco),
                   agenda_factory=Depends(obter_agenda_factory)) -> dict:
    if (api := agenda_factory(s)) is None:
        raise HTTPException(503, "Google Agenda não conectada")
    hoje = agora().date()
    ini = _data(inicio, hoje)
    return agenda.dados_consulta(Contexto(s=s, agenda=api, agora=agora()), ini, _data(fim, ini), categoria=categoria)


@router.get("/agenda/hoje")
def agenda_hoje(_=Depends(sessao_valida), s: Session = Depends(banco),
                agenda_factory=Depends(obter_agenda_factory)) -> dict:
    if (api := agenda_factory(s)) is None:
        raise HTTPException(503, "Google Agenda não conectada")
    return agenda.dados_resumo_dia(Contexto(s=s, agenda=api, agora=agora()))


@router.get("/financas/mes")
def financas_mes(_=Depends(restrito("app.financas")), s: Session = Depends(banco)) -> dict:
    return registro.dados_mes(s, agora().date(), maiores=5) or {"ate": agora().date().isoformat(), "vazio": True}


@router.get("/financas/ontem")
def financas_ontem(_=Depends(restrito("app.financas")), s: Session = Depends(banco)) -> dict:
    return registro.dados_ontem(s, agora().date())


# ---------------- relatórios em PDF (restritos: trazem a fidelidade por igreja) ----------------

def _pdf(conteudo: bytes, nome: str) -> Response:
    return Response(conteudo, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{nome}"'})


@router.get("/relatorios/distrito.pdf")
def relatorio_distrito(_=Depends(restrito("app.relatorio.distrito")), s: Session = Depends(banco)) -> Response:
    d = pdf.dados_relatorio_distrito(s, agora().date())
    return _pdf(pdf.pdf_distrito(d), pdf.nome_arquivo(d))


@router.get("/relatorios/igreja/{igreja_id}.pdf")
def relatorio_igreja(igreja_id: int, _=Depends(restrito("app.relatorio.igreja")),
                     s: Session = Depends(banco)) -> Response:
    d = pdf.dados_relatorio_igreja(s, _igreja(s, igreja_id), agora().date())
    return _pdf(pdf.pdf_igreja(d), pdf.nome_arquivo(d))


# ---------------- sistema ----------------

@router.get("/automacoes")
def automacoes_painel(_=Depends(sessao_valida), s: Session = Depends(banco)) -> dict:
    return automacoes.dados_painel(s, agora())


# ---------------- comissão de nomeações ----------------

@router.get("/nomeacoes/{igreja_id}")
def nomeacoes_quadro(igreja_id: int, _=Depends(sessao_valida), s: Session = Depends(banco)) -> dict:
    from assessor.pastoral import nomeacoes
    return nomeacoes.dados_quadro(s, _igreja(s, igreja_id))


@router.get("/nomeacoes/{igreja_id}/fidelidade")
def nomeacoes_fidelidade(igreja_id: int, _=Depends(restrito("app.nomeacoes.fidelidade")),
                         s: Session = Depends(banco)) -> dict:
    from assessor.pastoral import nomeacoes
    return nomeacoes.dados_fidelidade_lideres(s, _igreja(s, igreja_id))


@router.get("/relatorios/nomeacoes/{igreja_id}.pdf")
def relatorio_nomeacoes(igreja_id: int, _=Depends(sessao_valida), s: Session = Depends(banco)) -> Response:
    from assessor.comum import normalizar
    from assessor.pastoral import nomeacoes
    ig = _igreja(s, igreja_id)
    return _pdf(pdf.pdf_nomeacoes(nomeacoes.dados_quadro(s, ig)),
                f"relacao-oficiais-{normalizar(ig.nome).replace(' ', '-')}-{agora().date().isoformat()}.pdf")


# ---------------- comissão intencional (7Mount) ----------------

def _mes_pauta(mes: str | None) -> tuple[int | None, bool]:
    """?mes=1..12 ou ?mes=todas (plano anual); vazio = o mês de hoje."""
    if not mes:
        return None, False
    if mes == "todas":
        return None, True
    if not mes.isdigit() or not 1 <= int(mes) <= 12:
        raise HTTPException(422, "mês inválido: use 1 a 12 ou 'todas'")
    return int(mes), False


@router.get("/comissao-intencional/{igreja_id}")
def comissao_intencional_pauta(igreja_id: int, mes: str | None = None, _=Depends(sessao_valida),
                               s: Session = Depends(banco)) -> dict:
    from assessor.pastoral import comissao_intencional
    m, todas = _mes_pauta(mes)
    return comissao_intencional.dados_pauta(s, _igreja(s, igreja_id), agora().date(), m, todas)


@router.get("/relatorios/comissao-intencional/{igreja_id}.pdf")
def relatorio_comissao_intencional(igreja_id: int, mes: str | None = None, _=Depends(sessao_valida),
                                   s: Session = Depends(banco)) -> Response:
    from assessor.comum import normalizar
    from assessor.pastoral import comissao_intencional
    m, todas = _mes_pauta(mes)
    ig = _igreja(s, igreja_id)
    d = comissao_intencional.dados_pauta(s, ig, agora().date(), m, todas)
    return _pdf(pdf.pdf_comissao_intencional(d), f"comissao-intencional-{normalizar(ig.nome).replace(' ', '-')}-"
                                                 f"{'plano-anual' if todas else normalizar(d['mes_nome'])}.pdf")


# ---------------- Meu Secretário (especialista no Manual da Igreja) ----------------

class Pergunta(BaseModel):
    pergunta: str


@router.post("/secretario")
def secretario_perguntar(p: Pergunta, _=Depends(sessao_valida), s: Session = Depends(banco)) -> dict:
    """Pergunta ao Meu Secretário. POST só porque a pergunta vai no corpo (nada de texto do pastor na URL):
    não altera dados do assessor; só registra o custo da IA, como toda pergunta."""
    from assessor.conhecimento import secretario
    from assessor.main import obter_ia
    pergunta = p.pergunta.strip()
    if len(pergunta) < 3:
        raise HTTPException(422, "escreva a pergunta")
    return secretario.responder(pergunta[:1000], obter_ia(), s)


# ---------------- Planejamento pastoral (consulta: itinerário, agenda da ANP, departamentais) ----------------

@router.get("/planejamento/{tipo}")
def planejamento_consulta(tipo: str, ano: int | None = None, igreja_id: int | None = None,
                          _=Depends(sessao_valida), s: Session = Depends(banco)) -> dict:
    hoje = agora().date()
    if tipo not in planejamento.TIPOS:
        raise HTTPException(404, "consulta não encontrada")
    if ano is not None and not 2000 <= ano <= 2100:
        raise HTTPException(422, "ano inválido")
    return planejamento.dados_consulta(s, tipo, ano or hoje.year, hoje, _igreja(s, igreja_id))


class PerguntaPlanejador(BaseModel):
    pergunta: str
    historico: list[tuple[str, str]] = []  # conversa da aba (quem, texto), mais antiga primeiro


@router.post("/planejador")
def planejador_perguntar(p: PerguntaPlanejador, _=Depends(sessao_valida), s: Session = Depends(banco),
                         agenda_factory=Depends(obter_agenda_factory)) -> dict:
    """Assessor de Planejamento: o cérebro com o papel de planejador. Só propõe (sem a ferramenta de ações:
    nada é marcado pelo app). POST só porque a pergunta vai no corpo; registra o custo da IA, como toda pergunta."""
    from assessor.ia import cerebro
    pergunta = p.pergunta.strip()
    if len(pergunta) < 3:
        raise HTTPException(422, "escreva a pergunta")
    historico = [(("pastor" if quem == "pastor" else "assessor"), texto[:1500]) for quem, texto in p.historico[-6:]]
    # Consultas individuais continuam nas rotas próprias, com reconfirmação e auditoria.
    ctx = Contexto(s=s, agenda=agenda_factory(s), agora=agora(), historico=historico, permitir_restritas=False)
    r = cerebro.responder(pergunta[:2000], ctx, legado=None, papel="planejamento")
    if r is None:
        return {"resposta": "O Assessor de Planejamento precisa de um motor de IA, e nenhum está disponível agora: "
                            "falta a chave ou o teto do ChatGPT, a IA chegou ao teto do mês ou a API falhou. Tente de "
                            "novo mais tarde.", "disponivel": False}
    return {"resposta": r.resposta, "disponivel": True}


# ---------------- Meu Assessor unificado (fase 1): o MESMO coordenador do WhatsApp, só leitura ----------------

class PerguntaAssistente(BaseModel):
    pergunta: str
    canal: str = "voz"  # voz | app: só muda a origem anotada; a regra é a mesma


@router.post("/assistente")
def assistente_perguntar(p: PerguntaAssistente, se: SessaoApp = Depends(sessao_valida), s: Session = Depends(banco),
                         agenda_factory=Depends(obter_agenda_factory)) -> dict:
    """Uma pergunta ao Meu Assessor pelo app ou pelo Voice: passa pelo `coordenar` do WhatsApp (atalhos, agentes,
    ferramentas e cérebro), no perfil SOMENTE LEITURA. Dado restrito (🔒) só com o código confirmado nos últimos 10
    minutos (mesma regra das rotas restritas). A conversa recente é desta sessão, só em memória, sem dado restrito.
    Resposta estruturada: o canal adapta para texto ou voz. Sem IA disponível, `disponivel` vem falso (sem chute)."""
    from assessor.agentes.coordenador import coordenar
    from assessor.api import conversas
    from assessor.main import obter_ia
    from assessor.processamento import status_sistema
    pergunta = " ".join(p.pergunta.split())[:2000]
    if len(pergunta) < 2:
        raise HTTPException(422, "escreva a pergunta")
    canal = "voz" if p.canal not in ("voz", "app") else p.canal
    momento = agora()
    liberado = acesso.confirmado_recentemente(se, momento)
    ia = obter_ia()
    api = agenda_factory(s)
    ctx = Contexto(s=s, agenda=api, agora=momento, status=status_sistema(s, ia, api is not None), ia=ia,
                   origem="audio" if canal == "voz" else "texto", historico=conversas.historico(se.id),
                   permitir_restritas=liberado)
    r = coordenar(pergunta, ia, ctx, somente_leitura=True)
    if r.restrito:
        auditoria.registrar(s, "app.assistente.restrito", "", f"consulta restrita pelo assistente ({canal})", canal="app",
                            usuario=s.get(UsuarioApp, se.usuario_id).nome)
    conversas.anotar(se.id, pergunta, r.resposta, r.restrito)
    return {"resposta": r.resposta, "intencao": r.intencao, "agente": r.agente, "restrito": r.restrito,
            "disponivel": r.intencao != "indisponivel", "somente_leitura": True, "restrito_liberado": liberado,
            "origem": "coordenador do Meu Assessor (o mesmo do WhatsApp)", "canal": canal}


# ---------------- IA no app (regra do pastor, 15/11/2026): áudio, comandos com confirmação e orçamento ----------------

class Audio(BaseModel):
    audio: str  # base64 do arquivo gravado no navegador
    formato: str = "webm"  # webm (Chrome) | mp4/m4a (Safari/iPhone) | ogg | wav


FORMATOS_AUDIO = {"webm": "audio.webm", "mp4": "audio.mp4", "m4a": "audio.m4a", "ogg": "audio.ogg", "wav": "audio.wav"}
MAX_AUDIO_BYTES = 3 * 1024 * 1024  # ~3 min de voz; acima disso, grave em partes


@router.post("/transcrever")
def transcrever_audio(a: Audio, _=Depends(sessao_valida), s: Session = Depends(banco)) -> dict:
    """Transcreve a pergunta falada no app com o MESMO Whisper do WhatsApp. Não guarda o áudio; o texto volta para o
    pastor conferir antes de perguntar. Custo registrado como toda chamada; respeita o teto geral da IA."""
    import base64
    import binascii
    from assessor.main import obter_ia
    if a.formato not in FORMATOS_AUDIO:
        raise HTTPException(422, "formato de áudio não aceito")
    try:
        audio = base64.b64decode(a.audio, validate=True)
    except (binascii.Error, ValueError):
        raise HTTPException(422, "áudio inválido") from None
    if not 1000 <= len(audio) <= MAX_AUDIO_BYTES:
        raise HTTPException(413 if len(audio) > MAX_AUDIO_BYTES else 422, "áudio vazio ou longo demais (até ~3 min)")
    cfg = get_settings()
    if cfg.teto_ia_usd_mes and custos.gasto_do_mes(s, agora()) >= cfg.teto_ia_usd_mes:
        raise HTTPException(429, "a IA chegou ao teto do mês")
    ia = obter_ia()
    if ia is None:
        raise HTTPException(503, "transcrição indisponível (IA desligada)")
    try:
        texto = ia.transcrever(audio, FORMATOS_AUDIO[a.formato])
    except Exception:  # noqa: BLE001 — nunca devolve detalhe da API externa
        raise HTTPException(503, "não consegui transcrever agora") from None
    return {"texto": texto[:2000]}


# Comandos pelo app: DOIS passos. 1) /comando guarda o pedido (só na memória desta sessão, 5 min) e devolve o que
# será feito; nada é executado. 2) /comando/confirmar executa pelo MESMO coordenador do WhatsApp, sem envio de
# WhatsApp (canal ausente). Se a ação já tiver confirmação própria (agenda, ensinar…), vem um 2º "confirmar".
_COMANDOS: dict[int, dict] = {}


class Comando(BaseModel):
    texto: str


class ConfirmarComando(BaseModel):
    token: str
    resposta: str = "sim"  # sim | nao


@router.post("/comando")
def comando_propor(c: Comando, se: SessaoApp = Depends(sessao_valida)) -> dict:
    import secrets
    from datetime import timedelta
    texto = " ".join(c.texto.split())[:1000]
    if len(texto) < 3:
        raise HTTPException(422, "escreva o comando")
    token = secrets.token_urlsafe(18)
    _COMANDOS[se.id] = {"token": token, "texto": texto, "expira": agora() + timedelta(minutes=5), "pendencia": None}
    return {"token": token, "texto": texto, "aviso": "Nada foi feito ainda. Toque em Confirmar para o Meu Assessor "
            "executar este pedido (o mesmo do WhatsApp, sem enviar mensagens a ninguém)."}


@router.post("/comando/confirmar")
def comando_confirmar(c: ConfirmarComando, se: SessaoApp = Depends(sessao_valida), s: Session = Depends(banco),
                      agenda_factory=Depends(obter_agenda_factory)) -> dict:
    import secrets
    from assessor import confirmacoes
    from assessor.agentes.coordenador import _resolver_confirmacao, coordenar
    from assessor.main import obter_ia
    pend = _COMANDOS.get(se.id)
    momento = agora()
    if not pend or not secrets.compare_digest(pend["token"], c.token) or pend["expira"] <= momento:
        _COMANDOS.pop(se.id, None)
        raise HTTPException(409, "este pedido expirou ou já foi usado: faça de novo")
    usuario = s.get(UsuarioApp, se.usuario_id).nome
    ia = obter_ia()
    ctx = Contexto(s=s, agenda=agenda_factory(s), agora=momento, ia=ia, origem="texto", canal=None,
                   permitir_restritas=False)
    if c.resposta not in ("sim", "nao"):
        raise HTTPException(422, "resposta: sim ou nao")
    if pend["pendencia"] is not None:  # 2º passo: a confirmação própria da ação (criada por ESTE pedido)
        atual = confirmacoes.pendente(s, momento)
        _COMANDOS.pop(se.id, None)
        if atual is None or atual.id != pend["pendencia"]:
            raise HTTPException(409, "essa confirmação expirou ou foi substituída")
        r = _resolver_confirmacao(atual, c.resposta, ctx)
        auditoria.registrar(s, "app.comando.confirmacao", "", f"{c.resposta} ({r.intencao})", canal="app", usuario=usuario)
        return {"resposta": r.resposta, "feito": c.resposta == "sim", "precisa_confirmar": False}
    if c.resposta == "nao":
        _COMANDOS.pop(se.id, None)
        return {"resposta": "Beleza, não fiz nada.", "feito": False, "precisa_confirmar": False}
    antes = confirmacoes.pendente(s, momento)
    r = coordenar(pend["texto"], ia, ctx, somente_leitura=False)
    auditoria.registrar(s, "app.comando", "", f"comando pelo app ({r.intencao})", canal="app", usuario=usuario)
    depois = confirmacoes.pendente(s, momento)
    if depois is not None and (antes is None or depois.id != antes.id):
        token = secrets.token_urlsafe(18)
        pend.update(token=token, pendencia=depois.id)
        return {"resposta": r.resposta, "feito": False, "precisa_confirmar": True, "token": token}
    _COMANDOS.pop(se.id, None)
    return {"resposta": r.resposta, "feito": True, "precisa_confirmar": False}


@router.get("/ia/orcamento")
def ia_orcamento(_=Depends(sessao_valida), s: Session = Depends(banco)) -> dict:
    """Motores do cérebro, tetos e gasto do mês por provedor. Só números e nomes; nenhuma chave."""
    from assessor.agentes.base import Contexto as Ctx
    from assessor.ia import cerebro
    cfg = get_settings()
    momento = agora()
    ctx = Ctx(s=s, agora=momento)
    return {"motores_configurados": [m.strip() for m in cfg.cerebro_motores.split(",") if m.strip()],
            "motores_prontos": cerebro.motores_disponiveis(cfg, ctx, "", None),
            "modelo_openai": cfg.cerebro_openai_modelo, "modelo_local": cfg.local_modelo,
            "teto_geral_usd": cfg.teto_ia_usd_mes, "teto_openai_usd": cfg.teto_openai_usd_mes,
            "gasto_mes_usd": {"total": round(custos.gasto_do_mes(s, momento), 4),
                              "openai": round(custos.gasto_do_mes(s, momento, "gpt-"), 4),
                              "claude": round(custos.gasto_do_mes(s, momento, "claude-"), 4), "local": 0.0},
            "chave_openai": bool(cfg.openai_api_key), "chave_claude": bool(cfg.anthropic_api_key)}


@router.get("/alertas")
def alertas_ligados(igreja_id: int | None = None, _=Depends(sessao_valida), s: Session = Depends(banco)) -> dict:
    return alertas.dados_alertas(s, agora(), _igreja(s, igreja_id))


@router.get("/custos")
def custos_ia(_=Depends(sessao_valida), s: Session = Depends(banco)) -> dict:
    return custos.dados_custos(s, agora(), get_settings().dolar_brl)


@router.get("/status")
def status(_=Depends(sessao_valida), s: Session = Depends(banco),
           agenda_factory=Depends(obter_agenda_factory)) -> dict:
    from assessor.main import obter_ia  # import tardio: main inclui estas rotas
    from assessor.processamento import dados_status
    return dados_status(s, obter_ia(), agenda_factory(s) is not None, agora())
