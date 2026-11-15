"""Catálogo técnico versionado. Nenhuma entrada é uma concessão de autoridade."""
from dataclasses import dataclass
from types import MappingProxyType


@dataclass(frozen=True)
class Capacidade:
    rota: tuple[str, ...] | None
    risco: str
    impacto: str
    reversibilidade: str
    escopo: str
    habilidade: str
    aprovacao: str


CAPACIDADES = MappingProxyType({
    "diagnostico": Capacidade(("diagnostico",), "baixo", "metadados", "sem_escrita", "local", "contexto", "procedimento_existente"),
    "validar": Capacidade(("validar",), "baixo", "metadados", "sem_escrita", "local", "contexto", "procedimento_existente"),
    "git_status": Capacidade(("git", "status"), "baixo", "metadados", "sem_escrita", "repositorio", "git", "procedimento_existente"),
    "git_diff": Capacidade(("git", "diff"), "medio", "conteudo", "sem_escrita", "repositorio", "git", "escopo_privacidade"),
    "git_verificar": Capacidade(("git", "verificar"), "baixo", "metadados", "sem_escrita", "repositorio", "git", "procedimento_existente"),
    "git_log": Capacidade(("git", "log"), "medio", "metadados", "sem_escrita", "repositorio", "git", "escopo_privacidade"),
    "git_inventario": Capacidade(("git", "inventario"), "baixo", "contagens", "sem_escrita", "repositorio", "git", "procedimento_existente"),
    "git_exclusoes": Capacidade(("git", "exclusoes"), "baixo", "contagens", "sem_escrita", "repositorio", "git", "procedimento_existente"),
    "docker_versao": Capacidade(("docker", "versao"), "baixo", "metadados", "sem_escrita", "local", "docker", "procedimento_existente"),
    "compose_lightsail": Capacidade(("docker", "validar-lightsail"), "medio", "temporarios", "descartavel", "sintetico", "docker", "especifica_por_execucao"),
    "testes_protecao": Capacidade(("testes", "protecao"), "medio", "temporarios", "descartavel", "sintetico", "diagnostico", "tarefa_ou_sessao"),
    "testes_python314": Capacidade(("testes", "python314"), "alto", "containers", "descartavel", "sintetico", "docker", "especifica_recursos"),
    "sessao_desenvolvimento": Capacidade(("desenvolvimento",), "medio", "shell", "nao_garantida", "local", "contexto", "tarefa_ou_sessao"),
    "leitura_codigo": Capacidade(None, "baixo", "conteudo", "sem_escrita", "local", "contexto", "fora_do_executor"),
    "analise_estatica": Capacidade(None, "baixo", "metadados", "sem_escrita", "local", "diagnostico", "fora_do_executor"),
    "correcao_local": Capacidade(None, "medio", "arquivos", "depende_de_precondicoes", "local", "autocorrecao", "etapa_c_pendente"),
    "documentacao": Capacidade(None, "baixo", "arquivos", "depende_de_precondicoes", "local", "aprendizado", "fora_do_executor"),
    "containers_descartaveis": Capacidade(None, "alto", "containers", "depende_de_precondicoes", "sintetico", "docker", "proposta_pendente"),
    "deploy_aws": Capacidade(None, "critico", "infraestrutura", "nao_garantida", "producao", "producao", "especifica_obrigatoria"),
    "migracao_real": Capacidade(None, "critico", "dados", "nao_garantida", "producao", "producao", "especifica_obrigatoria"),
    "credenciais_reais": Capacidade(None, "critico", "credenciais", "nao_garantida", "producao", "credenciais", "especifica_obrigatoria"),
    "automacoes_reais": Capacidade(None, "critico", "efeitos_externos", "nao_garantida", "producao", "producao", "especifica_obrigatoria"),
    "alterar_politica": Capacidade(None, "critico", "limites_seguranca", "nao_garantida", "seguranca", "contexto", "especifica_obrigatoria"),
    "comando_arbitrario": Capacidade(None, "critico", "indeterminado", "nao_garantida", "indeterminado", "contexto", "proibido"),
})

HABILIDADES = MappingProxyType({
    "contexto": "matrix-contexto-projeto", "git": "matrix-git-seguro", "docker": "matrix-docker-seguro",
    "diagnostico": "matrix-diagnostico", "autocorrecao": "matrix-autocorrecao-controlada",
    "credenciais": "matrix-seguranca-credenciais", "producao": "matrix-aws-producao", "aprendizado": "matrix-aprendizado-tecnico",
})
