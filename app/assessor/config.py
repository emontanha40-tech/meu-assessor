from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import model_validator
from typing import Literal

from assessor.politica_operacional import Efeito, PoliticaOperacional


class Settings(BaseSettings):
    """Toda configuração vem de variáveis de ambiente (ver docker-compose.yml e .env)."""

    model_config = SettingsConfigDict(env_file=None, extra="ignore")

    database_url: str = "sqlite:///./assessor.db"

    modo_operacional: Literal["homologacao", "producao"] = "homologacao"
    agendador_habilitado: bool = False
    whatsapp_habilitado: bool = False
    oauth_habilitado: bool = False
    ia_habilitada: bool = False
    integracoes_externas_habilitadas: bool = False
    rotinas_automaticas_habilitadas: bool = False

    def politica_operacional(self) -> PoliticaOperacional:
        flags = {
            Efeito.AGENDADOR: self.agendador_habilitado,
            Efeito.WHATSAPP: self.whatsapp_habilitado,
            Efeito.OAUTH: self.oauth_habilitado,
            Efeito.IA: self.ia_habilitada,
            Efeito.INTEGRACAO: self.integracoes_externas_habilitadas,
            Efeito.ROTINA: self.rotinas_automaticas_habilitadas,
        }
        permissoes = frozenset(efeito for efeito, ativo in flags.items() if ativo)
        if self.modo_demo and permissoes:
            raise ValueError("demonstração não permite efeitos operacionais")
        return PoliticaOperacional(self.modo_operacional, permissoes)

    @model_validator(mode="after")
    def validar_politica_operacional(self):
        self.politica_operacional()
        return self

    # WhatsApp (Evolution)
    evolution_url: str = "http://evolution:8080"
    evolution_api_key: str = ""
    evolution_instancia: str = "meu-assessor"
    grupo_id: str = ""  # único chat que o robô lê; todo o resto é descartado
    # Código secreto que a Evolution manda no cabeçalho X-Assessor-Token; sem ele o webhook recusa tudo
    webhook_token: str = ""
    # Cookie de sessão do aplicativo só por HTTPS (ligar quando houver HTTPS; em 127.0.0.1 fica desligado)
    app_cookie_seguro: bool = False
    # Cópia de demonstração do aplicativo (banco pastorone_demo, dados fictícios): sem agendador, sem WhatsApp
    modo_demo: bool = False


    # IA
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    # Leitura de documentos oficiais (texto + imagem da página): modelo mais preciso
    openai_model_documentos: str = "gpt-4o"
    # Cérebro novo (etapa H2): Claude com ferramentas. Sem chave, o assessor segue com a OpenAI como antes.
    anthropic_api_key: str = ""
    claude_modelo: str = "claude-opus-5-5"
    claude_esforco: str = "medium"  # low | medium | high (mais alto = pensa mais e custa mais)
    teto_ia_usd_mes: float = 25.0  # acima disso no mês, o cérebro novo pausa e volta o caminho de antes
    ia_pesquisa_web: bool = True  # decisão do pastor (27/10/2026): pode pesquisar na internet
    # Motores do cérebro, em ordem de preferência (regra do pastor, 15/11/2026: ChatGPT primeiro, IA local para o
    # simples, Claude só com custo autorizado). Valores: openai, local, claude. O padrão mantém o que já roda hoje.
    # Para ligar o ChatGPT: CEREBRO_MOTORES=openai,local (e definir TETO_OPENAI_USD_MES > 0).
    cerebro_motores: str = "claude"
    cerebro_openai_modelo: str = "gpt-6.1-sol"
    # Teto do cérebro ChatGPT no mês. 0 = DESLIGADO: nenhuma chamada paga do cérebro sem limite definido.
    teto_openai_usd_mes: float = 0.0
    # IA local (Ollama no Mac, compatível com a API da OpenAI): custo zero, os dados não saem do computador.
    local_url: str = "http://host.docker.internal:11434/v1"
    local_modelo: str = "qwen3:8b"
    local_so_simples: bool = True  # só perguntas curtas e diretas; planejamento e Manual vão para o motor principal
    # Cotação do dólar escolhida pelo pastor para mostrar o custo da IA em reais (0 = só em dólar)
    dolar_brl: float = 0.0

    # Arquivos recebidos (fora do Git)
    dados_dir: str = "/app/dados"

    fuso: str = "America/Sao_Paulo"

    # Nome do pastor atendido (ex.: Eduardo); vazio = só "pastor"
    pastor_nome: str = ""
    # Identidade do distrito (regra do pastor, 27/10/2026): nada preso ao distrito atual no código. Mudou de
    # distrito, ou outro pastor vai usar? Muda aqui (no .env) e reimporta os dados (ACMS, Power BI, Minha ES).
    distrito_nome: str = "Cornélio Procópio"
    associacao_nome: str = "Associação Norte Paranaense"
    associacao_sigla: str = "ANP"
    cidade: str = "Cornélio Procópio"
    estado: str = "Paraná"

    # Criptografia de tokens/dados sensíveis (Fernet, base64 de 32 bytes)
    secret_key: str = ""

    # Google (OAuth "App para computador": redirect em loopback)
    google_client_file: str = "/app/credenciais/google_oauth_client.json"
    google_redirect_uri: str = "http://127.0.0.1:8000/"
    # Planilha "Meu Assessor" que recebe uma linha por registro (venda, gasto, ideia, tarefa, cliente)
    google_planilha_id: str = ""

    # Microsoft 365 da igreja (app "Meu Assessor" no Azure do pastor; cliente público, só leitura de e-mail)
    microsoft_client_id: str = "0163214d-d350-4931-8ac4-d0d93404aeb2"
    # 127.0.0.1 e não "localhost": no PC do pastor, localhost resolve para IPv6 (::1), que o Docker não atende
    microsoft_redirect_uri: str = "http://127.0.0.1:8000/microsoft/retorno"

    resumo_diario_hora: str = "06:30"


@lru_cache
def get_settings() -> Settings:
    return Settings()
