
from assessor.politica_operacional import Efeito, exigir_efeito, efeito_permitido, OperacaoNaoAutorizada
import logging
import secrets
from pathlib import Path
from contextlib import asynccontextmanager

import httpx
from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from assessor import agendador
from assessor.agenda import servico
from assessor.agentes import agenda
from assessor.agentes.base import Contexto
from assessor.api import rotas as api_rotas
from assessor.canais.base import Canal
from assessor.canais.evolution import EvolutionCanal
from assessor.config import Settings, get_settings
from assessor.db import SessionLocal
from assessor.google import oauth
from assessor.agentes import registro
from assessor.google.calendar import AgendaAPI, GoogleCalendar
from assessor.google.sheets import GoogleSheets, PlanilhaAPI
from assessor.ia import custos
from assessor.ia.provedor import OpenAIProvedor, ProvedorIA
from assessor.microsoft import oauth as ms_oauth
from assessor.models import Preferencia
from assessor.processamento import enviar, processar

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("assessor")


def obter_canal() -> Canal:
    cfg = get_settings()
    return EvolutionCanal(cfg.evolution_url, cfg.evolution_api_key, cfg.evolution_instancia)


def obter_ia() -> ProvedorIA | None:
    cfg = get_settings()
    if not efeito_permitido(Efeito.IA) or not cfg.openai_api_key:
        return None
    return OpenAIProvedor(cfg.openai_api_key, cfg.openai_model, cfg.openai_model_documentos,
                          ao_usar=lambda **uso: custos.registrar(SessionLocal, **uso))


def obter_sessao_factory():
    return SessionLocal


def agenda_google(s: Session) -> AgendaAPI | None:
    return GoogleCalendar(lambda: oauth.access_token(s)) if efeito_permitido(Efeito.INTEGRACAO) and efeito_permitido(Efeito.OAUTH) and oauth.conectado(s) else None


def obter_agenda_factory():
    return agenda_google


def planilha_google(s: Session) -> PlanilhaAPI | None:
    return GoogleSheets(lambda: oauth.access_token(s)) if efeito_permitido(Efeito.INTEGRACAO) and efeito_permitido(Efeito.OAUTH) and oauth.conectado(s) else None


def obter_planilha_factory():
    return planilha_google


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if get_settings().modo_demo or not efeito_permitido(Efeito.AGENDADOR):
        log.info("agendador desabilitado pela política operacional")
        yield
        return
    sched = agendador.iniciar(SessionLocal, obter_canal, agenda_google)
    yield
    sched.shutdown(wait=False)


app = FastAPI(title="Meu Assessor", version="0.2.0", lifespan=lifespan)
@app.exception_handler(OperacaoNaoAutorizada)
async def efeito_recusado(_request, _erro):
    return JSONResponse(status_code=503, content={"detail": "efeito operacional não autorizado"},
                        headers={"Cache-Control": "no-store"})


app.include_router(api_rotas.router)  # /api/v1 do aplicativo (Pastor One): só leitura, com login
# Telas do Pastor One (HTML/CSS/JS simples, sem compilação), servidas pelo próprio assessor
app.mount("/app", StaticFiles(directory=Path(__file__).parent / "web", html=True), name="app")

POLITICA_APP = ("default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; "
                "manifest-src 'self'; worker-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")


@app.middleware("http")
async def cabecalhos_de_seguranca(request: Request, call_next):
    # Recusar antes de dependências, leitura de corpo, banco ou agendamento.
    caminho_operacional = request.url.path
    efeito = (Efeito.WHATSAPP if caminho_operacional.startswith("/webhook/") else
              Efeito.OAUTH if caminho_operacional.startswith(("/google/", "/microsoft/"))
              or (caminho_operacional == "/" and "code" in request.query_params) else None)
    if efeito is not None and not efeito_permitido(efeito):
        return JSONResponse(status_code=503, content={"detail": "efeito operacional não autorizado"},
                            headers={"Cache-Control": "no-store"})
    resposta = await call_next(request)
    caminho = request.url.path
    if caminho.startswith(("/app", "/api")):
        resposta.headers["X-Content-Type-Options"] = "nosniff"
        resposta.headers["Referrer-Policy"] = "no-referrer"
        resposta.headers["X-Frame-Options"] = "DENY"
    if caminho.startswith("/app"):
        resposta.headers["Content-Security-Policy"] = POLITICA_APP
        resposta.headers["Cache-Control"] = "no-cache"  # sempre confere a versão nova das telas
    if caminho.startswith("/api"):
        resposta.headers["Cache-Control"] = "no-store"  # dado pastoral não fica guardado no navegador
    return resposta


@app.get("/health")
def health(sessao_factory=Depends(obter_sessao_factory)):
    with sessao_factory() as s:
        s.execute(text("SELECT 1"))
        google = oauth.conectado(s)
        microsoft = ms_oauth.conectado(s)
    return {"status": "ok", "ia": bool(get_settings().openai_api_key), "google_agenda": google,
            "microsoft_email": microsoft}


def _token_valido(recebido: str, esperado: str) -> bool:
    """Sem código configurado o webhook fica fechado; a comparação não revela o código pelo tempo de resposta."""
    return bool(esperado) and secrets.compare_digest(recebido.encode(), esperado.encode())


@app.post("/webhook/evolution")
async def webhook_evolution(request: Request, tarefas: BackgroundTasks,
                            canal: Canal = Depends(obter_canal),
                            ia: ProvedorIA | None = Depends(obter_ia),
                            cfg: Settings = Depends(get_settings),
                            sessao_factory=Depends(obter_sessao_factory),
                            agenda_factory=Depends(obter_agenda_factory),
                            planilha_factory=Depends(obter_planilha_factory)):
    exigir_efeito(Efeito.WHATSAPP)
    if cfg.modo_demo or not _token_valido(request.headers.get("x-assessor-token", ""), cfg.webhook_token):
        log.warning("webhook recusado: código secreto ausente ou errado (origem %s)",
                    request.client.host if request.client else "?")
        raise HTTPException(status_code=401, detail="não autorizado")
    corpo = await request.json()
    tarefas.add_task(_processar, corpo, canal, ia, cfg, sessao_factory, agenda_factory, planilha_factory)
    return {"ok": True}  # responde rápido; a Evolution não espera o processamento


def _processar(corpo, canal, ia, cfg, sessao_factory, agenda_factory, planilha_factory):
    exigir_efeito(Efeito.WHATSAPP)
    with sessao_factory() as s:
        resultado = processar(corpo, s, canal, ia, cfg, agenda_factory, planilha_factory)
    if resultado not in ("ignorado:evento", "ignorado:outro_chat"):
        log.info("webhook: %s", resultado)


# ---------------- Google OAuth ----------------

def _pagina(titulo: str, texto: str, ok: bool = True) -> HTMLResponse:
    cor = "#1F2A44" if ok else "#9B1C1C"
    return HTMLResponse(f"""<!doctype html><html lang="pt-BR"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Meu Assessor</title>
<body style="font-family:system-ui,sans-serif;background:#F3F4F6;margin:0;display:grid;place-items:center;min-height:100vh">
<main style="background:#fff;padding:32px 28px;border-radius:12px;max-width:440px;margin:16px;box-shadow:0 1px 3px #0002">
<h1 style="color:{cor};font-size:22px;margin:0 0 12px">{titulo}</h1>
<p style="color:#374151;line-height:1.5;margin:0">{texto}</p></main></body></html>""")


def _pref(s: Session, chave: str, valor: str | None = None) -> str:
    p = s.scalar(select(Preferencia).where(Preferencia.chave == chave))
    if valor is None:
        return p.valor if p else ""
    if p is None:
        p = Preferencia(chave=chave, valor=valor, origem="sistema")
        s.add(p)
    p.valor = valor
    s.commit()
    return valor


@app.get("/google/conectar")
def google_conectar(sessao_factory=Depends(obter_sessao_factory)):
    exigir_efeito(Efeito.OAUTH)
    try:
        oauth.cliente()
    except FileNotFoundError:
        return _pagina("Falta a credencial do Google",
                       "O arquivo da credencial OAuth ainda não foi colocado em "
                       "<code>app/credenciais/google_oauth_client.json</code>.", ok=False)
    state = secrets.token_urlsafe(24)
    verifier, challenge = oauth.novo_pkce()
    with sessao_factory() as s:
        _pref(s, "oauth_state", state)
        _pref(s, "oauth_verifier", verifier)
    return RedirectResponse(oauth.url_autorizacao(state, challenge))


@app.get("/")
def raiz(request: Request, tarefas: BackgroundTasks, sessao_factory=Depends(obter_sessao_factory),
         canal: Canal = Depends(obter_canal), cfg: Settings = Depends(get_settings)):
    q = request.query_params
    if "error" in q:
        return _pagina("Autorização cancelada", "Nada foi conectado. Pode tentar de novo quando quiser.", ok=False)
    if "code" not in q:
        return _pagina("Meu Assessor", "O assessor está rodando.")

    exigir_efeito(Efeito.OAUTH)
    with sessao_factory() as s:
        if not q.get("state") or q.get("state") != _pref(s, "oauth_state"):
            return _pagina("Link expirado", "Abra de novo o link de conexão que o assessor mandou.", ok=False)
        try:
            cred = oauth.salvar_tokens(s, oauth.trocar_codigo(q["code"], _pref(s, "oauth_verifier")))
        except httpx.HTTPError as e:
            log.exception("troca do código OAuth falhou")
            return _pagina("Não deu certo", f"O Google recusou a conexão ({e}). Tente de novo.", ok=False)
        _pref(s, "oauth_state", "")
        _pref(s, "oauth_verifier", "")
        email = cred.conta_email

    tarefas.add_task(_pos_conexao, sessao_factory, canal, cfg)
    return _pagina("Google Agenda conectada ✅",
                   f"Conta <b>{email or 'Google'}</b> conectada. Pode fechar esta página e voltar ao WhatsApp.")


# ---------------- Microsoft 365 (só leitura de e-mail) ----------------

@app.get("/microsoft/conectar")
def microsoft_conectar(sessao_factory=Depends(obter_sessao_factory)):
    exigir_efeito(Efeito.OAUTH)
    state = secrets.token_urlsafe(24)
    verifier, challenge = oauth.novo_pkce()
    with sessao_factory() as s:
        _pref(s, "ms_oauth_state", state)
        _pref(s, "ms_oauth_verifier", verifier)
    return RedirectResponse(ms_oauth.url_autorizacao(state, challenge))


@app.get("/microsoft/retorno")
def microsoft_retorno(request: Request, sessao_factory=Depends(obter_sessao_factory)):
    exigir_efeito(Efeito.OAUTH)
    q = request.query_params
    if "error" in q:
        detalhe = q.get("error_description", "").split("\n")[0][:300]
        precisa_admin = "admin" in (q.get("error", "") + detalhe).lower() or "AADSTS65001" in detalhe \
            or "AADSTS90094" in detalhe
        if precisa_admin:
            return _pagina("Precisa de aprovação da TI",
                           "A organização exige que o administrador aprove o <b>Meu Assessor</b>. "
                           "Nada foi conectado. O próximo passo é o pedido à TI.", ok=False)
        return _pagina("Autorização não concluída", f"Nada foi conectado. ({q.get('error')}: {detalhe})", ok=False)
    with sessao_factory() as s:
        if not q.get("state") or q.get("state") != _pref(s, "ms_oauth_state"):
            return _pagina("Link expirado", "Abra de novo o link de conexão da Microsoft.", ok=False)
        try:
            cred = ms_oauth.salvar_tokens(s, ms_oauth.trocar_codigo(q.get("code", ""),
                                                                    _pref(s, "ms_oauth_verifier")))
        except httpx.HTTPError as e:
            log.exception("troca do código OAuth Microsoft falhou")
            return _pagina("Não deu certo", f"A Microsoft recusou a conexão ({e}). Tente de novo.", ok=False)
        _pref(s, "ms_oauth_state", "")
        _pref(s, "ms_oauth_verifier", "")
    return _pagina("Microsoft 365 conectado ✅",
                   f"Conta <b>{cred.conta_email or 'Microsoft'}</b> conectada, só para ler os e-mails das "
                   "assinaturas do Power BI. Pode fechar esta página.")


def verificar_planilha(s: Session, planilha: PlanilhaAPI | None) -> str:
    """Confere acesso e cabeçalho da planilha e manda o que estiver pendente."""
    cfg = get_settings()
    if not cfg.google_planilha_id:
        return "⚠️ A planilha não está configurada (GOOGLE_PLANILHA_ID)."
    if planilha is None or not oauth.tem_escopo(s, oauth.ESCOPO_PLANILHAS):
        return "⚠️ Ainda não tenho permissão na planilha. Na tela do Google, marque também a opção do Planilhas."
    try:
        cabecalho = [c.strip().lower() for c in (planilha.ler(cfg.google_planilha_id, "A1:H1") or [[]])[0]]
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 403 and "has not been used" in e.response.text:
            return "⚠️ A API do Google Planilhas não está ativada no projeto do Google Cloud."
        return f"⚠️ Não consegui abrir a planilha (erro {e.response.status_code})."
    esperado = ["data", "hora", "tipo", "descricao", "valor", "categoria", "origem", "transcricao_original"]
    if cabecalho != esperado:
        return f"⚠️ A linha 1 da planilha não está como eu espero ({', '.join(esperado)})."
    aviso = registro.enviar_pendentes(s, planilha)
    return "Planilha *Meu Assessor* ligada também. 📊" + (f"\n⚠️ {aviso}" if aviso else "")


def _pos_conexao(sessao_factory, canal: Canal, cfg: Settings):
    """Cria os calendários que faltarem, confere a planilha e, se ainda não houver rotina, propõe criá-la."""
    exigir_efeito(Efeito.ROTINA)
    with sessao_factory() as s:
        try:
            api = agenda_google(s)
            servico.garantir_calendarios(s, api)
            servico.garantir_rotina(s)
            proposta = ("\n\n" + agenda.propor_rotina(Contexto(s=s, agenda=api)).resposta
                        if servico.rotina_pendente(s) else "")
            enviar(s, canal, cfg.grupo_id, "Conectei na sua Google Agenda, e os calendários do assessor "
                                           "(ANP, Rotina, Distritais, Visitas, Estudos, Reuniões e Pessoal) "
                                           "estão prontos. 📅\n" + verificar_planilha(s, planilha_google(s))
                   + proposta)
        except Exception:  # noqa: BLE001
            log.exception("pós-conexão Google falhou")
            enviar(s, canal, cfg.grupo_id, "⚠️ Conectei na Google Agenda, mas deu erro ao criar os calendários. "
                                           "Já ficou anotado aqui.")
