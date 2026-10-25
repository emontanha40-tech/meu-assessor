"""Gera ROBO_IA_MASTER_PLAN.xlsx — centro de controle do desenvolvimento.

Uso:  python docs/historico/gerar_master_plan.py
A planilha é sempre regerada a partir deste arquivo; edite aqui, não no Excel,
o que for estrutura (abas, colunas, requisitos). Status e resultados de teste
podem ser atualizados direto na planilha entre uma geração e outra.
"""
from __future__ import annotations

from datetime import date
from pathlib import Path

from openpyxl import Workbook
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.table import Table, TableStyleInfo

SAIDA = Path(__file__).resolve().parent / "ROBO_IA_MASTER_PLAN.xlsx"  # fica ao lado deste arquivo

AZUL = "1F2A44"
AZUL_CLARO = "E8EDF5"
CINZA = "6B7280"
BRANCO = "FFFFFF"

STATUS = ["Não iniciado", "Em andamento", "Implementado", "Testado", "Bloqueado", "Pendente usuário"]
PRIORIDADE = ["P0 - Crítica", "P1 - Alta", "P2 - Média", "P3 - Baixa"]

COLS_REQ = ["ID", "Módulo", "Descrição", "Prioridade", "Dependências", "Status",
            "Critérios de aceite", "Resultado dos testes"]

# --------------------------------------------------------------------------
# Requisitos (aba Funcionalidades). Status reflete o estado real do projeto.
# --------------------------------------------------------------------------
R = [
    # Fundação
    ("F-001", "Fundação", "Infra Docker: Postgres, Redis, Evolution API e n8n rodando localmente", "P0 - Crítica", "", "Testado",
     "docker compose ps mostra os 4 serviços Up; Postgres healthy", "OK 23/10/2026 — 4 serviços Up, Evolution e n8n respondendo HTTP 200"),
    ("F-002", "Fundação", "WhatsApp conectado via Evolution (instância meu-assessor)", "P0 - Crítica", "F-001", "Testado",
     "connectionState = open", "OK 23/10/2026 — estado open"),
    ("F-003", "Fundação", "Grupo 'Meu Assessor' identificado como canal privado do robô", "P0 - Crítica", "F-002", "Testado",
     "ID do grupo registrado na configuração", "OK — 120363432173387685@g.us"),
    ("F-004", "Fundação", "Repositório Git + .gitignore protegendo segredos", "P0 - Crítica", "", "Implementado",
     ".env e chaves fora do Git", ""),
    ("F-005", "Fundação", "Backend FastAPI (serviço app) no docker compose", "P0 - Crítica", "F-001", "Em andamento",
     "GET /health retorna ok com banco e Redis acessíveis", ""),
    ("F-006", "Fundação", "Banco relacional com migrações Alembic", "P0 - Crítica", "F-005", "Em andamento",
     "alembic upgrade head cria todas as tabelas sem erro", ""),
    ("F-007", "Fundação", "Configuração por variáveis de ambiente (.env)", "P0 - Crítica", "F-005", "Em andamento",
     "Nenhum segredo no código-fonte", ""),
    ("F-008", "Fundação", "Logs estruturados de execução e auditoria", "P1 - Alta", "F-005", "Não iniciado",
     "Toda ação de agente gera registro com data, agente, entrada, saída", ""),
    # WhatsApp
    ("W-001", "WhatsApp", "Receber webhook messages.upsert da Evolution", "P0 - Crítica", "F-005", "Em andamento",
     "Mensagem enviada no grupo chega ao backend e é salva", ""),
    ("W-002", "WhatsApp", "Filtrar somente o grupo autorizado", "P0 - Crítica", "W-001", "Em andamento",
     "Mensagens de outras conversas são ignoradas e não são armazenadas", ""),
    ("W-003", "WhatsApp", "Deduplicação por ID da mensagem", "P0 - Crítica", "W-001", "Em andamento",
     "Webhook repetido não gera ação duplicada", ""),
    ("W-004", "WhatsApp", "Evitar loop com mensagens do próprio robô", "P0 - Crítica", "W-001", "Em andamento",
     "Respostas do robô não disparam nova execução", ""),
    ("W-005", "WhatsApp", "Transcrição de áudio (Whisper)", "P1 - Alta", "W-001", "Não iniciado",
     "Áudio de 30s em português transcrito e respondido", ""),
    ("W-006", "WhatsApp", "Recebimento de PDFs e planilhas", "P1 - Alta", "W-001", "Não iniciado",
     "Arquivo enviado no grupo é salvo e classificado", ""),
    ("W-007", "WhatsApp", "Histórico de conversas", "P1 - Alta", "F-006", "Em andamento",
     "Mensagens recebidas e enviadas persistidas", ""),
    ("W-008", "WhatsApp", "Adaptador de canal (troca futura para API oficial da Meta)", "P2 - Média", "W-001", "Em andamento",
     "Interface única de envio/recebimento; Evolution é uma implementação", ""),
    ("W-009", "WhatsApp", "Encaminhar webhook ao n8n (compatibilidade com fluxos existentes)", "P2 - Média", "W-001", "Em andamento",
     "Fluxos n8n continuam recebendo eventos", ""),
    # IA
    ("IA-001", "IA", "Agente Coordenador: identificar intenção e rotear", "P0 - Crítica", "W-001", "Em andamento",
     "Comandos de exemplo roteados para o agente correto", ""),
    ("IA-002", "IA", "Provedor de IA configurável (OpenAI / Anthropic)", "P1 - Alta", "IA-001", "Em andamento",
     "Troca de provedor só por variável de ambiente", ""),
    ("IA-003", "IA", "Ferramentas controladas por agente + confirmação para ações sensíveis", "P0 - Crítica", "IA-001", "Não iniciado",
     "Criar/editar/cancelar evento exige confirmação explícita", ""),
    ("IA-004", "IA", "Memória de preferências e instruções autorizadas", "P2 - Média", "IA-001", "Não iniciado",
     "Preferência ensinada é aplicada em comandos seguintes", ""),
    # Agenda
    ("AG-001", "Agenda", "OAuth 2.0 Google Calendar com escopo mínimo", "P1 - Alta", "F-005", "Não iniciado",
     "Token salvo criptografado; renovação automática", ""),
    ("AG-002", "Agenda", "Criar calendários: ANP, Rotina, Distritais, Visitas, Estudos, Reuniões, Pessoal", "P1 - Alta", "AG-001", "Não iniciado",
     "7 calendários existentes após setup, sem duplicar em reexecução", ""),
    ("AG-003", "Agenda", "Consultar compromissos (hoje, amanhã, semana)", "P1 - Alta", "AG-001", "Não iniciado",
     "'Quais compromissos tenho amanhã?' lista eventos reais", ""),
    ("AG-004", "Agenda", "Criar/editar/cancelar eventos com confirmação", "P1 - Alta", "AG-001, IA-003", "Não iniciado",
     "Evento criado só após 'sim'", ""),
    ("AG-005", "Agenda", "Detecção de conflitos", "P1 - Alta", "AG-003", "Não iniciado",
     "Sobreposição detectada e reportada sem resolver sozinho", ""),
    ("AG-006", "Agenda", "Rotina semanal pastoral recorrente e editável", "P1 - Alta", "AG-002", "Não iniciado",
     "Rotina da aba 'Rotina semanal' refletida no calendário", ""),
    ("AG-007", "Agenda", "Conflito mentoria x visitas (ter/qui) sinalizado", "P1 - Alta", "AG-006", "Não iniciado",
     "Alerta gerado; nenhuma alteração sem aprovação", ""),
    ("AG-008", "Agenda", "Exceções: férias, viagens, feriados, eventos oficiais", "P2 - Média", "AG-006", "Não iniciado",
     "Exceção suspende rotina no período", ""),
    # PDF ANP
    ("PDF-001", "Agenda ANP", "Receber PDF da agenda ANP pelo WhatsApp", "P1 - Alta", "W-006", "Não iniciado",
     "PDF salvo com hash e versão", ""),
    ("PDF-002", "Agenda ANP", "Extrair texto e tabelas; OCR quando necessário", "P1 - Alta", "PDF-001", "Não iniciado",
     "Texto extraído de PDF real com página de origem", ""),
    ("PDF-003", "Agenda ANP", "Interpretar eventos (datas, horários, locais, departamentos, multi-dia)", "P1 - Alta", "PDF-002", "Não iniciado",
     "Eventos estruturados; campos ausentes marcados como incertos, nunca inventados", ""),
    ("PDF-004", "Agenda ANP", "Comparar versões: novos e modificados (ausência ≠ cancelamento)", "P1 - Alta", "PDF-003", "Não iniciado",
     "Relatório de diferenças entre duas versões", ""),
    ("PDF-005", "Agenda ANP", "Revisão humana de itens ambíguos antes de sincronizar", "P1 - Alta", "PDF-003", "Não iniciado",
     "Somente eventos validados vão ao calendário", ""),
    ("PDF-006", "Agenda ANP", "Sincronizar eventos validados com 'ANP — Agenda Oficial'", "P1 - Alta", "PDF-005, AG-002", "Não iniciado",
     "Sem duplicidade em reimportação", ""),
    # Automações
    ("AU-001", "Automações", "Resumo diário no WhatsApp", "P1 - Alta", "AG-003", "Não iniciado",
     "Mensagem no horário configurado com agenda do dia", ""),
    ("AU-002", "Automações", "Resumo semanal", "P2 - Média", "AG-003", "Não iniciado", "", ""),
    ("AU-003", "Automações", "Alerta de mudanças na agenda ANP", "P2 - Média", "PDF-004", "Não iniciado", "", ""),
    ("AU-004", "Automações", "Alerta de conflitos", "P2 - Média", "AG-005", "Não iniciado", "", ""),
    ("AU-005", "Automações", "Agendador persistente com filas, retentativas e logs", "P1 - Alta", "F-005", "Não iniciado",
     "Tarefa falha é reexecutada; nada duplica", ""),
    # Pastoral
    ("PA-001", "Pastoral", "Modelo hierárquico Divisão→União→Associação→Distrito→Igreja→Membro", "P1 - Alta", "F-006", "Em andamento",
     "Tabelas e relações criadas", ""),
    ("PA-002", "Pastoral", "Importação Excel/CSV/Google Sheets com mapeamento de colunas", "P1 - Alta", "PA-001", "Não iniciado", "", ""),
    ("PA-003", "Pastoral", "Detecção de duplicidades e histórico de alterações", "P1 - Alta", "PA-002", "Não iniciado", "", ""),
    ("PA-004", "Pastoral", "Visitas pastorais e estudos bíblicos", "P1 - Alta", "PA-001", "Não iniciado", "", ""),
    ("PA-005", "Pastoral", "Área restrita para dados confidenciais (aconselhamento)", "P0 - Crítica", "PA-001", "Não iniciado",
     "Acesso separado, criptografado e auditado", ""),
    # Indicadores
    ("IN-001", "Indicadores", "Indicadores ministeriais com separação oficial/local/pendente/projeção", "P2 - Média", "PA-002", "Não iniciado", "", ""),
    ("IN-002", "Indicadores", "Relatórios PDF/Excel", "P2 - Média", "IN-001", "Não iniciado", "", ""),
    # Finanças / Documentos
    ("FI-001", "Finanças", "Receitas, despesas, categorias, contas a pagar/receber", "P2 - Média", "F-006", "Não iniciado", "", ""),
    ("FI-002", "Finanças", "Alertas de vencimento", "P2 - Média", "FI-001, AU-005", "Não iniciado", "", ""),
    ("FI-003", "Finanças", "Nunca executar pagamentos/transferências automaticamente", "P0 - Crítica", "", "Implementado",
     "Nenhuma ferramenta de pagamento existe no sistema", "Garantido por desenho"),
    ("DO-001", "Documentos", "Armazenar, classificar e pesquisar documentos recebidos", "P2 - Média", "W-006", "Não iniciado", "", ""),
    # Painel
    ("PW-001", "Painel web", "Painel responsivo (azul-marinho/branco/cinza) com login", "P2 - Média", "F-005", "Não iniciado", "", ""),
    # Segurança
    ("SE-001", "Segurança", "Autenticação e permissões no painel", "P1 - Alta", "PW-001", "Não iniciado", "", ""),
    ("SE-002", "Segurança", "Criptografia de tokens OAuth e dados sensíveis", "P0 - Crítica", "F-006", "Não iniciado", "", ""),
    ("SE-003", "Segurança", "Backup automático do banco", "P1 - Alta", "F-006", "Não iniciado", "", ""),
    # Testes
    ("TE-001", "Testes", "Suíte Pytest rodando no container", "P0 - Crítica", "F-005", "Em andamento",
     "pytest verde", ""),
]

# Estado real após cada etapa (sobrepõe o status da lista R).
ATUALIZACOES = {
    "F-005": ("Testado", "OK 23/10 — GET /health = ok; container app no compose"),
    "F-006": ("Testado", "OK 23/10 — migração f3ce2f9629fc criou 8 tabelas no banco assessor"),
    "F-007": ("Implementado", "Segredos lidos do .env; nenhum no código"),
    "W-001": ("Testado", "OK 23/10 — e2e: webhook → backend → resposta real no grupo"),
    "W-002": ("Testado", "pytest test_ignora_outras_conversas_sem_armazenar"),
    "W-003": ("Testado", "pytest test_webhook_repetido_nao_duplica"),
    "W-004": ("Testado", "pytest test_eco_da_resposta_do_robo_nao_gera_loop"),
    "W-005": ("Testado", "OK 23/10 — áudio real transcrito e respondido no grupo"),
    "IA-003": ("Testado", "pytest: sim cria, não cancela, expira em 30 min, segundo 'sim' não duplica"),
    "AG-001": ("Testado", "OK 24/10 — conta real conectada; tokens cifrados"),
    "AG-002": ("Testado", "OK 24/10 — 7 calendários criados no Google; pytest garante não duplicar"),
    "AG-003": ("Implementado", "pytest: consulta por período, ignora calendários de terceiros"),
    "AG-004": ("Implementado", "Criar com confirmação (pytest). Editar/cancelar: próxima iteração"),
    "AG-005": ("Testado", "pytest: sobreposição detectada; dia inteiro/livre não contam; nada é resolvido sozinho"),
    "AG-006": ("Testado", "OK 24/10 — 19 eventos recorrentes criados no Google após 'sim'; 3 condicionais não fixados"),
    "AG-007": ("Testado", "Conflito ter/qui sinalizado na proposta e nas consultas; mantido sem alteração"),
    "AG-008": ("Testado", "Pausas automáticas pelo itinerário (3 períodos reais) + manuais; culto com a igreja do dia"),
    "AU-001": ("Implementado", "APScheduler 06:30 (RESUMO_DIARIO_HORA); comando 'resumo' testado"),
    "SE-002": ("Testado", "Tokens OAuth cifrados com Fernet (pytest)"),
    "W-006": ("Implementado", "PDF recebido, guardado por hash (original intocado); outros tipos avisados"),
    "PDF-001": ("Testado", "pytest: PDF salvo com hash; versão incremental; reenvio do mesmo PDF não relê"),
    "PDF-002": ("Testado", "pdfplumber (texto + tabelas) + imagem JPEG por página; IA de visão cobre escaneados"),
    "PDF-003": ("Testado", "Real 24/10 (gpt-4o): multi-dia, hora sem término não inventada, local, depto"),
    "PDF-004": ("Testado", "pytest: novos/alterados/iguais; ausentes só reportados (não cancela)"),
    "PDF-005": ("Testado", "pytest: só 'alta' vai no 'sim'; demais esperam validar/ignorar"),
    "PDF-006": ("Testado", "pytest: cria no ANP, alterado = PATCH no mesmo evento, igual não reenvia"),
    "DO-001": ("Em andamento", "Armazenamento de PDF pronto; classificação/pesquisa geral na Etapa 6"),
    "W-007": ("Testado", "Entrada e saída gravadas na tabela mensagem (e2e)"),
    "W-008": ("Implementado", "Interface Canal + EvolutionCanal"),
    "IA-001": ("Implementado", "pytest roteamento + módulos não construídos não inventam dados; real aguarda chave"),
    "IA-002": ("Em andamento", "OpenAI implementado; Anthropic previsto"),
    "PA-001": ("Testado", "24/10: 7 igrejas, 291 pessoas (290 membros + secretária distrital), 261 cargos"),
    "PA-002": ("Testado", "Importador ACMS (CSV ;) com prévia; real: 291/261 gravados; Excel/Sheets genérico depois"),
    "PA-003": ("Testado", "Chave nome+nascimento; reimportação = 0 novas/291 iguais; ausentes só reportados"),
    "TE-001": ("Testado", "159 testes passando no container"),
    "PA-004": ("Testado", "Visitas (visita/enfermo/aconselhamento) e estudos bíblicos por frase livre; IA real 4/4"),
    "PA-005": ("Testado", "Detalhes sensíveis cifrados (Fernet); listas mostram só resumo; abre só com pedido"),
    "IN-001": ("Implementado", "Relatório do mês: visitas, estudos, batismos previstos, membros por classificação"),
    "FI-001": ("Implementado", "Ganhos/gastos pessoais com categoria (texto ou áudio), banco + planilha; IA real 5/5"),
    "W-009": ("Implementado", "Repasse ao n8n REMOVIDO (24/10): o robô registra direto"),
}

AGENTES = [
    ("AGT-01", "Coordenador Geral", "Recebe comandos, identifica intenção, distribui e acompanha", "Todas (roteamento)", "Não", "Em andamento"),
    ("AGT-02", "Agenda Inteligente", "Compromissos, recorrências, conflitos, lembretes", "Google Calendar", "Criar/editar/cancelar", "Não iniciado"),
    ("AGT-03", "Finanças", "Receitas, despesas, boletos, relatórios", "Banco local, Sheets", "Registrar lançamentos", "Não iniciado"),
    ("AGT-04", "Documentos", "Recebe, classifica, armazena e pesquisa arquivos", "Armazenamento, Drive", "Excluir", "Não iniciado"),
    ("AGT-05", "Tarefas e Projetos", "Atividades, prazos, checklists", "Banco local", "Não", "Não iniciado"),
    ("AGT-06", "Pesquisa", "Pesquisa com fontes", "Web (controlada)", "Não", "Não iniciado"),
    ("AGT-07", "Comunicação", "Mensagens autorizadas, e-mails, notificações", "WhatsApp, Gmail", "Enviar a terceiros", "Não iniciado"),
    ("AGT-08", "Indicadores", "Consolida dados e gera dashboards", "Banco local", "Não", "Não iniciado"),
    ("AGT-09", "Gestão Fiscal", "Documentos fiscais e vencimentos", "Banco local", "Integrações fiscais", "Não iniciado"),
    ("AGT-10", "Gestão Pastoral", "Igrejas, membros, visitas, estudos", "Banco local", "Alterar cadastros", "Não iniciado"),
    ("AGT-11", "Gestão Institucional", "Calendário ANP, programações oficiais", "PDF, Google Calendar", "Sincronizar agenda", "Não iniciado"),
]

INTEGRACOES = [
    ("INT-01", "Evolution API (WhatsApp)", "Ativa", "API key (.env)", "Uso pessoal; trocar por API oficial ao virar produto"),
    ("INT-02", "OpenAI (GPT + Whisper)", "Pendente usuário", "OPENAI_API_KEY no .env", "Necessária para IA e transcrição"),
    ("INT-03", "Anthropic (Claude)", "Opcional", "ANTHROPIC_API_KEY no .env", "Provedor alternativo"),
    ("INT-04", "Google Sheets", "Em configuração", "Conta de serviço n8n-704@meu-assessor-512601", "Planilha Meu Assessor"),
    ("INT-05", "Google Calendar", "Não iniciado", "OAuth 2.0 (usuário)", "Escopo calendar"),
    ("INT-06", "Google Drive", "Não iniciado", "OAuth 2.0 (usuário)", "Escopo drive.file"),
    ("INT-07", "Gmail", "Não iniciado", "OAuth 2.0 (usuário)", "Somente se autorizado"),
    ("INT-08", "n8n", "Ativa", "Conta local", "Fluxos Registro e Relatório 20h"),
    ("INT-09", "WhatsApp Business Platform (Meta)", "Futuro", "App Meta + número dedicado", "Para versão Pastor One"),
]

BANCO = [
    ("org_unidade", "Hierarquia Divisão/União/Associação/Distrito", "id, tipo, nome, pai_id", "PA-001"),
    ("igreja", "Igrejas", "id, nome, distrito_id, cidade, endereço, pastor, situação", "PA-001"),
    ("membro", "Membros", "id, igreja_id, nome, situação, batismo, nascimento, contato, origem", "PA-001"),
    ("lider", "Líderes e departamentos", "id, membro_id, igreja_id, departamento, cargo, período", "PA-001"),
    ("mensagem", "Histórico WhatsApp", "id, wa_id (único), direção, texto, tipo, criado_em", "W-007"),
    ("execucao_agente", "Log de execuções", "id, agente, intenção, entrada, saída, status, erro", "F-008"),
    ("confirmacao_pendente", "Ações aguardando 'sim'", "id, ação, payload, expira_em, status", "IA-003"),
    ("preferencia", "Memória de preferências", "id, chave, valor, origem, criado_em", "IA-004"),
    ("documento", "Arquivos recebidos", "id, nome, tipo, hash, caminho, origem", "DO-001"),
    ("agenda_fonte", "Versões do PDF ANP", "id, documento_id, versão, hash, processado_em", "PDF-001"),
    ("evento_extraido", "Eventos extraídos do PDF", "id, fonte_id, título, início, fim, local, depto, página, confiança, status", "PDF-003"),
    ("visita", "Visitas pastorais", "id, igreja_id, membro_id, data, status, observação administrativa", "PA-004"),
    ("estudo_biblico", "Estudos bíblicos", "id, interessado, igreja_id, série, lição, status", "PA-004"),
    ("lancamento", "Finanças", "id, tipo, categoria, valor, vencimento, pago_em", "FI-001"),
]

COMANDOS = [
    ("Organize minha semana.", "Agenda", "Lista compromissos e sugere organização", "Não"),
    ("Quais compromissos tenho amanhã?", "Agenda", "Consulta Google Calendar", "Não"),
    ("Confira a agenda da Associação.", "Institucional", "Eventos ANP do período", "Não"),
    ("Cadastre uma visita pastoral.", "Pastoral", "Cria registro de visita", "Sim"),
    ("Mostre os membros da igreja Central.", "Pastoral", "Lista membros (dados autorizados)", "Não"),
    ("Prepare o relatório mensal.", "Indicadores", "Gera relatório com fontes", "Não"),
    ("Quais contas vencem esta semana?", "Finanças", "Lista vencimentos", "Não"),
    ("Procure o documento que enviei ontem.", "Documentos", "Busca por data/conteúdo", "Não"),
    ("Crie uma reunião para quinta-feira.", "Agenda", "Cria evento", "Sim"),
    ("Atualize os indicadores da igreja.", "Indicadores", "Recalcula a partir de importações", "Não"),
]

ROTINA = [
    ("Segunda", "Dia todo", "", "Folga — cuidado físico, mental, espiritual e familiar", "Rotina Pastoral Semanal", ""),
    ("Terça", "Manhã", "", "Indicadores, ACMS, Power BI e 7mont", "Rotina Pastoral Semanal", ""),
    ("Terça", "17:00", "18:00", "Refeição e família", "Agenda Pessoal e Familiar", ""),
    ("Terça", "18:00", "20:00", "Visitas e estudos bíblicos", "Visitas Pastorais", "CONFLITO com mentoria 19:30–20:30"),
    ("Terça", "19:30", "20:30", "Mentoria de líderes", "Reuniões e Comissões", "CONFLITO com visitas 18:00–20:00"),
    ("Quarta", "Manhã", "", "Atividades administrativas e indicadores", "Rotina Pastoral Semanal", ""),
    ("Quarta", "19:00", "21:00", "Culto", "Rotina Pastoral Semanal", "Evitar reuniões simultâneas"),
    ("Quinta", "Manhã", "", "Indicadores e atividades administrativas", "Rotina Pastoral Semanal", ""),
    ("Quinta", "14:00", "17:00", "Agendamento de visitas", "Visitas Pastorais", ""),
    ("Quinta", "17:00", "18:00", "Refeição e família", "Agenda Pessoal e Familiar", ""),
    ("Quinta", "18:00", "20:00", "Visitas e estudos bíblicos", "Visitas Pastorais", "CONFLITO com mentoria 19:30–20:30"),
    ("Quinta", "19:30", "20:30", "Mentoria de líderes", "Reuniões e Comissões", "CONFLITO com visitas 18:00–20:00"),
    ("Sexta", "17:00", "", "Preparação", "Rotina Pastoral Semanal", ""),
    ("Sexta", "18:00", "19:00", "Culto familiar e pôr do sol", "Agenda Pessoal e Familiar", ""),
    ("Sexta", "Após 19:00", "", "Pequenos grupos ou reunião de jovens (quando programados)", "Rotina Pastoral Semanal", "Condicional"),
    ("Sábado", "09:00", "", "Escola Sabatina", "Rotina Pastoral Semanal", ""),
    ("Sábado", "10:15", "", "Culto", "Rotina Pastoral Semanal", ""),
    ("Sábado", "Após almoço", "", "Comissões e treinamentos conforme programação", "Reuniões e Comissões", "Condicional"),
    ("Sábado", "14:00", "16:00", "Reforço de visitas (quando disponível)", "Visitas Pastorais", "Condicional"),
    ("Sábado", "Noite", "", "Atividades familiares e confraternização", "Agenda Pessoal e Familiar", ""),
    ("Domingo", "09:00", "11:00", "Desbravadores", "Rotina Pastoral Semanal", ""),
    ("Domingo", "19:30", "21:00", "Culto", "Rotina Pastoral Semanal", ""),
]

SEGURANCA = [
    ("SEG-01", "Segredos somente em .env, fora do Git", "Implementado"),
    ("SEG-02", "Robô só lê o grupo autorizado; demais conversas são descartadas sem armazenar", "Em andamento"),
    ("SEG-03", "Nenhuma mensagem a terceiros sem autorização explícita", "Implementado (por desenho)"),
    ("SEG-04", "Nenhum pagamento/transferência automático", "Implementado (por desenho)"),
    ("SEG-05", "Dados de aconselhamento em área separada e restrita", "Implementado (cifrado no banco)"),
    ("SEG-06", "Não usar dados sensíveis para classificar membros", "Implementado (por desenho)"),
    ("SEG-07", "Sem treinamento de modelo com dados pessoais", "Implementado (por desenho)"),
    ("SEG-08", "Tokens OAuth criptografados em repouso", "Não iniciado"),
    ("SEG-09", "Backup diário do Postgres", "Não iniciado"),
    ("SEG-10", "Registro de base legal (LGPD) por tipo de dado", "Não iniciado"),
]

DEPLOY = [
    ("Desenvolvimento", "PC local (Docker Desktop)", "Ativo"),
    ("Homologação", "A definir (VPS ou Railway)", "Não iniciado"),
    ("Produção", "A definir — somente com aprovação do usuário", "Não iniciado"),
]

CUSTOS = [
    ("OpenAI GPT-4o-mini", "Por uso", "~R$ 5–30/mês em uso pessoal (estimativa, depende do volume)"),
    ("OpenAI Whisper", "US$ 0,006/min de áudio", "Depende do volume de áudios"),
    ("Evolution API", "Grátis (auto-hospedado)", "Roda no PC"),
    ("n8n", "Grátis (auto-hospedado)", "Roda no PC"),
    ("Google APIs", "Grátis nas cotas pessoais", ""),
    ("Hospedagem futura", "A definir", "VPS ~R$ 30–80/mês"),
]

ROADMAP = [
    ("Etapa 1", "Auditoria, planilha-mestre, arquitetura, núcleo FastAPI + WhatsApp", "Implementado"),
    ("Etapa 2", "Agenda: Google Calendar, rotina semanal, conflitos, resumo diário", "Testado"),
    ("Etapa 3", "PDF da agenda ANP: extração, versões, revisão, sincronização", "Implementado"),
    ("Etapa 4", "Igrejas, membros, líderes, importação de planilhas", "Testado"),
    ("Etapa 5", "Visitas, estudos bíblicos, indicadores e relatórios", "Testado"),
    ("Etapa 6", "Finanças e documentos", "Não iniciado"),
    ("Etapa 7", "Painel web", "Não iniciado"),
    ("Etapa 8", "Homologação, backup, monitoramento", "Não iniciado"),
    ("Etapa 9", "Configuração com dados reais (assistente)", "Não iniciado"),
    ("Etapa 10", "Publicação (com aprovação)", "Não iniciado"),
]

TREINAMENTO = [
    (1, "Conectar Google Calendar"), (2, "Identificar calendários existentes"), (3, "Importar rotina semanal"),
    (4, "Enviar PDF real da agenda ANP"), (5, "Processar e validar eventos"), (6, "Enviar planilhas de igrejas e membros"),
    (7, "Mapear colunas e validar cadastros"), (8, "Importar líderes e departamentos"), (9, "Configurar indicadores"),
    (10, "Conectar Google Drive"), (11, "Conectar Gmail (se autorizado)"), (12, "Configurar WhatsApp Business"),
    (13, "Definir horários dos resumos"), (14, "Definir permissões e confirmações"), (15, "Testes com dados reais"),
]

FONTES = [
    ("Agenda oficial ANP", "PDF enviado pelo usuário", "Oficial", "Aguardando primeiro envio"),
    ("Cadastro de membros", "Planilha do usuário / sistema oficial", "Oficial", "Aguardando"),
    ("Indicadores ACMS / 7mont / Power BI", "Sistemas institucionais", "Oficial", "Aguardando acesso/exportação"),
    ("Rotina semanal", "Comando mestre (23/10/2026)", "Pessoal", "Registrada"),
]

DECISOES = [
    (date(2026, 10, 23), "Projeto novo em Documentos\\meu-assessor, separado do Pastor-One", "Decisão do usuário"),
    (date(2026, 10, 23), "WhatsApp via Evolution (Baileys) com adaptador para API oficial futura", "Decisão do usuário"),
    (date(2026, 10, 23), "Prioridade após a base: Agenda + rotina + PDF ANP", "Decisão do usuário"),
    (date(2026, 10, 23), "Backend Python 3.12 + FastAPI + SQLAlchemy + Alembic, rodando no Docker", "Técnica: ecossistema forte para PDF/OCR/IA"),
    (date(2026, 10, 23), "Reaproveitar Postgres/Redis existentes; banco 'assessor' separado", "Técnica: isolamento de dados"),
    (date(2026, 10, 23), "Provedor de IA configurável; padrão OpenAI (chave já prevista pelo usuário)", "Técnica"),
    (date(2026, 10, 23), "Webhook Evolution → backend, que repassa ao n8n (fluxos atuais continuam)", "Técnica: compatibilidade"),
    (date(2026, 10, 23), "Google via OAuth 'App para computador' (loopback 127.0.0.1:8000) com PKCE", "Técnica: sem domínio público"),
    (date(2026, 10, 23), "'Manhã' = 08:00–12:00; 'Noite' = 19:00–21:00; fins não informados estimados e marcados", "Técnica: editável"),
    (date(2026, 10, 23), "Itens 'quando programados/disponível' não viram eventos fixos", "Regra do comando mestre"),
    (date(2026, 10, 23), "Conflito mentoria × visitas mantido e sinalizado; nada resolvido sem aprovação", "Regra do comando mestre"),
    (date(2026, 10, 23), "ANP — Agenda Oficial só recebe eventos do PDF (chat não cria nele)", "Regra do comando mestre"),
    (date(2026, 10, 23), "Resumo diário padrão às 06:30 (RESUMO_DIARIO_HORA)", "Padrão ajustável"),
    (date(2026, 10, 24), "PDF ANP: texto + imagem por página para IA de visão (gpt-4o) em vez de OCR Tesseract",
     "Técnica: calendários em grade e PDFs escaneados"),
    (date(2026, 10, 24), "Evento com início e sem término no PDF = duração zero no Google", "Não inventar horários"),
    (date(2026, 10, 24), "No 'sim' só entram eventos de confiança alta; demais via validar/ignorar", "Revisão humana"),
    (date(2026, 10, 24), "Repasse ao n8n restrito ao grupo autorizado", "Privacidade (LGPD)"),
    (date(2026, 10, 24), "n8n fora do caminho: o próprio robô registra no banco e na planilha", "Decisão do usuário"),
    (date(2026, 10, 24), "Foco em finanças pessoais: ganho (salário etc.) e gasto com categoria; sem vendas/clientes",
     "Decisão do usuário"),
    (date(2026, 10, 24), "Resumo das 06:30 traz o dia anterior + acumulado do mês", "Decisão do usuário"),
    (date(2026, 10, 24), "Planilha via OAuth do usuário (escopo spreadsheets); conta de serviço excluída",
     "Decisão do usuário"),
    (date(2026, 10, 24), "Cadastro ACMS importado (291 pessoas, 261 cargos); reimportação idempotente", "Decisão do usuário"),
    (date(2026, 10, 24), "Aniversários: proposta diária no grupo; envio a cada pessoa só com 'enviar N' do pastor",
     "Decisão do usuário — primeiro envio a terceiros"),
    (date(2026, 10, 24), "Felicitação sai sem o prefixo 🤖, com pausa de 4–9 s entre envios", "Técnica: parecer mensagem pessoal"),
    (date(2026, 10, 24), "Resumo e aniversários recuperam após suspensão do PC (até 14h, 1x/dia)", "Técnica"),
    (date(2026, 10, 24), "WhatsApp confirmado guardado à parte (wa_destino); ACMS nunca sobrescrito", "Decisão do usuário"),
    (date(2026, 10, 24), "Contato do pastor liga sozinho só com nome único e claro; dúvida = escolha no dia ('usar 2b')",
     "Decisão do usuário"),
    (date(2026, 10, 24), "Resultado: 231/291 com WhatsApp (173 ACMS, 50 outros telefones, 8 contatos); 5 a escolher",
     "Conferência real"),
    (date(2026, 10, 24), "Consultas de membros: IA só monta o pedido com valores exatos do banco; consulta é código, "
     "só leitura", "Técnica: sem nomes ou números inventados"),
    (date(2026, 10, 24), "Comandos em linguagem livre/áudio com ESTADO ATUAL no prompt; envio a terceiros vindo de "
     "frase livre sempre pede confirmação", "Decisão do usuário + segurança (transcrição pode errar nome)"),
    (date(2026, 10, 24), "'Treino' = instruções ensinadas pelo pastor guardadas e enviadas em toda conversa "
     "(sem treinar modelo com dados pessoais)", "Fase 15 do comando mestre"),
    (date(2026, 10, 24), "Temperatura 0 na classificação: mesma frase, mesmo resultado", "Técnica"),
    (date(2026, 10, 24), "4 categorias: itinerário pastoral (igrejas locais), agenda da associação (ANP/secretaria), "
     "calendário de eventos (atividades anuais ANP e distrito), rotina semanal (pessoal)", "Decisão do usuário"),
    (date(2026, 10, 24), "PDF cruzado com todos os calendários: o que já existe não é duplicado; choques avisados; "
     "comparação por palavras próprias (igreja, 'Nomeações') e não por 'culto' genérico", "Técnica"),
    (date(2026, 10, 24), "Calendários em grade: texto com colunas preservadas + regra visita × comissão separadas",
     "Técnica: 23 → 40 eventos corretos no itinerário"),
    (date(2026, 10, 24), "Gravados: itinerário 5 novos (35 já existiam); eventos ANP 32 novos (99 já na secretaria, "
     "13 repetições do PDF tiradas)", "Autorizado pelo pastor"),
    (date(2026, 10, 24), "Datas diferentes entre PDF e secretaria: manter as duas e só avisar", "Decisão do usuário"),
    (date(2026, 10, 24), "Itinerário é a base: rotina pausa sozinha nos períodos fora e o culto ganha a igreja do dia "
     "(refeito 1x/dia e a cada itinerário novo; Google não é alterado)", "Decisão do usuário (AG-008)"),
    (date(2026, 10, 24), "Visita: resumo administrativo à vista; saúde/aconselhamento só cifrado, abre só se pedir",
     "Comando mestre + LGPD"),
    (date(2026, 10, 24), "Visita liga ao cadastro só com nome único ('irmã', 'seu' ignorados); família/ambíguo fica "
     "sem vínculo", "Técnica: não ligar à pessoa errada"),
    (date(2026, 10, 24), "Filtro por igreja só quando a igreja está na mensagem atual", "Técnica: IA puxava da conversa"),
    (date(2026, 10, 24), "Fórmula dos pontos 7Mount descoberta: 1000 × (valor − piso) ÷ (teto − piso); geral = média",
     "Engenharia reversa (docs/indicadores)"),
    (date(2026, 10, 24), "Leitura automática do Outlook da igreja bloqueada (encaminhamento e app exigem a TI); "
     "segue leitura junto com o pastor + lembrete no dia 9 (C1S1) e 16 (BIM)", "Decisão do usuário"),
]

# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------
THIN = Side(style="thin", color="D1D5DB")
BORDA = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
_tab_seq = 0


def aba(wb: Workbook, titulo: str, colunas: list[str], linhas: list[tuple] | None = None,
        larguras: list[int] | None = None, validar: dict[str, list[str]] | None = None):
    """Cria uma aba como Tabela do Excel (filtros + listras), com cabeçalho fixo."""
    global _tab_seq
    ws = wb.create_sheet(titulo[:31])
    ws.append(colunas)
    for linha in linhas or []:
        ws.append(list(linha))
    n = max(ws.max_row, 2)
    if ws.max_row == 1:
        ws.append([""] * len(colunas))
    ref = f"A1:{get_column_letter(len(colunas))}{n}"
    _tab_seq += 1
    t = Table(displayName=f"T{_tab_seq:02d}", ref=ref)
    t.tableStyleInfo = TableStyleInfo(name="TableStyleMedium2", showRowStripes=True)
    ws.add_table(t)
    for c in ws[1]:
        c.font = Font(bold=True, color=BRANCO)
        c.fill = PatternFill("solid", fgColor=AZUL)
        c.alignment = Alignment(vertical="center", wrap_text=True)
    ws.row_dimensions[1].height = 30
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.alignment = Alignment(vertical="top", wrap_text=True)
            c.border = BORDA
    for i, w in enumerate(larguras or [18] * len(colunas), start=1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "A2"
    for col_nome, opcoes in (validar or {}).items():
        idx = colunas.index(col_nome) + 1
        letra = get_column_letter(idx)
        dv = DataValidation(type="list", formula1='"' + ",".join(opcoes) + '"', allow_blank=True)
        ws.add_data_validation(dv)
        dv.add(f"{letra}2:{letra}1000")
    return ws


def colorir_status(ws, letra: str):
    rng = f"{letra}2:{letra}1000"
    for texto, cor in [("Testado", "C6EFCE"), ("Implementado", "DDEBF7"), ("Em andamento", "FFF2CC"),
                       ("Bloqueado", "F8CBAD"), ("Pendente usuário", "FCE4D6")]:
        ws.conditional_formatting.add(rng, CellIsRule(operator="equal", formula=[f'"{texto}"'],
                                                      fill=PatternFill("solid", fgColor=cor)))


# --------------------------------------------------------------------------
def main():
    wb = Workbook()
    dash = wb.active
    dash.title = "Dashboard"

    requisitos = [(r[0], r[1], r[2], r[3], r[4], *ATUALIZACOES[r[0]][:1], r[6], ATUALIZACOES[r[0]][1])
                  if r[0] in ATUALIZACOES else r for r in R]

    # 2. Funcionalidades (precisa existir antes das fórmulas do dashboard)
    f = aba(wb, "Funcionalidades", COLS_REQ, requisitos, [10, 14, 55, 14, 16, 16, 45, 40],
            {"Prioridade": PRIORIDADE, "Status": STATUS})
    colorir_status(f, "F")

    aba(wb, "Agentes de IA", ["ID", "Agente", "Responsabilidade", "Ferramentas", "Exige confirmação", "Status"],
        AGENTES, [9, 22, 50, 24, 22, 16], {"Status": STATUS})
    aba(wb, "Integrações", ["ID", "Integração", "Status", "Credencial", "Observação"], INTEGRACOES, [9, 32, 18, 40, 45])
    aba(wb, "Banco de dados", ["Tabela", "Descrição", "Campos principais", "Requisito"], BANCO, [22, 28, 70, 12])
    aba(wb, "Automações", ["ID", "Automação", "Gatilho", "Horário", "Status", "Última execução", "Resultado"],
        [("AU-001", "Resumo diário", "Agendado", "A definir", "Não iniciado", "", ""),
         ("AU-002", "Resumo semanal", "Agendado", "A definir", "Não iniciado", "", ""),
         ("AU-003", "Mudanças na agenda ANP", "Novo PDF", "", "Não iniciado", "", ""),
         ("AU-004", "Conflitos", "Evento criado/alterado", "", "Não iniciado", "", ""),
         ("AU-005", "Lembrete de visitas", "Agendado", "", "Não iniciado", "", ""),
         ("AU-006", "Classificação de documentos", "Arquivo recebido", "", "Não iniciado", "", ""),
         ("AU-007", "Vencimentos financeiros", "Agendado", "", "Não iniciado", "", ""),
         ("AU-008", "Atualizar indicadores", "Importação", "", "Não iniciado", "", ""),
         ("AU-009", "Relatório mensal", "Agendado", "", "Não iniciado", "", ""),
         ("AU-010", "Acompanhamento de liderança", "Agendado", "", "Não iniciado", "", ""),
         ("N8N-1", "Registro (n8n legado)", "Mensagem no grupo", "", "Pendente usuário", "", "Aguarda credencial Google"),
         ("N8N-2", "Relatório 20h (n8n legado)", "Agendado", "20:00", "Pendente usuário", "", "Aguarda credencial Google")],
        [9, 32, 22, 12, 16, 18, 30], {"Status": STATUS})
    aba(wb, "Comandos WhatsApp", ["Comando exemplo", "Agente", "Ação", "Exige confirmação", "Status"],
        [c + ("Não iniciado",) for c in COMANDOS], [40, 16, 40, 18, 16], {"Status": STATUS})
    aba(wb, "Testes", ["ID", "Requisito", "Cenário", "Esperado", "Obtido", "Data", "Status"],
        [("T-001", "F-001", "docker compose ps", "4 serviços Up", "4 serviços Up", date(2026, 10, 23), "Testado"),
         ("T-002", "F-002", "connectionState", "open", "open", date(2026, 10, 23), "Testado"),
         ("T-003", "TE-001", "pytest (12 cenários: filtro, dedup, loop, áudio, documento, falhas)", "12 passed",
          "12 passed", date(2026, 10, 23), "Testado"),
         ("T-004", "W-001", "Evento 'status' do grupo → backend", "Resposta no grupo + 2 registros",
          "Resposta enviada (ID WhatsApp real) + 2 registros", date(2026, 10, 23), "Testado"),
         ("T-005", "W-001", "Mensagem digitada pelo usuário no grupo", "Resposta do robô",
          "status, 'Bom dia' e áudio respondidos", date(2026, 10, 23), "Testado"),
         ("T-006", "IA-001", "4 perguntas reais com OPENAI_API_KEY", "Intenção correta",
          "4/4: conversa, agenda, pastoral, finanças", date(2026, 10, 23), "Testado"),
         ("T-007", "AG-*", "pytest agenda (19 cenários)", "Todos passam", "19 passed", date(2026, 10, 23), "Testado"),
         ("T-008", "AG-001", "Conectar conta Google real", "Tokens salvos + 7 calendários",
          "Conectado; 7 calendários criados; proposta enviada no grupo", date(2026, 10, 24), "Testado"),
         ("T-010", "SEG-02", "Repasse ao n8n só do grupo autorizado", "Outras conversas não saem do backend",
          "pytest 4 cenários", date(2026, 10, 24), "Testado"),
         ("T-009", "AG-006", "Criar rotina real com 'sim'", "19 eventos recorrentes",
          "19 criados; semana lida do Google com conflito ter/qui sinalizado", date(2026, 10, 24), "Testado"),
         ("T-011", "AG-003", "Evento repetido em 3 calendários", "Aparece uma vez", "pytest", date(2026, 10, 24),
          "Testado"),
         ("T-012", "PDF-*", "pytest ANP (15 cenários, PDF real gerado no teste)", "Todos passam", "15 passed",
          date(2026, 10, 24), "Testado"),
         ("T-013", "PDF-003", "Extração real gpt-4o em PDF de exemplo", "3 eventos corretos sem inventar",
          "3/3 corretos, confiança alta", date(2026, 10, 24), "Testado"),
         ("T-014", "PDF-*", "PDF real da agenda ANP pelo WhatsApp", "Eventos conferidos pelo usuário", "", None,
          "Pendente usuário")],
        [9, 12, 40, 30, 30, 12, 14], {"Status": STATUS})
    aba(wb, "Erros e correções", ["Data", "Erro", "Causa", "Correção", "Status"],
        [(date(2026, 10, 24), "Acentos corrompidos no gerador da planilha", "Get-Content/Set-Content do PowerShell 5 leu UTF-8 como ANSI",
          "Reversão linha a linha; edições só com ferramentas UTF-8", "Resolvido"),
         (date(2026, 10, 24), "Confirmação expirava 3h antes", "Prazo salvo em horário local e lido como UTC",
          "Prazos sempre em UTC (pego pelos testes)", "Resolvido"),
         (date(2026, 10, 23), "Docker não iniciava", "Recursos VirtualMachinePlatform/WSL pendentes de reboot", "shutdown /r aplicou instalação pendente", "Resolvido"),
         (date(2026, 10, 23), "Imagem atendai/evolution-api não encontrada", "Projeto migrou para evoapicloud", "Imagem evoapicloud/evolution-api:v2.3.7", "Resolvido"),
         (date(2026, 10, 23), "Import CLI n8n falhou", "Campo 'active' ausente no JSON", "Import com active=false", "Resolvido")],
        [12, 36, 40, 40, 12])
    aba(wb, "Segurança e LGPD", ["ID", "Controle", "Status"], SEGURANCA, [9, 80, 26])
    aba(wb, "Deploy", ["Ambiente", "Onde", "Status"], DEPLOY, [18, 50, 16])
    c = aba(wb, "Custos", ["Item", "Modelo de cobrança", "Estimativa / observação", "Valor mensal (R$)"],
            [x + (0,) for x in CUSTOS], [26, 26, 50, 18])
    total = c.max_row + 2
    c.cell(total, 3, "Total mensal estimado").font = Font(bold=True)
    c.cell(total, 4, f"=SUM(D2:D{c.max_row})").font = Font(bold=True)
    aba(wb, "Roadmap", ["Etapa", "Escopo", "Status"], ROADMAP, [12, 80, 16], {"Status": STATUS})

    aba(wb, "Igrejas", ["ID", "Nome", "Distrito", "Associação", "União", "Cidade", "Endereço", "Pastor responsável",
                        "Secretaria", "Liderança", "Qtd. membros", "Situação", "Origem do dado"],
        None, [8, 24, 16, 16, 14, 16, 30, 20, 18, 18, 12, 14, 18])
    aba(wb, "Membros", ["ID interno", "ID oficial", "Nome", "Igreja", "Situação", "Batismo", "Nascimento",
                        "Contato autorizado", "Departamento", "Função", "Atualizado em", "Origem"],
        None, [10, 12, 26, 18, 14, 12, 12, 20, 16, 16, 14, 16])
    aba(wb, "Líderes e departamentos", ["Nome", "Igreja", "Departamento", "Cargo", "Início", "Fim",
                                        "Contato autorizado", "Responsabilidades", "Tarefas"],
        None, [24, 18, 18, 18, 12, 12, 20, 30, 30])
    aba(wb, "Agenda da Associação", ["Título", "Início", "Fim", "Horário", "Local", "Departamento",
                                     "Página no PDF", "Versão do PDF", "Confiança", "Status validação"],
        None, [30, 12, 12, 10, 20, 16, 12, 12, 12, 16])
    aba(wb, "Agenda distrital", ["Título", "Data", "Horário", "Igreja/Local", "Responsável", "Status"],
        None, [30, 12, 10, 22, 20, 14])
    rot = aba(wb, "Rotina semanal", ["Dia", "Início", "Fim", "Atividade", "Calendário", "Observação"],
              ROTINA, [12, 12, 10, 52, 26, 36])
    rot.conditional_formatting.add("F2:F200", CellIsRule(operator="beginsWith", formula=['"CONFLITO"'],
                                                         fill=PatternFill("solid", fgColor="F8CBAD")))
    aba(wb, "Visitas pastorais", ["Data", "Igreja", "Pessoa/família", "Motivo (administrativo)", "Responsável", "Status"],
        None, [12, 18, 24, 30, 18, 14])
    aba(wb, "Estudos bíblicos", ["Interessado", "Igreja", "Série", "Lição atual", "Início", "Instrutor", "Status"],
        None, [24, 18, 20, 12, 12, 18, 14])
    aba(wb, "Indicadores ministeriais", ["Indicador", "Igreja", "Período", "Valor", "Tipo de dado", "Fonte", "Metodologia"],
        None, [26, 18, 12, 10, 16, 20, 40], {"Tipo de dado": ["Oficial", "Atualização local", "Pendente", "Projeção"]})
    aba(wb, "Metas e resultados", ["Meta", "Igreja/Distrito", "Período", "Meta", "Realizado", "% atingido"],
        [("", "", "", 0, 0, "=IFERROR(E2/D2,0)")], [30, 20, 12, 10, 10, 12])
    aba(wb, "Sincronizações", ["Data", "Origem", "Destino", "Itens", "Novos", "Alterados", "Erros", "Status"],
        None, [16, 18, 18, 8, 8, 10, 8, 14])
    aba(wb, "Fontes oficiais", ["Fonte", "Origem", "Classificação", "Situação"], FONTES, [36, 36, 16, 30])
    aba(wb, "Histórico de alterações", ["Data", "Decisão / alteração", "Motivo"], DECISOES, [12, 70, 46])
    aba(wb, "Conflitos de agenda", ["Dia", "Compromisso A", "Compromisso B", "Sobreposição", "Sugestão", "Decisão do usuário"],
        [("Terça", "Visitas 18:00–20:00", "Mentoria 19:30–20:30", "19:30–20:00", "A definir com o usuário", "Pendente"),
         ("Quinta", "Visitas 18:00–20:00", "Mentoria 19:30–20:30", "19:30–20:00", "A definir com o usuário", "Pendente")],
        [12, 26, 26, 14, 30, 18])
    aba(wb, "Permissões institucionais", ["Recurso", "Leitura", "Escrita", "Requer confirmação", "Observação"],
        [("Google Calendar pessoal", "Sim", "Sim", "Sim", "Após OAuth"),
         ("Agenda oficial ANP (PDF)", "Sim", "Não", "—", "Documento oficial nunca é alterado"),
         ("Sistemas oficiais (ACMS etc.)", "Exportação", "Não", "—", "Sem escrita em sistemas oficiais"),
         ("Mensagens a terceiros", "—", "Não", "Sim", "Desabilitado por padrão")],
        [32, 12, 12, 18, 40])
    aba(wb, "Treinamento do robô", ["Passo", "Etapa", "Status", "Observação"],
        [t + ("Não iniciado", "") for t in TREINAMENTO], [8, 40, 16, 40], {"Status": STATUS})
    aba(wb, "Validação de dados reais", ["Conjunto", "Registros", "Validados", "Divergências", "Data", "Responsável"],
        None, [26, 12, 12, 14, 12, 18])

    # ---------------- Dashboard ----------------
    dash["A1"] = "ROBÔ IA — ASSESSOR PESSOAL, PROFISSIONAL E PASTORAL"
    dash["A1"].font = Font(bold=True, size=16, color=AZUL)
    dash["A2"] = f"Planilha-mestre gerada em {date.today():%d/%m/%Y} por tools/gerar_master_plan.py"
    dash["A2"].font = Font(italic=True, color=CINZA)
    dash["A4"], dash["B4"], dash["C4"] = "Status", "Requisitos", "%"
    for cel in (dash["A4"], dash["B4"], dash["C4"]):
        cel.font = Font(bold=True, color=BRANCO)
        cel.fill = PatternFill("solid", fgColor=AZUL)
    linha = 5
    for s in STATUS:
        dash.cell(linha, 1, s)
        dash.cell(linha, 2, f'=COUNTIF(Funcionalidades!F:F,A{linha})')
        dash.cell(linha, 3, f"=IFERROR(B{linha}/$B${5 + len(STATUS)},0)").number_format = "0%"
        linha += 1
    dash.cell(linha, 1, "Total").font = Font(bold=True)
    dash.cell(linha, 2, f"=SUM(B5:B{linha - 1})").font = Font(bold=True)

    dash["E4"], dash["F4"], dash["G4"] = "Módulo", "Total", "Concluídos (Testado)"
    for cel in (dash["E4"], dash["F4"], dash["G4"]):
        cel.font = Font(bold=True, color=BRANCO)
        cel.fill = PatternFill("solid", fgColor=AZUL)
    modulos = list(dict.fromkeys(r[1] for r in R))
    for i, m in enumerate(modulos, start=5):
        dash.cell(i, 5, m)
        dash.cell(i, 6, f'=COUNTIF(Funcionalidades!B:B,E{i})')
        dash.cell(i, 7, f'=COUNTIFS(Funcionalidades!B:B,E{i},Funcionalidades!F:F,"Testado")')

    base = 6 + len(modulos)
    dash.cell(base, 5, "Prioridade").font = Font(bold=True, color=BRANCO)
    dash.cell(base, 5).fill = PatternFill("solid", fgColor=AZUL)
    dash.cell(base, 6, "Abertos").font = Font(bold=True, color=BRANCO)
    dash.cell(base, 6).fill = PatternFill("solid", fgColor=AZUL)
    for j, p in enumerate(PRIORIDADE, start=base + 1):
        dash.cell(j, 5, p)
        dash.cell(j, 6, f'=COUNTIFS(Funcionalidades!D:D,E{j},Funcionalidades!F:F,"<>Testado")')

    for col, w in zip("ABCDEFG", [22, 12, 8, 3, 18, 10, 20]):
        dash.column_dimensions[col].width = w
    for row in dash.iter_rows(min_row=5, max_row=base + len(PRIORIDADE)):
        for cel in row:
            if cel.value is not None:
                cel.border = BORDA

    wb.save(SAIDA)
    print(f"OK: {SAIDA} ({len(wb.sheetnames)} abas, {len(R)} requisitos)")


if __name__ == "__main__":
    main()
