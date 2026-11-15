"""Julgamento determinístico consultivo, sem ferramentas, leitura de arquivos ou I/O."""
from dataclasses import dataclass
from .catalogo import CAPACIDADES, HABILIDADES


@dataclass(frozen=True)
class ContextoObservado:
    projeto: str = "meu-assessor"
    ambiente: str = "desenvolvimento"
    raiz_validada: bool = False
    branch_validada: bool = False
    hook_integro: bool = False
    envolve_credenciais: bool = False
    efeitos_externos: bool = False
    irreversivel: bool = False


def avaliar(operacao, contexto):
    # A tarefa chega como ID, não como shell ou prompt. Observações não são credenciais.
    saida = {"versao": "2.0-consultiva", "autoriza_execucao": False,
             "executor": "scripts/ma.py", "consulta_historica_nao_autoriza": True}
    if (type(operacao) is not str or operacao not in CAPACIDADES
            or type(contexto) is not ContextoObservado
            or contexto.projeto != "meu-assessor"
            or contexto.ambiente not in ("desenvolvimento", "testes", "homologacao", "producao")
            or any(type(getattr(contexto, n)) is not bool for n in ("raiz_validada", "branch_validada",
                "hook_integro", "envolve_credenciais", "efeitos_externos", "irreversivel"))):
        return {**saida, "risco": "critico", "orientacao": "entrada_indeterminada", "escopo": "indeterminado"}
    cap = CAPACIDADES[operacao]
    risco = cap.risco
    if contexto.envolve_credenciais or contexto.efeitos_externos:risco = "alto" if risco != "critico" else risco
    if contexto.irreversivel or contexto.ambiente == "producao":risco = "critico"
    orientacao = "encaminhar_ao_executor_existente" if cap.rota else "sem_rota_nova_nesta_etapa"
    if not all((contexto.raiz_validada, contexto.branch_validada, contexto.hook_integro)):
        orientacao = "validar_contexto_no_executor"
    elif contexto.ambiente in ("homologacao", "producao"):
        orientacao = "ambiente_recusado_pela_politica_atual"
    elif cap.aprovacao == "proibido":orientacao = "operacao_proibida"
    elif cap.aprovacao.startswith("especifica") or cap.aprovacao in ("tarefa_ou_sessao", "escopo_privacidade"):
        orientacao = "confirmar_autorizacao_aplicavel_no_procedimento"
    if contexto.ambiente in ("desenvolvimento", "testes"):
        if cap.rota and cap.rota[0] == "testes" and contexto.ambiente != "testes":
            orientacao = "ambiente_testes_obrigatorio"
        if operacao == "sessao_desenvolvimento" and contexto.ambiente != "desenvolvimento":
            orientacao = "ambiente_desenvolvimento_obrigatorio"
    return {**saida, "operacao": operacao, "risco": risco, "impacto": cap.impacto,
            "reversibilidade": cap.reversibilidade, "escopo": cap.escopo,
            "rota_existente": cap.rota is not None,
            "skill": HABILIDADES[cap.habilidade], "aprovacao": cap.aprovacao,
            "orientacao": orientacao, "nivel_proposto": 3 if contexto.ambiente == "producao"
            else 2 if contexto.ambiente == "homologacao" else 1}


def interpretar_codigo(codigo):
    # Nada de stderr livre ou memória externa como fonte de uma decisão de execução.
    grupos = {
        "E01": ("contexto_ou_integridade", "revisar_contexto_sem_mudar_politica"),
        "E02": ("componente_indisponivel", "revisar_cadastro_sem_substituir_executavel"),
        "E03": ("plugin_nao_confirmado", "revisar_compatibilidade_sem_probe_adicional"),
        "E04": ("preparacao_sintetica", "revisar_preparacao_sem_dados_reais"),
        "E05": ("isolamento_nao_homologado", "revisar_isolamento_sem_fallback"),
        "E06": ("execucao_nao_concluida", "preservar_bloqueio_e_evidencias"),
        "E07": ("configuracao_nao_aprovada", "revisar_modelo_sem_expor_saida_bruta"),
        "E08": ("limpeza_nao_confirmada", "interromper_e_revisar_somente_temporarios_proprios"),
    }
    conhecidos = {"E01_CONTEXTO", "E01_HOOK", "E01_ARGUMENTOS", "E01_FONTES", "E02_EXECUTAVEL", "E03_PLUGIN",
        "E04_AMBIENTE", "E05_INDISPONIVEL", "E05_PREPARACAO", "E05_APLICACAO", "E05_INICIALIZACAO", "E05_PERFIL",
        "E05_INDETERMINADO", "E05_INICIO", "E06_FILHO", "E06_COMPOSE", "E06_TIMEOUT", "E06_INDETERMINADO",
        "E06_INESPERADO", "E07_PROTOCOLO", "E07_LIMITE", "E07_CONFIGURACAO", "E08_LIMPEZA"}
    if type(codigo) is not str or codigo not in conhecidos:
        return {"tipo": "indeterminado", "orientacao": "preservar_bloqueio", "autoriza_execucao": False}
    tipo, orientacao = grupos[codigo[:3]]
    return {"tipo": tipo, "orientacao": orientacao, "autoriza_execucao": False,
            "causa_comprovada": False, "repetir_automaticamente": False}


def classificar_metadados_tecnicos(nomes):
    # Somente nomes em memória; nunca abrir arquivos ou publicar nomes recebidos.
    if type(nomes) not in (list, tuple) or any(type(n) is not str for n in nomes):
        raise ValueError("metadados inválidos")
    contagens = {"ambiente": 0, "chaves": 0, "backups_logs_bancos": 0, "outros": 0}
    for nome in nomes:
        base = nome.replace("\\", "/").rsplit("/", 1)[-1].lower()
        if base == ".env" or base.startswith(".env."):contagens["ambiente"] += 1
        elif base.endswith((".pem", ".key", ".p12", ".pfx")) or base == "google_oauth_client.json":contagens["chaves"] += 1
        elif any(p in base for p in (".backup", ".bak", ".log", ".sql", ".dump", ".sqlite", ".db", ".tmp")):
            contagens["backups_logs_bancos"] += 1
        else:contagens["outros"] += 1
    return {"contagens": contagens, "conteudo_consultado": False, "ausencia_de_alerta_nao_comprova_seguranca": True}


def proposta_autocorrecao(operacao):
    if operacao != "correcao_local":return {"estado": "fora_do_escopo", "executar": False}
    return {"estado": "ativacao_real_nao_autorizada", "executar": False,
            "precondicoes": ["autorizacao_vigente", "hashes_antes", "patch_revisavel", "testes_isolados",
                             "reversao_apenas_de_mudancas_proprias_sem_concorrencia"]}
