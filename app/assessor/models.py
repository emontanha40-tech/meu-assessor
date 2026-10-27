"""Modelo de dados — Etapa 1 (núcleo + base institucional).

Tabelas de agenda/PDF entram na Etapa 2/3 com migrações próprias.
"""
from datetime import date, datetime, time

from decimal import Decimal

from sqlalchemy import (JSON, Boolean, Date, DateTime, Float, ForeignKey, Integer, Numeric, String, Text, Time,
                        UniqueConstraint, func)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from assessor.db import Base


class Mensagem(Base):
    """Histórico do WhatsApp. wa_id único garante deduplicação e evita loop:
    toda mensagem enviada pelo robô é gravada aqui antes do eco do webhook chegar."""

    __tablename__ = "mensagem"

    id: Mapped[int] = mapped_column(primary_key=True)
    wa_id: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    direcao: Mapped[str] = mapped_column(String(8))  # entrada | saida
    tipo: Mapped[str] = mapped_column(String(16), default="texto")  # texto | audio | documento | outro
    texto: Mapped[str] = mapped_column(Text, default="")
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ExecucaoAgente(Base):
    """Registro de cada execução de agente (auditoria)."""

    __tablename__ = "execucao_agente"

    id: Mapped[int] = mapped_column(primary_key=True)
    mensagem_id: Mapped[int | None] = mapped_column(ForeignKey("mensagem.id"))
    agente: Mapped[str] = mapped_column(String(32))
    intencao: Mapped[str] = mapped_column(String(32), default="")
    entrada: Mapped[str] = mapped_column(Text, default="")
    saida: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(16), default="ok")  # ok | erro
    erro: Mapped[str] = mapped_column(Text, default="")
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ConfirmacaoPendente(Base):
    """Ações sensíveis aguardando 'sim' do usuário."""

    __tablename__ = "confirmacao_pendente"

    id: Mapped[int] = mapped_column(primary_key=True)
    acao: Mapped[str] = mapped_column(String(64))
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(16), default="pendente")  # pendente | confirmada | recusada | expirada
    expira_em: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Preferencia(Base):
    """Memória de preferências e instruções autorizadas pelo usuário."""

    __tablename__ = "preferencia"

    id: Mapped[int] = mapped_column(primary_key=True)
    chave: Mapped[str] = mapped_column(String(64), unique=True)
    valor: Mapped[str] = mapped_column(Text)
    origem: Mapped[str] = mapped_column(String(32), default="usuario")
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


# ---------------- Agenda (Etapa 2) ----------------

class CredencialGoogle(Base):
    """Tokens OAuth da conta Google do usuário — sempre cifrados (SE-002)."""

    __tablename__ = "credencial_google"

    id: Mapped[int] = mapped_column(primary_key=True)
    conta_email: Mapped[str] = mapped_column(String(160), default="")
    refresh_token_enc: Mapped[str] = mapped_column(Text, default="")
    access_token_enc: Mapped[str] = mapped_column(Text, default="")
    expira_em: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    escopos: Mapped[str] = mapped_column(Text, default="")


class IndicadorValor(Base):
    """Um número de indicador num mês: oficial (lido do Power BI/7Mount) ou projeção do assessor.

    escopo: distrito | igreja. O "geral" (pontuação 7Mount) é o indicador de código "geral", com monte e nível.
    """

    __tablename__ = "indicador_valor"
    __table_args__ = (UniqueConstraint("periodo", "boletim", "indicador", "escopo", "igreja", "fonte",
                                       name="uq_indicador_valor"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    periodo: Mapped[str] = mapped_column(String(7))  # AAAA-MM (mês fechado)
    boletim: Mapped[str] = mapped_column(String(10))  # c1s1 | bim
    indicador: Mapped[str] = mapped_column(String(30))  # código do catálogo (dizimistas, comunhao, geral…)
    escopo: Mapped[str] = mapped_column(String(10), default="distrito")
    igreja: Mapped[str] = mapped_column(String(80), default="")  # nome como vem do Power BI ("" = distrito)
    # A igreja do cadastro (preenchida ao gravar, pelo nome): as consultas usam esta ligação, e não o nome,
    # para que igrejas de nome igual em distritos diferentes não se confundam (mudança de distrito em 2027).
    igreja_id: Mapped[int | None] = mapped_column(ForeignKey("igreja.id"), nullable=True, index=True)
    valor: Mapped[float | None] = mapped_column(Float, nullable=True)  # % (ou pontos, no "geral")
    pessoas: Mapped[int | None] = mapped_column(Integer, nullable=True)
    crescimento: Mapped[float | None] = mapped_column(Float, nullable=True)  # % sobre o mesmo mês do ano anterior
    pontos: Mapped[int | None] = mapped_column(Integer, nullable=True)
    meta: Mapped[float | None] = mapped_column(Float, nullable=True)
    monte: Mapped[str] = mapped_column(String(30), default="")
    nivel: Mapped[int | None] = mapped_column(Integer, nullable=True)
    variacao_mes: Mapped[int | None] = mapped_column(Integer, nullable=True)  # pontos
    variacao_12m: Mapped[int | None] = mapped_column(Integer, nullable=True)
    fonte: Mapped[str] = mapped_column(String(10), default="oficial")  # oficial | projecao
    origem: Mapped[str] = mapped_column(String(60), default="")  # ex.: "powerbi 09/10/2026"
    coletado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class FidelidadeMembro(Base):
    """Regularidade de dízimo/oferta por membro (relatório "Fidelidade da Igreja" do ACMS).

    Guarda só QUANTOS meses dos últimos 12 tiveram lançamento identificado — nunca valores. Acesso restrito ao
    pastor; respostas com esse dado não entram no histórico enviado à IA externa.
    """

    __tablename__ = "fidelidade_membro"
    __table_args__ = (UniqueConstraint("membro_id", "periodo", "tipo", name="uq_fidelidade_membro"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    membro_id: Mapped[int] = mapped_column(ForeignKey("membro.id"), index=True)
    periodo: Mapped[str] = mapped_column(String(7))  # AAAA-MM: último mês da janela de 12 meses
    tipo: Mapped[str] = mapped_column(String(10), default="dizimo")  # dizimo | oferta
    meses: Mapped[int] = mapped_column(Integer)  # 0 a 12
    lote_id: Mapped[int | None] = mapped_column(ForeignKey("lote_importacao.id"))


class ContribuicaoMensal(Base):
    """Valor devolvido por um membro num mês, por tipo (dízimo ou oferta) — o dado mais sensível do sistema.

    Pedido do pastor (28/10/2026): ver mês e valor quando ele pedir UMA pessoa. O valor fica CIFRADO (Fernet, com a
    SECRET_KEY) e só é aberto na resposta individual 🔒: nunca em listas, rankings, relatórios, PDFs, alertas, logs
    ou para a IA externa; cada consulta fica na auditoria.
    """

    __tablename__ = "contribuicao_mensal"
    __table_args__ = (UniqueConstraint("membro_id", "periodo", "tipo", name="uq_contribuicao_mensal"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    membro_id: Mapped[int] = mapped_column(ForeignKey("membro.id"), index=True)
    periodo: Mapped[str] = mapped_column(String(7))  # AAAA-MM
    tipo: Mapped[str] = mapped_column(String(10))  # dizimo | oferta
    valor_cifrado: Mapped[str] = mapped_column(Text)
    lote_id: Mapped[int | None] = mapped_column(ForeignKey("lote_importacao.id"))


class PresencaES(Base):
    """Participação de uma pessoa na Escola Sabatina num mês (relatório de Presença do Minha ES).

    membro_id fica vazio quando o nome não bate com uma pessoa só do cadastro (ou é interessado).
    """

    __tablename__ = "presenca_es"
    __table_args__ = (UniqueConstraint("nome", "periodo", name="uq_presenca_es"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    membro_id: Mapped[int | None] = mapped_column(ForeignKey("membro.id"), index=True)
    nome: Mapped[str] = mapped_column(String(160))
    igreja_id: Mapped[int | None] = mapped_column(ForeignKey("igreja.id"))
    periodo: Mapped[str] = mapped_column(String(7))  # AAAA-MM
    presenca: Mapped[int] = mapped_column(Integer, default=0)  # % dos sábados do mês (0, 25, 50, 75, 100)
    batizado: Mapped[bool] = mapped_column(Boolean, default=False)
    tem_licao: Mapped[bool] = mapped_column(Boolean, default=False)
    assinatura: Mapped[bool] = mapped_column(Boolean, default=False)
    discipulando: Mapped[bool] = mapped_column(Boolean, default=False)
    discipulado_ativo: Mapped[bool] = mapped_column(Boolean, default=False)
    estudo_biblico: Mapped[bool] = mapped_column(Boolean, default=False)
    amigo_fe: Mapped[bool] = mapped_column(Boolean, default=False)
    lote_id: Mapped[int | None] = mapped_column(ForeignKey("lote_importacao.id"))


class LoteImportacao(Base):
    """Cada arquivo importado (ACMS, Power BI…). A data de referência é a "foto" que o dado representa."""

    __tablename__ = "lote_importacao"

    id: Mapped[int] = mapped_column(primary_key=True)
    fonte: Mapped[str] = mapped_column(String(20))  # acms | powerbi_c1s1 | powerbi_bim | 7mount | es
    referencia: Mapped[date] = mapped_column(Date)  # dia em que o dado foi exportado/lido
    arquivo: Mapped[str] = mapped_column(String(255), default="")
    resumo: Mapped[str] = mapped_column(Text, default="")
    responsavel: Mapped[str] = mapped_column(String(80), default="pastor")
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class MembroHistorico(Base):
    """Diferenças entre uma importação e a anterior: nada do cadastro se perde ao reimportar."""

    __tablename__ = "membro_historico"

    id: Mapped[int] = mapped_column(primary_key=True)
    membro_id: Mapped[int] = mapped_column(ForeignKey("membro.id"), index=True)
    lote_id: Mapped[int | None] = mapped_column(ForeignKey("lote_importacao.id"))
    evento: Mapped[str] = mapped_column(String(20))  # novo | alterado | ausente
    campo: Mapped[str] = mapped_column(String(40), default="")
    valor_antigo: Mapped[str] = mapped_column(Text, default="")
    valor_novo: Mapped[str] = mapped_column(Text, default="")
    quando: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class LogAuditoria(Base):
    """Quem consultou ou mudou o quê (sem o conteúdo sensível)."""

    __tablename__ = "log_auditoria"

    id: Mapped[int] = mapped_column(primary_key=True)
    quando: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
    usuario: Mapped[str] = mapped_column(String(80), default="pastor")
    canal: Mapped[str] = mapped_column(String(20), default="whatsapp")
    acao: Mapped[str] = mapped_column(String(60))  # ex.: membros.contar, indicadores.consultar
    escopo: Mapped[str] = mapped_column(String(120), default="")  # igreja/distrito consultado
    detalhe: Mapped[str] = mapped_column(String(255), default="")


class Automacao(Base):
    """Estado de cada automação (o que ela faz fica no catálogo de assessor/automacoes.py)."""

    __tablename__ = "automacao"

    id: Mapped[int] = mapped_column(primary_key=True)
    codigo: Mapped[str] = mapped_column(String(40), unique=True)  # ex.: resumo_diario
    ativa: Mapped[bool] = mapped_column(Boolean, default=True)
    motivo_pausa: Mapped[str] = mapped_column(String(160), default="")
    atualizado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(),
                                                    onupdate=func.now())


class ExecucaoAutomacao(Base):
    """Cada vez que uma automação de fato rodou (as checagens que não tinham nada a fazer não são gravadas)."""

    __tablename__ = "execucao_automacao"

    id: Mapped[int] = mapped_column(primary_key=True)
    codigo: Mapped[str] = mapped_column(String(40), index=True)
    chave: Mapped[str] = mapped_column(String(10), index=True)  # dia (AAAA-MM-DD): limite de tentativas por dia
    origem: Mapped[str] = mapped_column(String(12), default="agendador")  # agendador | manual
    status: Mapped[str] = mapped_column(String(14), default="em_andamento")  # em_andamento | sucesso | falha
    inicio: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    fim: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    tentativa: Mapped[int] = mapped_column(Integer, default=1)
    resultado: Mapped[str] = mapped_column(String(200), default="")
    erro: Mapped[str] = mapped_column(Text, default="")


class UsoIA(Base):
    """Cada chamada à IA externa: só números (modelo, tokens, segundos de áudio, custo). Nunca o conteúdo."""

    __tablename__ = "uso_ia"

    id: Mapped[int] = mapped_column(primary_key=True)
    quando: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    modelo: Mapped[str] = mapped_column(String(40))
    operacao: Mapped[str] = mapped_column(String(20))  # texto | imagem | audio
    tokens_entrada: Mapped[int] = mapped_column(Integer, default=0)
    tokens_saida: Mapped[int] = mapped_column(Integer, default=0)
    segundos_audio: Mapped[float] = mapped_column(Float, default=0)
    custo_usd: Mapped[Decimal | None] = mapped_column(Numeric(12, 6), nullable=True)  # None = modelo sem preço


class UsuarioApp(Base):
    """Quem entra no aplicativo (hoje só o pastor). Senha só como hash; segredo do código de 6 dígitos cifrado."""

    __tablename__ = "usuario_app"

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(80), unique=True)
    senha_hash: Mapped[str] = mapped_column(String(200))
    totp_cifrado: Mapped[str] = mapped_column(Text)
    ultimo_passo_totp: Mapped[int] = mapped_column(Integer, default=0)  # um código vale uma vez só
    ativo: Mapped[bool] = mapped_column(Boolean, default=False)  # ativa depois do primeiro código certo
    falhas: Mapped[int] = mapped_column(Integer, default=0)
    bloqueado_ate: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class SessaoApp(Base):
    """Sessão de login do aplicativo: só o hash do token fica guardado."""

    __tablename__ = "sessao_app"

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuario_app.id"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    criada_em: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ultimo_uso: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    confirmado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    encerrada: Mapped[bool] = mapped_column(Boolean, default=False)


class CredencialMicrosoft(Base):
    """Tokens OAuth da conta Microsoft 365 da igreja (só leitura de e-mail) — sempre cifrados."""

    __tablename__ = "credencial_microsoft"

    id: Mapped[int] = mapped_column(primary_key=True)
    conta_email: Mapped[str] = mapped_column(String(160), default="")
    refresh_token_enc: Mapped[str] = mapped_column(Text, default="")
    access_token_enc: Mapped[str] = mapped_column(Text, default="")
    expira_em: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    escopos: Mapped[str] = mapped_column(Text, default="")


class Calendario(Base):
    """Calendários do assessor no Google (chave interna → ID do Google)."""

    __tablename__ = "calendario"

    id: Mapped[int] = mapped_column(primary_key=True)
    chave: Mapped[str] = mapped_column(String(32), unique=True)
    nome: Mapped[str] = mapped_column(String(120))
    google_id: Mapped[str] = mapped_column(String(255), default="")


class RotinaItem(Base):
    """Rotina semanal pastoral, editável. Vira evento recorrente no Google após confirmação."""

    __tablename__ = "rotina_item"

    id: Mapped[int] = mapped_column(primary_key=True)
    dia_semana: Mapped[int] = mapped_column(Integer)  # 0=segunda … 6=domingo
    inicio: Mapped[time | None] = mapped_column(Time)  # None = dia inteiro
    fim: Mapped[time | None] = mapped_column(Time)
    atividade: Mapped[str] = mapped_column(String(160))
    calendario_chave: Mapped[str] = mapped_column(String(32))
    horario_estimado: Mapped[bool] = mapped_column(Boolean, default=False)  # "Manhã", "Noite"…
    condicional: Mapped[bool] = mapped_column(Boolean, default=False)  # "quando programado": não vira evento fixo
    observacao: Mapped[str] = mapped_column(String(255), default="")
    ativo: Mapped[bool] = mapped_column(Boolean, default=True)
    google_event_id: Mapped[str] = mapped_column(String(255), default="")


class PausaRotina(Base):
    """Período em que a rotina semanal não vale (férias, viagem, evento fora). Só afeta as respostas do assessor;
    o Google não é alterado."""

    __tablename__ = "pausa_rotina"

    id: Mapped[int] = mapped_column(primary_key=True)
    inicio: Mapped[date] = mapped_column(Date, index=True)
    fim: Mapped[date] = mapped_column(Date)  # inclusive
    motivo: Mapped[str] = mapped_column(String(160), default="")
    origem: Mapped[str] = mapped_column(String(16), default="pastor")  # pastor | sugerida
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


# ---------------- Documentos e agenda ANP (Etapa 3) ----------------

class Documento(Base):
    """Arquivo recebido. O original nunca é alterado; hash evita guardar o mesmo arquivo duas vezes."""

    __tablename__ = "documento"

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(255), default="")
    mimetype: Mapped[str] = mapped_column(String(120), default="")
    sha256: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    caminho: Mapped[str] = mapped_column(String(500))
    origem: Mapped[str] = mapped_column(String(32), default="whatsapp")
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AgendaFonte(Base):
    """Uma versão do PDF da agenda oficial da ANP."""

    __tablename__ = "agenda_fonte"

    id: Mapped[int] = mapped_column(primary_key=True)
    tipo: Mapped[str] = mapped_column(String(16), default="anp", server_default="anp")  # anp | itinerario
    documento_id: Mapped[int] = mapped_column(ForeignKey("documento.id"))
    versao: Mapped[int] = mapped_column(Integer)
    paginas: Mapped[int] = mapped_column(Integer, default=0)
    ano_referencia: Mapped[int | None] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(16), default="processando")  # processando | processada | erro
    erro: Mapped[str] = mapped_column(Text, default="")
    processado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class EventoAnp(Base):
    """Evento extraído do PDF. Só vai para o calendário 'ANP — Agenda Oficial' depois de validado."""

    __tablename__ = "evento_anp"

    id: Mapped[int] = mapped_column(primary_key=True)
    fonte_id: Mapped[int] = mapped_column(ForeignKey("agenda_fonte.id"), index=True)
    chave: Mapped[str] = mapped_column(String(200), index=True)  # título normalizado
    titulo: Mapped[str] = mapped_column(String(255))
    data_inicio: Mapped[date] = mapped_column(Date)
    data_fim: Mapped[date | None] = mapped_column(Date)
    hora_inicio: Mapped[time | None] = mapped_column(Time)
    hora_fim: Mapped[time | None] = mapped_column(Time)
    local: Mapped[str] = mapped_column(String(255), default="")
    departamento: Mapped[str] = mapped_column(String(120), default="")
    pagina: Mapped[int] = mapped_column(Integer)
    confianca: Mapped[str] = mapped_column(String(8), default="media")  # alta | media | baixa
    duvida: Mapped[str] = mapped_column(Text, default="")
    mudanca: Mapped[str] = mapped_column(String(12), default="novo")  # novo | alterado | igual
    anterior_id: Mapped[int | None] = mapped_column(ForeignKey("evento_anp.id"))
    # extraido → validado → sincronizado; ou ignorado; ou ja_no_google (já existe noutro calendário: não duplica)
    status: Mapped[str] = mapped_column(String(16), default="extraido")
    google_event_id: Mapped[str] = mapped_column(String(255), default="")
    ja_no_google: Mapped[str] = mapped_column(String(160), default="", server_default="")  # nome do calendário
    conflito: Mapped[str] = mapped_column(String(255), default="", server_default="")  # compromisso que bate
    # o mesmo evento em outra data noutro calendário (ex.: secretaria da ANP). Só aviso: as duas datas ficam.
    outra_data: Mapped[str] = mapped_column(String(255), default="", server_default="")


# ---------------- Registros do dia a dia (vendas, gastos, ideias, tarefas, clientes) ----------------

class Registro(Base):
    """Ganho, gasto, ideia ou tarefa anotado no grupo. O banco é a fonte da verdade; a planilha recebe
    uma cópia e, se falhar, o registro fica 'pendente' e é reenviado depois."""

    __tablename__ = "registro"

    id: Mapped[int] = mapped_column(primary_key=True)
    mensagem_id: Mapped[int | None] = mapped_column(ForeignKey("mensagem.id"))
    data: Mapped[date] = mapped_column(Date, index=True)
    hora: Mapped[time] = mapped_column(Time)
    tipo: Mapped[str] = mapped_column(String(16))  # ganho | gasto | ideia | tarefa | outro
    descricao: Mapped[str] = mapped_column(Text, default="")
    valor: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0)
    categoria: Mapped[str] = mapped_column(String(40), default="")  # transporte, salário, dízimo e ofertas…
    origem: Mapped[str] = mapped_column(String(8), default="texto")  # texto | audio
    transcricao_original: Mapped[str] = mapped_column(Text, default="")
    planilha_status: Mapped[str] = mapped_column(String(10), default="pendente")  # pendente | enviado
    planilha_erro: Mapped[str] = mapped_column(Text, default="")
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


# ---------------- Base institucional (PA-001) ----------------

class OrgUnidade(Base):
    """Divisão → União → Associação → Distrito (auto-relacionamento)."""

    __tablename__ = "org_unidade"

    id: Mapped[int] = mapped_column(primary_key=True)
    tipo: Mapped[str] = mapped_column(String(16))  # divisao | uniao | associacao | distrito
    nome: Mapped[str] = mapped_column(String(160))
    sigla: Mapped[str] = mapped_column(String(16), default="")
    pai_id: Mapped[int | None] = mapped_column(ForeignKey("org_unidade.id"))

    pai: Mapped["OrgUnidade | None"] = relationship(remote_side="OrgUnidade.id")


class Igreja(Base):
    __tablename__ = "igreja"

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(160))
    distrito_id: Mapped[int | None] = mapped_column(ForeignKey("org_unidade.id"))
    cidade: Mapped[str] = mapped_column(String(120), default="")
    endereco: Mapped[str] = mapped_column(String(255), default="")
    pastor_responsavel: Mapped[str] = mapped_column(String(160), default="")
    situacao: Mapped[str] = mapped_column(String(32), default="ativa")
    # "igreja" (organizada: dirigida por anciãos) | "grupo" (dirigido por um diretor) | "" = ainda não lido do ACMS
    tipo: Mapped[str] = mapped_column(String(20), default="", server_default="")
    origem: Mapped[str] = mapped_column(String(64), default="")
    atualizado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(),
                                                    onupdate=func.now())


class Membro(Base):
    __tablename__ = "membro"

    id: Mapped[int] = mapped_column(primary_key=True)
    id_oficial: Mapped[str] = mapped_column(String(64), default="")
    nome: Mapped[str] = mapped_column(String(160))
    igreja_id: Mapped[int | None] = mapped_column(ForeignKey("igreja.id"))
    situacao: Mapped[str] = mapped_column(String(32), default="")
    data_batismo: Mapped[date | None] = mapped_column(Date)
    data_nascimento: Mapped[date | None] = mapped_column(Date)
    contato_autorizado: Mapped[str] = mapped_column(String(120), default="")
    departamento: Mapped[str] = mapped_column(String(80), default="")
    funcao: Mapped[str] = mapped_column(String(80), default="")
    origem: Mapped[str] = mapped_column(String(64), default="")
    atualizado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(),
                                                    onupdate=func.now())
    # Importação do ACMS (Etapa 4). chave = nome normalizado + nascimento: reimportar atualiza, não duplica.
    chave: Mapped[str | None] = mapped_column(String(220), unique=True, index=True)
    e_membro: Mapped[bool] = mapped_column(Boolean, default=True)  # False = só oficial (ex.: secretária distrital)
    celular: Mapped[str] = mapped_column(String(20), default="")
    outros_telefones: Mapped[str] = mapped_column(String(120), default="")
    email: Mapped[str] = mapped_column(String(160), default="")
    whatsapp: Mapped[str] = mapped_column(String(60), default="")
    classificacao: Mapped[str] = mapped_column(String(40), default="")  # GER: Frequente, Não frequente…
    sexo: Mapped[str] = mapped_column(String(1), default="")
    estado_civil: Mapped[str] = mapped_column(String(20), default="")
    profissao: Mapped[str] = mapped_column(String(120), default="")
    # WhatsApp confirmado: número como o WhatsApp o registra. Nunca sobrescrito pela importação do ACMS.
    wa_destino: Mapped[str] = mapped_column(String(32), default="")
    wa_fonte: Mapped[str] = mapped_column(String(16), default="")  # acms | variacao | contato | escolhido


class SugestaoContato(Base):
    """Contato salvo no WhatsApp do pastor que pode ser desta pessoa; ele escolhe no dia ('usar 2b')."""

    __tablename__ = "sugestao_contato"

    id: Mapped[int] = mapped_column(primary_key=True)
    membro_id: Mapped[int] = mapped_column(ForeignKey("membro.id"), index=True)
    numero: Mapped[str] = mapped_column(String(32))
    nome_contato: Mapped[str] = mapped_column(String(160))
    pontuacao: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(12), default="pendente")  # pendente | escolhida | descartada


class Visita(Base):
    """Visita pastoral já feita. `resumo` é administrativo (aparece nas listas); `detalhes_cifrados` guarda o que
    for sensível (saúde, aconselhamento) cifrado — só aparece quando o pastor pede."""

    __tablename__ = "visita"

    id: Mapped[int] = mapped_column(primary_key=True)
    data: Mapped[date] = mapped_column(Date, index=True)
    membro_id: Mapped[int | None] = mapped_column(ForeignKey("membro.id"), index=True)
    pessoa: Mapped[str] = mapped_column(String(160))  # como foi dito ("família Silva")
    igreja_id: Mapped[int | None] = mapped_column(ForeignKey("igreja.id"))
    tipo: Mapped[str] = mapped_column(String(16), default="visita")  # visita | enfermo | aconselhamento | outro
    resumo: Mapped[str] = mapped_column(String(255), default="")
    detalhes_cifrados: Mapped[str] = mapped_column(Text, default="")
    origem: Mapped[str] = mapped_column(String(8), default="texto")
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class EstudoBiblico(Base):
    """Estudo bíblico acompanhado pelo pastor."""

    __tablename__ = "estudo_biblico"

    id: Mapped[int] = mapped_column(primary_key=True)
    interessado: Mapped[str] = mapped_column(String(160))
    membro_id: Mapped[int | None] = mapped_column(ForeignKey("membro.id"))
    igreja_id: Mapped[int | None] = mapped_column(ForeignKey("igreja.id"))
    serie: Mapped[str] = mapped_column(String(120), default="")
    licao_atual: Mapped[int] = mapped_column(Integer, default=1)
    total_licoes: Mapped[int | None] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(12), default="ativo")  # ativo | pausado | concluido | batismo | desistiu
    inicio: Mapped[date] = mapped_column(Date)
    atualizado_em: Mapped[date] = mapped_column(Date)
    observacao: Mapped[str] = mapped_column(String(255), default="")


class EnvioAniversario(Base):
    """Felicitação proposta no grupo; só é enviada à pessoa depois do comando do pastor ('enviar N')."""

    __tablename__ = "envio_aniversario"
    __table_args__ = (UniqueConstraint("membro_id", "data", name="uq_envio_aniversario_membro_data"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    membro_id: Mapped[int] = mapped_column(ForeignKey("membro.id"))
    data: Mapped[date] = mapped_column(Date, index=True)
    ordem: Mapped[int] = mapped_column(Integer)  # número mostrado na lista do dia
    texto: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(10), default="proposto")  # proposto | enviado | pulado | erro
    wa_id: Mapped[str] = mapped_column(String(128), default="")
    erro: Mapped[str] = mapped_column(Text, default="")
    enviado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Lider(Base):
    """Cargo de uma pessoa numa igreja (uma linha por cargo)."""

    __tablename__ = "lider"

    id: Mapped[int] = mapped_column(primary_key=True)
    membro_id: Mapped[int | None] = mapped_column(ForeignKey("membro.id"))
    nome: Mapped[str] = mapped_column(String(160))
    igreja_id: Mapped[int | None] = mapped_column(ForeignKey("igreja.id"))
    departamento: Mapped[str] = mapped_column(String(120), default="")
    cargo: Mapped[str] = mapped_column(String(120), default="")
    origem: Mapped[str] = mapped_column(String(32), default="")  # acms | manual
    inicio: Mapped[date | None] = mapped_column(Date)
    fim: Mapped[date | None] = mapped_column(Date)
    contato_autorizado: Mapped[str] = mapped_column(String(120), default="")
    responsabilidades: Mapped[str] = mapped_column(Text, default="")
    ordem: Mapped[int] = mapped_column(Integer, default=0)
