"""Gera ROBO_IA_MASTER_PLAN.xlsx â€” centro de controle do desenvolvimento.

Uso:  python tools/gerar_master_plan.py
A planilha Ã© sempre regerada a partir deste arquivo; edite aqui, nÃ£o no Excel,
o que for estrutura (abas, colunas, requisitos). Status e resultados de teste
podem ser atualizados direto na planilha entre uma geraÃ§Ã£o e outra.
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

SAIDA = Path(__file__).resolve().parent.parent / "ROBO_IA_MASTER_PLAN.xlsx"

AZUL = "1F2A44"
AZUL_CLARO = "E8EDF5"
CINZA = "6B7280"
BRANCO = "FFFFFF"

STATUS = ["NÃ£o iniciado", "Em andamento", "Implementado", "Testado", "Bloqueado", "Pendente usuÃ¡rio"]
PRIORIDADE = ["P0 - CrÃ­tica", "P1 - Alta", "P2 - MÃ©dia", "P3 - Baixa"]

COLS_REQ = ["ID", "MÃ³dulo", "DescriÃ§Ã£o", "Prioridade", "DependÃªncias", "Status",
            "CritÃ©rios de aceite", "Resultado dos testes"]

# --------------------------------------------------------------------------
# Requisitos (aba Funcionalidades). Status reflete o estado real do projeto.
# --------------------------------------------------------------------------
R = [
    # FundaÃ§Ã£o
    ("F-001", "FundaÃ§Ã£o", "Infra Docker: Postgres, Redis, Evolution API e n8n rodando localmente", "P0 - CrÃ­tica", "", "Testado",
     "docker compose ps mostra os 4 serviÃ§os Up; Postgres healthy", "OK 23/10/2026 â€” 4 serviÃ§os Up, Evolution e n8n respondendo HTTP 200"),
    ("F-002", "FundaÃ§Ã£o", "WhatsApp conectado via Evolution (instÃ¢ncia meu-assessor)", "P0 - CrÃ­tica", "F-001", "Testado",
     "connectionState = open", "OK 23/10/2026 â€” estado open"),
    ("F-003", "FundaÃ§Ã£o", "Grupo 'Meu Assessor' identificado como canal privado do robÃ´", "P0 - CrÃ­tica", "F-002", "Testado",
     "ID do grupo registrado na configuraÃ§Ã£o", "OK â€” 120363432173387685@g.us"),
    ("F-004", "FundaÃ§Ã£o", "RepositÃ³rio Git + .gitignore protegendo segredos", "P0 - CrÃ­tica", "", "Implementado",
     ".env e chaves fora do Git", ""),
    ("F-005", "FundaÃ§Ã£o", "Backend FastAPI (serviÃ§o app) no docker compose", "P0 - CrÃ­tica", "F-001", "Em andamento",
     "GET /health retorna ok com banco e Redis acessÃ­veis", ""),
    ("F-006", "FundaÃ§Ã£o", "Banco relacional com migraÃ§Ãµes Alembic", "P0 - CrÃ­tica", "F-005", "Em andamento",
     "alembic upgrade head cria todas as tabelas sem erro", ""),
    ("F-007", "FundaÃ§Ã£o", "ConfiguraÃ§Ã£o por variÃ¡veis de ambiente (.env)", "P0 - CrÃ­tica", "F-005", "Em andamento",
     "Nenhum segredo no cÃ³digo-fonte", ""),
    ("F-008", "FundaÃ§Ã£o", "Logs estruturados de execuÃ§Ã£o e auditoria", "P1 - Alta", "F-005", "NÃ£o iniciado",
     "Toda aÃ§Ã£o de agente gera registro com data, agente, entrada, saÃ­da", ""),
    # WhatsApp
    ("W-001", "WhatsApp", "Receber webhook messages.upsert da Evolution", "P0 - CrÃ­tica", "F-005", "Em andamento",
     "Mensagem enviada no grupo chega ao backend e Ã© salva", ""),
    ("W-002", "WhatsApp", "Filtrar somente o grupo autorizado", "P0 - CrÃ­tica", "W-001", "Em andamento",
     "Mensagens de outras conversas sÃ£o ignoradas e nÃ£o sÃ£o armazenadas", ""),
    ("W-003", "WhatsApp", "DeduplicaÃ§Ã£o por ID da mensagem", "P0 - CrÃ­tica", "W-001", "Em andamento",
     "Webhook repetido nÃ£o gera aÃ§Ã£o duplicada", ""),
    ("W-004", "WhatsApp", "Evitar loop com mensagens do prÃ³prio robÃ´", "P0 - CrÃ­tica", "W-001", "Em andamento",
     "Respostas do robÃ´ nÃ£o disparam nova execuÃ§Ã£o", ""),
    ("W-005", "WhatsApp", "TranscriÃ§Ã£o de Ã¡udio (Whisper)", "P1 - Alta", "W-001", "NÃ£o iniciado",
     "Ãudio de 30s em portuguÃªs transcrito e respondido", ""),
    ("W-006", "WhatsApp", "Recebimento de PDFs e planilhas", "P1 - Alta", "W-001", "NÃ£o iniciado",
     "Arquivo enviado no grupo Ã© salvo e classificado", ""),
    ("W-007", "WhatsApp", "HistÃ³rico de conversas", "P1 - Alta", "F-006", "Em andamento",
     "Mensagens recebidas e enviadas persistidas", ""),
    ("W-008", "WhatsApp", "Adaptador de canal (troca futura para API oficial da Meta)", "P2 - MÃ©dia", "W-001", "Em andamento",
     "Interface Ãºnica de envio/recebimento; Evolution Ã© uma implementaÃ§Ã£o", ""),
    ("W-009", "WhatsApp", "Encaminhar webhook ao n8n (compatibilidade com fluxos existentes)", "P2 - MÃ©dia", "W-001", "Em andamento",
     "Fluxos n8n continuam recebendo eventos", ""),
    # IA
    ("IA-001", "IA", "Agente Coordenador: identificar intenÃ§Ã£o e rotear", "P0 - CrÃ­tica", "W-001", "Em andamento",
     "Comandos de exemplo roteados para o agente correto", ""),
    ("IA-002", "IA", "Provedor de IA configurÃ¡vel (OpenAI / Anthropic)", "P1 - Alta", "IA-001", "Em andamento",
     "Troca de provedor sÃ³ por variÃ¡vel de ambiente", ""),
    ("IA-003", "IA", "Ferramentas controladas por agente + confirmaÃ§Ã£o para aÃ§Ãµes sensÃ­veis", "P0 - CrÃ­tica", "IA-001", "NÃ£o iniciado",
     "Criar/editar/cancelar evento exige confirmaÃ§Ã£o explÃ­cita", ""),
    ("IA-004", "IA", "MemÃ³ria de preferÃªncias e instruÃ§Ãµes autorizadas", "P2 - MÃ©dia", "IA-001", "NÃ£o iniciado",
     "PreferÃªncia ensinada Ã© aplicada em comandos seguintes", ""),
    # Agenda
    ("AG-001", "Agenda", "OAuth 2.0 Google Calendar com escopo mÃ­nimo", "P1 - Alta", "F-005", "NÃ£o iniciado",
     "Token salvo criptografado; renovaÃ§Ã£o automÃ¡tica", ""),
    ("AG-002", "Agenda", "Criar calendÃ¡rios: ANP, Rotina, Distritais, Visitas, Estudos, ReuniÃµes, Pessoal", "P1 - Alta", "AG-001", "NÃ£o iniciado",
     "7 calendÃ¡rios existentes apÃ³s setup, sem duplicar em reexecuÃ§Ã£o", ""),
    ("AG-003", "Agenda", "Consultar compromissos (hoje, amanhÃ£, semana)", "P1 - Alta", "AG-001", "NÃ£o iniciado",
     "'Quais compromissos tenho amanhÃ£?' lista eventos reais", ""),
    ("AG-004", "Agenda", "Criar/editar/cancelar eventos com confirmaÃ§Ã£o", "P1 - Alta", "AG-001, IA-003", "NÃ£o iniciado",
     "Evento criado sÃ³ apÃ³s 'sim'", ""),
    ("AG-005", "Agenda", "DetecÃ§Ã£o de conflitos", "P1 - Alta", "AG-003", "NÃ£o iniciado",
     "SobreposiÃ§Ã£o detectada e reportada sem resolver sozinho", ""),
    ("AG-006", "Agenda", "Rotina semanal pastoral recorrente e editÃ¡vel", "P1 - Alta", "AG-002", "NÃ£o iniciado",
     "Rotina da aba 'Rotina semanal' refletida no calendÃ¡rio", ""),
    ("AG-007", "Agenda", "Conflito mentoria x visitas (ter/qui) sinalizado", "P1 - Alta", "AG-006", "NÃ£o iniciado",
     "Alerta gerado; nenhuma alteraÃ§Ã£o sem aprovaÃ§Ã£o", ""),
    ("AG-008", "Agenda", "ExceÃ§Ãµes: fÃ©rias, viagens, feriados, eventos oficiais", "P2 - MÃ©dia", "AG-006", "NÃ£o iniciado",
     "ExceÃ§Ã£o suspende rotina no perÃ­odo", ""),
    # PDF ANP
    ("PDF-001", "Agenda ANP", "Receber PDF da agenda ANP pelo WhatsApp", "P1 - Alta", "W-006", "NÃ£o iniciado",
     "PDF salvo com hash e versÃ£o", ""),
    ("PDF-002", "Agenda ANP", "Extrair texto e tabelas; OCR quando necessÃ¡rio", "P1 - Alta", "PDF-001", "NÃ£o iniciado",
     "Texto extraÃ­do de PDF real com pÃ¡gina de origem", ""),
    ("PDF-003", "Agenda ANP", "Interpretar eventos (datas, horÃ¡rios, locais, departamentos, multi-dia)", "P1 - Alta", "PDF-002", "NÃ£o iniciado",
     "Eventos estruturados; campos ausentes marcados como incertos, nunca inventados", ""),
    ("PDF-004", "Agenda ANP", "Comparar versÃµes: novos e modificados (ausÃªncia â‰  cancelamento)", "P1 - Alta", "PDF-003", "NÃ£o iniciado",
     "RelatÃ³rio de diferenÃ§as entre duas versÃµes", ""),
    ("PDF-005", "Agenda ANP", "RevisÃ£o humana de itens ambÃ­guos antes de sincronizar", "P1 - Alta", "PDF-003", "NÃ£o iniciado",
     "Somente eventos validados vÃ£o ao calendÃ¡rio", ""),
    ("PDF-006", "Agenda ANP", "Sincronizar eventos validados com 'ANP â€” Agenda Oficial'", "P1 - Alta", "PDF-005, AG-002", "NÃ£o iniciado",
     "Sem duplicidade em reimportaÃ§Ã£o", ""),
    # AutomaÃ§Ãµes
    ("AU-001", "AutomaÃ§Ãµes", "Resumo diÃ¡rio no WhatsApp", "P1 - Alta", "AG-003", "NÃ£o iniciado",
     "Mensagem no horÃ¡rio configurado com agenda do dia", ""),
    ("AU-002", "AutomaÃ§Ãµes", "Resumo semanal", "P2 - MÃ©dia", "AG-003", "NÃ£o iniciado", "", ""),
    ("AU-003", "AutomaÃ§Ãµes", "Alerta de mudanÃ§as na agenda ANP", "P2 - MÃ©dia", "PDF-004", "NÃ£o iniciado", "", ""),
    ("AU-004", "AutomaÃ§Ãµes", "Alerta de conflitos", "P2 - MÃ©dia", "AG-005", "NÃ£o iniciado", "", ""),
    ("AU-005", "AutomaÃ§Ãµes", "Agendador persistente com filas, retentativas e logs", "P1 - Alta", "F-005", "NÃ£o iniciado",
     "Tarefa falha Ã© reexecutada; nada duplica", ""),
    # Pastoral
    ("PA-001", "Pastoral", "Modelo hierÃ¡rquico DivisÃ£oâ†’UniÃ£oâ†’AssociaÃ§Ã£oâ†’Distritoâ†’Igrejaâ†’Membro", "P1 - Alta", "F-006", "Em andamento",
     "Tabelas e relaÃ§Ãµes criadas", ""),
    ("PA-002", "Pastoral", "ImportaÃ§Ã£o Excel/CSV/Google Sheets com mapeamento de colunas", "P1 - Alta", "PA-001", "NÃ£o iniciado", "", ""),
    ("PA-003", "Pastoral", "DetecÃ§Ã£o de duplicidades e histÃ³rico de alteraÃ§Ãµes", "P1 - Alta", "PA-002", "NÃ£o iniciado", "", ""),
    ("PA-004", "Pastoral", "Visitas pastorais e estudos bÃ­blicos", "P1 - Alta", "PA-001", "NÃ£o iniciado", "", ""),
    ("PA-005", "Pastoral", "Ãrea restrita para dados confidenciais (aconselhamento)", "P0 - CrÃ­tica", "PA-001", "NÃ£o iniciado",
     "Acesso separado, criptografado e auditado", ""),
    # Indicadores
    ("IN-001", "Indicadores", "Indicadores ministeriais com separaÃ§Ã£o oficial/local/pendente/projeÃ§Ã£o", "P2 - MÃ©dia", "PA-002", "NÃ£o iniciado", "", ""),
    ("IN-002", "Indicadores", "RelatÃ³rios PDF/Excel", "P2 - MÃ©dia", "IN-001", "NÃ£o iniciado", "", ""),
    # FinanÃ§as / Documentos
    ("FI-001", "FinanÃ§as", "Receitas, despesas, categorias, contas a pagar/receber", "P2 - MÃ©dia", "F-006", "NÃ£o iniciado", "", ""),
    ("FI-002", "FinanÃ§as", "Alertas de vencimento", "P2 - MÃ©dia", "FI-001, AU-005", "NÃ£o iniciado", "", ""),
    ("FI-003", "FinanÃ§as", "Nunca executar pagamentos/transferÃªncias automaticamente", "P0 - CrÃ­tica", "", "Implementado",
     "Nenhuma ferramenta de pagamento existe no sistema", "Garantido por desenho"),
    ("DO-001", "Documentos", "Armazenar, classificar e pesquisar documentos recebidos", "P2 - MÃ©dia", "W-006", "NÃ£o iniciado", "", ""),
    # Painel
    ("PW-001", "Painel web", "Painel responsivo (azul-marinho/branco/cinza) com login", "P2 - MÃ©dia", "F-005", "NÃ£o iniciado", "", ""),
    # SeguranÃ§a
    ("SE-001", "SeguranÃ§a", "AutenticaÃ§Ã£o e permissÃµes no painel", "P1 - Alta", "PW-001", "NÃ£o iniciado", "", ""),
    ("SE-002", "SeguranÃ§a", "Criptografia de tokens OAuth e dados sensÃ­veis", "P0 - CrÃ­tica", "F-006", "NÃ£o iniciado", "", ""),
    ("SE-003", "SeguranÃ§a", "Backup automÃ¡tico do banco", "P1 - Alta", "F-006", "NÃ£o iniciado", "", ""),
    # Testes
    ("TE-001", "Testes", "SuÃ­te Pytest rodando no container", "P0 - CrÃ­tica", "F-005", "Em andamento",
     "pytest verde", ""),
]

# Estado real apÃ³s cada etapa (sobrepÃµe o status da lista R).
ATUALIZACOES = {
    "F-005": ("Testado", "OK 23/10 â€” GET /health = ok; container app no compose"),
    "F-006": ("Testado", "OK 23/10 â€” migraÃ§Ã£o f3ce2f9629fc criou 8 tabelas no banco assessor"),
    "F-007": ("Implementado", "Segredos lidos do .env; nenhum no cÃ³digo"),
    "W-001": ("Testado", "OK 23/10 â€” e2e: webhook â†’ backend â†’ resposta real no grupo"),
    "W-002": ("Testado", "pytest test_ignora_outras_conversas_sem_armazenar"),
    "W-003": ("Testado", "pytest test_webhook_repetido_nao_duplica"),
    "W-004": ("Testado", "pytest test_eco_da_resposta_do_robo_nao_gera_loop"),
    "W-005": ("Testado", "OK 23/10 â€” Ã¡udio real transcrito e respondido no grupo"),
    "IA-003": ("Testado", "pytest: sim cria, nÃ£o cancela, expira em 30 min, segundo 'sim' nÃ£o duplica"),
    "AG-001": ("Testado", "OK 24/10 â€” conta real conectada; tokens cifrados"),
    "AG-002": ("Testado", "OK 24/10 â€” 7 calendÃ¡rios criados no Google; pytest garante nÃ£o duplicar"),
    "W-009": ("Testado", "Repasse restrito ao grupo autorizado (corrigido 24/10, pytest)"),
    "AG-003": ("Implementado", "pytest: consulta por perÃ­odo, ignora calendÃ¡rios de terceiros"),
    "AG-004": ("Implementado", "Criar com confirmaÃ§Ã£o (pytest). Editar/cancelar: prÃ³xima iteraÃ§Ã£o"),
    "AG-005": ("Testado", "pytest: sobreposiÃ§Ã£o detectada; dia inteiro/livre nÃ£o contam; nada Ã© resolvido sozinho"),
    "AG-006": ("Testado", "OK 24/10 â€” 19 eventos recorrentes criados no Google apÃ³s 'sim'; 3 condicionais nÃ£o fixados"),
    "AG-007": ("Testado", "Conflito ter/qui sinalizado na proposta e nas consultas; mantido sem alteraÃ§Ã£o"),
    "AU-001": ("Implementado", "APScheduler 06:30 (RESUMO_DIARIO_HORA); comando 'resumo' testado"),
    "SE-002": ("Testado", "Tokens OAuth cifrados com Fernet (pytest)"),
    "W-007": ("Testado", "Entrada e saÃ­da gravadas na tabela mensagem (e2e)"),
    "W-008": ("Implementado", "Interface Canal + EvolutionCanal"),
    "IA-001": ("Implementado", "pytest roteamento + mÃ³dulos nÃ£o construÃ­dos nÃ£o inventam dados; real aguarda chave"),
    "IA-002": ("Em andamento", "OpenAI implementado; Anthropic previsto"),
    "PA-001": ("Implementado", "Tabelas org_unidade, igreja, membro, lider"),
    "TE-001": ("Testado", "37 testes passando no container"),
}

AGENTES = [
    ("AGT-01", "Coordenador Geral", "Recebe comandos, identifica intenÃ§Ã£o, distribui e acompanha", "Todas (roteamento)", "NÃ£o", "Em andamento"),
    ("AGT-02", "Agenda Inteligente", "Compromissos, recorrÃªncias, conflitos, lembretes", "Google Calendar", "Criar/editar/cancelar", "NÃ£o iniciado"),
    ("AGT-03", "FinanÃ§as", "Receitas, despesas, boletos, relatÃ³rios", "Banco local, Sheets", "Registrar lanÃ§amentos", "NÃ£o iniciado"),
    ("AGT-04", "Documentos", "Recebe, classifica, armazena e pesquisa arquivos", "Armazenamento, Drive", "Excluir", "NÃ£o iniciado"),
    ("AGT-05", "Tarefas e Projetos", "Atividades, prazos, checklists", "Banco local", "NÃ£o", "NÃ£o iniciado"),
    ("AGT-06", "Pesquisa", "Pesquisa com fontes", "Web (controlada)", "NÃ£o", "NÃ£o iniciado"),
    ("AGT-07", "ComunicaÃ§Ã£o", "Mensagens autorizadas, e-mails, notificaÃ§Ãµes", "WhatsApp, Gmail", "Enviar a terceiros", "NÃ£o iniciado"),
    ("AGT-08", "Indicadores", "Consolida dados e gera dashboards", "Banco local", "NÃ£o", "NÃ£o iniciado"),
    ("AGT-09", "GestÃ£o Fiscal", "Documentos fiscais e vencimentos", "Banco local", "IntegraÃ§Ãµes fiscais", "NÃ£o iniciado"),
    ("AGT-10", "GestÃ£o Pastoral", "Igrejas, membros, visitas, estudos", "Banco local", "Alterar cadastros", "NÃ£o iniciado"),
    ("AGT-11", "GestÃ£o Institucional", "CalendÃ¡rio ANP, programaÃ§Ãµes oficiais", "PDF, Google Calendar", "Sincronizar agenda", "NÃ£o iniciado"),
]

INTEGRACOES = [
    ("INT-01", "Evolution API (WhatsApp)", "Ativa", "API key (.env)", "Uso pessoal; trocar por API oficial ao virar produto"),
    ("INT-02", "OpenAI (GPT + Whisper)", "Pendente usuÃ¡rio", "OPENAI_API_KEY no .env", "NecessÃ¡ria para IA e transcriÃ§Ã£o"),
    ("INT-03", "Anthropic (Claude)", "Opcional", "ANTHROPIC_API_KEY no .env", "Provedor alternativo"),
    ("INT-04", "Google Sheets", "Em configuraÃ§Ã£o", "Conta de serviÃ§o n8n-704@meu-assessor-512601", "Planilha Meu Assessor"),
    ("INT-05", "Google Calendar", "NÃ£o iniciado", "OAuth 2.0 (usuÃ¡rio)", "Escopo calendar"),
    ("INT-06", "Google Drive", "NÃ£o iniciado", "OAuth 2.0 (usuÃ¡rio)", "Escopo drive.file"),
    ("INT-07", "Gmail", "NÃ£o iniciado", "OAuth 2.0 (usuÃ¡rio)", "Somente se autorizado"),
    ("INT-08", "n8n", "Ativa", "Conta local", "Fluxos Registro e RelatÃ³rio 20h"),
    ("INT-09", "WhatsApp Business Platform (Meta)", "Futuro", "App Meta + nÃºmero dedicado", "Para versÃ£o Pastor One"),
]

BANCO = [
    ("org_unidade", "Hierarquia DivisÃ£o/UniÃ£o/AssociaÃ§Ã£o/Distrito", "id, tipo, nome, pai_id", "PA-001"),
    ("igreja", "Igrejas", "id, nome, distrito_id, cidade, endereÃ§o, pastor, situaÃ§Ã£o", "PA-001"),
    ("membro", "Membros", "id, igreja_id, nome, situaÃ§Ã£o, batismo, nascimento, contato, origem", "PA-001"),
    ("lider", "LÃ­deres e departamentos", "id, membro_id, igreja_id, departamento, cargo, perÃ­odo", "PA-001"),
    ("mensagem", "HistÃ³rico WhatsApp", "id, wa_id (Ãºnico), direÃ§Ã£o, texto, tipo, criado_em", "W-007"),
    ("execucao_agente", "Log de execuÃ§Ãµes", "id, agente, intenÃ§Ã£o, entrada, saÃ­da, status, erro", "F-008"),
    ("confirmacao_pendente", "AÃ§Ãµes aguardando 'sim'", "id, aÃ§Ã£o, payload, expira_em, status", "IA-003"),
    ("preferencia", "MemÃ³ria de preferÃªncias", "id, chave, valor, origem, criado_em", "IA-004"),
    ("documento", "Arquivos recebidos", "id, nome, tipo, hash, caminho, origem", "DO-001"),
    ("agenda_fonte", "VersÃµes do PDF ANP", "id, documento_id, versÃ£o, hash, processado_em", "PDF-001"),
    ("evento_extraido", "Eventos extraÃ­dos do PDF", "id, fonte_id, tÃ­tulo, inÃ­cio, fim, local, depto, pÃ¡gina, confianÃ§a, status", "PDF-003"),
    ("visita", "Visitas pastorais", "id, igreja_id, membro_id, data, status, observaÃ§Ã£o administrativa", "PA-004"),
    ("estudo_biblico", "Estudos bÃ­blicos", "id, interessado, igreja_id, sÃ©rie, liÃ§Ã£o, status", "PA-004"),
    ("lancamento", "FinanÃ§as", "id, tipo, categoria, valor, vencimento, pago_em", "FI-001"),
]

COMANDOS = [
    ("Organize minha semana.", "Agenda", "Lista compromissos e sugere organizaÃ§Ã£o", "NÃ£o"),
    ("Quais compromissos tenho amanhÃ£?", "Agenda", "Consulta Google Calendar", "NÃ£o"),
    ("Confira a agenda da AssociaÃ§Ã£o.", "Institucional", "Eventos ANP do perÃ­odo", "NÃ£o"),
    ("Cadastre uma visita pastoral.", "Pastoral", "Cria registro de visita", "Sim"),
    ("Mostre os membros da igreja Central.", "Pastoral", "Lista membros (dados autorizados)", "NÃ£o"),
    ("Prepare o relatÃ³rio mensal.", "Indicadores", "Gera relatÃ³rio com fontes", "NÃ£o"),
    ("Quais contas vencem esta semana?", "FinanÃ§as", "Lista vencimentos", "NÃ£o"),
    ("Procure o documento que enviei ontem.", "Documentos", "Busca por data/conteÃºdo", "NÃ£o"),
    ("Crie uma reuniÃ£o para quinta-feira.", "Agenda", "Cria evento", "Sim"),
    ("Atualize os indicadores da igreja.", "Indicadores", "Recalcula a partir de importaÃ§Ãµes", "NÃ£o"),
]

ROTINA = [
    ("Segunda", "Dia todo", "", "Folga â€” cuidado fÃ­sico, mental, espiritual e familiar", "Rotina Pastoral Semanal", ""),
    ("TerÃ§a", "ManhÃ£", "", "Indicadores, ACMS, Power BI e 7mont", "Rotina Pastoral Semanal", ""),
    ("TerÃ§a", "17:00", "18:00", "RefeiÃ§Ã£o e famÃ­lia", "Agenda Pessoal e Familiar", ""),
    ("TerÃ§a", "18:00", "20:00", "Visitas e estudos bÃ­blicos", "Visitas Pastorais", "CONFLITO com mentoria 19:30â€“20:30"),
    ("TerÃ§a", "19:30", "20:30", "Mentoria de lÃ­deres", "ReuniÃµes e ComissÃµes", "CONFLITO com visitas 18:00â€“20:00"),
    ("Quarta", "ManhÃ£", "", "Atividades administrativas e indicadores", "Rotina Pastoral Semanal", ""),
    ("Quarta", "19:00", "21:00", "Culto", "Rotina Pastoral Semanal", "Evitar reuniÃµes simultÃ¢neas"),
    ("Quinta", "ManhÃ£", "", "Indicadores e atividades administrativas", "Rotina Pastoral Semanal", ""),
    ("Quinta", "14:00", "17:00", "Agendamento de visitas", "Visitas Pastorais", ""),
    ("Quinta", "17:00", "18:00", "RefeiÃ§Ã£o e famÃ­lia", "Agenda Pessoal e Familiar", ""),
    ("Quinta", "18:00", "20:00", "Visitas e estudos bÃ­blicos", "Visitas Pastorais", "CONFLITO com mentoria 19:30â€“20:30"),
    ("Quinta", "19:30", "20:30", "Mentoria de lÃ­deres", "ReuniÃµes e ComissÃµes", "CONFLITO com visitas 18:00â€“20:00"),
    ("Sexta", "17:00", "", "PreparaÃ§Ã£o", "Rotina Pastoral Semanal", ""),
    ("Sexta", "18:00", "19:00", "Culto familiar e pÃ´r do sol", "Agenda Pessoal e Familiar", ""),
    ("Sexta", "ApÃ³s 19:00", "", "Pequenos grupos ou reuniÃ£o de jovens (quando programados)", "Rotina Pastoral Semanal", "Condicional"),
    ("SÃ¡bado", "09:00", "", "Escola Sabatina", "Rotina Pastoral Semanal", ""),
    ("SÃ¡bado", "10:15", "", "Culto", "Rotina Pastoral Semanal", ""),
    ("SÃ¡bado", "ApÃ³s almoÃ§o", "", "ComissÃµes e treinamentos conforme programaÃ§Ã£o", "ReuniÃµes e ComissÃµes", "Condicional"),
    ("SÃ¡bado", "14:00", "16:00", "ReforÃ§o de visitas (quando disponÃ­vel)", "Visitas Pastorais", "Condicional"),
    ("SÃ¡bado", "Noite", "", "Atividades familiares e confraternizaÃ§Ã£o", "Agenda Pessoal e Familiar", ""),
    ("Domingo", "09:00", "11:00", "Desbravadores", "Rotina Pastoral Semanal", ""),
    ("Domingo", "19:30", "21:00", "Culto", "Rotina Pastoral Semanal", ""),
]

SEGURANCA = [
    ("SEG-01", "Segredos somente em .env, fora do Git", "Implementado"),
    ("SEG-02", "RobÃ´ sÃ³ lÃª o grupo autorizado; demais conversas sÃ£o descartadas sem armazenar", "Em andamento"),
    ("SEG-03", "Nenhuma mensagem a terceiros sem autorizaÃ§Ã£o explÃ­cita", "Implementado (por desenho)"),
    ("SEG-04", "Nenhum pagamento/transferÃªncia automÃ¡tico", "Implementado (por desenho)"),
    ("SEG-05", "Dados de aconselhamento em Ã¡rea separada e restrita", "NÃ£o iniciado"),
    ("SEG-06", "NÃ£o usar dados sensÃ­veis para classificar membros", "Implementado (por desenho)"),
    ("SEG-07", "Sem treinamento de modelo com dados pessoais", "Implementado (por desenho)"),
    ("SEG-08", "Tokens OAuth criptografados em repouso", "NÃ£o iniciado"),
    ("SEG-09", "Backup diÃ¡rio do Postgres", "NÃ£o iniciado"),
    ("SEG-10", "Registro de base legal (LGPD) por tipo de dado", "NÃ£o iniciado"),
]

DEPLOY = [
    ("Desenvolvimento", "PC local (Docker Desktop)", "Ativo"),
    ("HomologaÃ§Ã£o", "A definir (VPS ou Railway)", "NÃ£o iniciado"),
    ("ProduÃ§Ã£o", "A definir â€” somente com aprovaÃ§Ã£o do usuÃ¡rio", "NÃ£o iniciado"),
]

CUSTOS = [
    ("OpenAI GPT-4o-mini", "Por uso", "~R$ 5â€“30/mÃªs em uso pessoal (estimativa, depende do volume)"),
    ("OpenAI Whisper", "US$ 0,006/min de Ã¡udio", "Depende do volume de Ã¡udios"),
    ("Evolution API", "GrÃ¡tis (auto-hospedado)", "Roda no PC"),
    ("n8n", "GrÃ¡tis (auto-hospedado)", "Roda no PC"),
    ("Google APIs", "GrÃ¡tis nas cotas pessoais", ""),
    ("Hospedagem futura", "A definir", "VPS ~R$ 30â€“80/mÃªs"),
]

ROADMAP = [
    ("Etapa 1", "Auditoria, planilha-mestre, arquitetura, nÃºcleo FastAPI + WhatsApp", "Implementado"),
    ("Etapa 2", "Agenda: Google Calendar, rotina semanal, conflitos, resumo diÃ¡rio", "Em andamento"),
    ("Etapa 3", "PDF da agenda ANP: extraÃ§Ã£o, versÃµes, revisÃ£o, sincronizaÃ§Ã£o", "NÃ£o iniciado"),
    ("Etapa 4", "Igrejas, membros, lÃ­deres, importaÃ§Ã£o de planilhas", "NÃ£o iniciado"),
    ("Etapa 5", "Visitas, estudos bÃ­blicos, indicadores e relatÃ³rios", "NÃ£o iniciado"),
    ("Etapa 6", "FinanÃ§as e documentos", "NÃ£o iniciado"),
    ("Etapa 7", "Painel web", "NÃ£o iniciado"),
    ("Etapa 8", "HomologaÃ§Ã£o, backup, monitoramento", "NÃ£o iniciado"),
    ("Etapa 9", "ConfiguraÃ§Ã£o com dados reais (assistente)", "NÃ£o iniciado"),
    ("Etapa 10", "PublicaÃ§Ã£o (com aprovaÃ§Ã£o)", "NÃ£o iniciado"),
]

TREINAMENTO = [
    (1, "Conectar Google Calendar"), (2, "Identificar calendÃ¡rios existentes"), (3, "Importar rotina semanal"),
    (4, "Enviar PDF real da agenda ANP"), (5, "Processar e validar eventos"), (6, "Enviar planilhas de igrejas e membros"),
    (7, "Mapear colunas e validar cadastros"), (8, "Importar lÃ­deres e departamentos"), (9, "Configurar indicadores"),
    (10, "Conectar Google Drive"), (11, "Conectar Gmail (se autorizado)"), (12, "Configurar WhatsApp Business"),
    (13, "Definir horÃ¡rios dos resumos"), (14, "Definir permissÃµes e confirmaÃ§Ãµes"), (15, "Testes com dados reais"),
]

FONTES = [
    ("Agenda oficial ANP", "PDF enviado pelo usuÃ¡rio", "Oficial", "Aguardando primeiro envio"),
    ("Cadastro de membros", "Planilha do usuÃ¡rio / sistema oficial", "Oficial", "Aguardando"),
    ("Indicadores ACMS / 7mont / Power BI", "Sistemas institucionais", "Oficial", "Aguardando acesso/exportaÃ§Ã£o"),
    ("Rotina semanal", "Comando mestre (23/10/2026)", "Pessoal", "Registrada"),
]

DECISOES = [
    (date(2026, 10, 23), "Projeto novo em Documentos\\meu-assessor, separado do Pastor-One", "DecisÃ£o do usuÃ¡rio"),
    (date(2026, 10, 23), "WhatsApp via Evolution (Baileys) com adaptador para API oficial futura", "DecisÃ£o do usuÃ¡rio"),
    (date(2026, 10, 23), "Prioridade apÃ³s a base: Agenda + rotina + PDF ANP", "DecisÃ£o do usuÃ¡rio"),
    (date(2026, 10, 23), "Backend Python 3.12 + FastAPI + SQLAlchemy + Alembic, rodando no Docker", "TÃ©cnica: ecossistema forte para PDF/OCR/IA"),
    (date(2026, 10, 23), "Reaproveitar Postgres/Redis existentes; banco 'assessor' separado", "TÃ©cnica: isolamento de dados"),
    (date(2026, 10, 23), "Provedor de IA configurÃ¡vel; padrÃ£o OpenAI (chave jÃ¡ prevista pelo usuÃ¡rio)", "TÃ©cnica"),
    (date(2026, 10, 23), "Webhook Evolution â†’ backend, que repassa ao n8n (fluxos atuais continuam)", "TÃ©cnica: compatibilidade"),
    (date(2026, 10, 23), "Google via OAuth 'App para computador' (loopback 127.0.0.1:8000) com PKCE", "TÃ©cnica: sem domÃ­nio pÃºblico"),
    (date(2026, 10, 23), "'ManhÃ£' = 08:00â€“12:00; 'Noite' = 19:00â€“21:00; fins nÃ£o informados estimados e marcados", "TÃ©cnica: editÃ¡vel"),
    (date(2026, 10, 23), "Itens 'quando programados/disponÃ­vel' nÃ£o viram eventos fixos", "Regra do comando mestre"),
    (date(2026, 10, 23), "Conflito mentoria Ã— visitas mantido e sinalizado; nada resolvido sem aprovaÃ§Ã£o", "Regra do comando mestre"),
    (date(2026, 10, 23), "ANP â€” Agenda Oficial sÃ³ recebe eventos do PDF (chat nÃ£o cria nele)", "Regra do comando mestre"),
    (date(2026, 10, 23), "Resumo diÃ¡rio padrÃ£o Ã s 06:30 (RESUMO_DIARIO_HORA)", "PadrÃ£o ajustÃ¡vel"),
]

# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------
THIN = Side(style="thin", color="D1D5DB")
BORDA = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
_tab_seq = 0


def aba(wb: Workbook, titulo: str, colunas: list[str], linhas: list[tuple] | None = None,
        larguras: list[int] | None = None, validar: dict[str, list[str]] | None = None):
    """Cria uma aba como Tabela do Excel (filtros + listras), com cabeÃ§alho fixo."""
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
                       ("Bloqueado", "F8CBAD"), ("Pendente usuÃ¡rio", "FCE4D6")]:
        ws.conditional_formatting.add(rng, CellIsRule(operator="equal", formula=[f'"{texto}"'],
                                                      fill=PatternFill("solid", fgColor=cor)))


# --------------------------------------------------------------------------
def main():
    wb = Workbook()
    dash = wb.active
    dash.title = "Dashboard"

    requisitos = [(r[0], r[1], r[2], r[3], r[4], *ATUALIZACOES[r[0]][:1], r[6], ATUALIZACOES[r[0]][1])
                  if r[0] in ATUALIZACOES else r for r in R]

    # 2. Funcionalidades (precisa existir antes das fÃ³rmulas do dashboard)
    f = aba(wb, "Funcionalidades", COLS_REQ, requisitos, [10, 14, 55, 14, 16, 16, 45, 40],
            {"Prioridade": PRIORIDADE, "Status": STATUS})
    colorir_status(f, "F")

    aba(wb, "Agentes de IA", ["ID", "Agente", "Responsabilidade", "Ferramentas", "Exige confirmaÃ§Ã£o", "Status"],
        AGENTES, [9, 22, 50, 24, 22, 16], {"Status": STATUS})
    aba(wb, "IntegraÃ§Ãµes", ["ID", "IntegraÃ§Ã£o", "Status", "Credencial", "ObservaÃ§Ã£o"], INTEGRACOES, [9, 32, 18, 40, 45])
    aba(wb, "Banco de dados", ["Tabela", "DescriÃ§Ã£o", "Campos principais", "Requisito"], BANCO, [22, 28, 70, 12])
    aba(wb, "AutomaÃ§Ãµes", ["ID", "AutomaÃ§Ã£o", "Gatilho", "HorÃ¡rio", "Status", "Ãšltima execuÃ§Ã£o", "Resultado"],
        [("AU-001", "Resumo diÃ¡rio", "Agendado", "A definir", "NÃ£o iniciado", "", ""),
         ("AU-002", "Resumo semanal", "Agendado", "A definir", "NÃ£o iniciado", "", ""),
         ("AU-003", "MudanÃ§as na agenda ANP", "Novo PDF", "", "NÃ£o iniciado", "", ""),
         ("AU-004", "Conflitos", "Evento criado/alterado", "", "NÃ£o iniciado", "", ""),
         ("AU-005", "Lembrete de visitas", "Agendado", "", "NÃ£o iniciado", "", ""),
         ("AU-006", "ClassificaÃ§Ã£o de documentos", "Arquivo recebido", "", "NÃ£o iniciado", "", ""),
         ("AU-007", "Vencimentos financeiros", "Agendado", "", "NÃ£o iniciado", "", ""),
         ("AU-008", "Atualizar indicadores", "ImportaÃ§Ã£o", "", "NÃ£o iniciado", "", ""),
         ("AU-009", "RelatÃ³rio mensal", "Agendado", "", "NÃ£o iniciado", "", ""),
         ("AU-010", "Acompanhamento de lideranÃ§a", "Agendado", "", "NÃ£o iniciado", "", ""),
         ("N8N-1", "Registro (n8n legado)", "Mensagem no grupo", "", "Pendente usuÃ¡rio", "", "Aguarda credencial Google"),
         ("N8N-2", "RelatÃ³rio 20h (n8n legado)", "Agendado", "20:00", "Pendente usuÃ¡rio", "", "Aguarda credencial Google")],
        [9, 32, 22, 12, 16, 18, 30], {"Status": STATUS})
    aba(wb, "Comandos WhatsApp", ["Comando exemplo", "Agente", "AÃ§Ã£o", "Exige confirmaÃ§Ã£o", "Status"],
        [c + ("NÃ£o iniciado",) for c in COMANDOS], [40, 16, 40, 18, 16], {"Status": STATUS})
    aba(wb, "Testes", ["ID", "Requisito", "CenÃ¡rio", "Esperado", "Obtido", "Data", "Status"],
        [("T-001", "F-001", "docker compose ps", "4 serviÃ§os Up", "4 serviÃ§os Up", date(2026, 10, 23), "Testado"),
         ("T-002", "F-002", "connectionState", "open", "open", date(2026, 10, 23), "Testado"),
         ("T-003", "TE-001", "pytest (12 cenÃ¡rios: filtro, dedup, loop, Ã¡udio, documento, falhas)", "12 passed",
          "12 passed", date(2026, 10, 23), "Testado"),
         ("T-004", "W-001", "Evento 'status' do grupo â†’ backend", "Resposta no grupo + 2 registros",
          "Resposta enviada (ID WhatsApp real) + 2 registros", date(2026, 10, 23), "Testado"),
         ("T-005", "W-001", "Mensagem digitada pelo usuÃ¡rio no grupo", "Resposta do robÃ´",
          "status, 'Bom dia' e Ã¡udio respondidos", date(2026, 10, 23), "Testado"),
         ("T-006", "IA-001", "4 perguntas reais com OPENAI_API_KEY", "IntenÃ§Ã£o correta",
          "4/4: conversa, agenda, pastoral, finanÃ§as", date(2026, 10, 23), "Testado"),
         ("T-007", "AG-*", "pytest agenda (19 cenÃ¡rios)", "Todos passam", "19 passed", date(2026, 10, 23), "Testado"),
         ("T-008", "AG-001", "Conectar conta Google real", "Tokens salvos + 7 calendÃ¡rios",
          "Conectado; 7 calendÃ¡rios criados; proposta enviada no grupo", date(2026, 10, 24), "Testado"),
         ("T-010", "SEG-02", "Repasse ao n8n sÃ³ do grupo autorizado", "Outras conversas nÃ£o saem do backend",
          "pytest 4 cenÃ¡rios", date(2026, 10, 24), "Testado"),
         ("T-009", "AG-006", "Criar rotina real com 'sim'", "19 eventos recorrentes",
          "19 criados; semana lida do Google com conflito ter/qui sinalizado", date(2026, 10, 24), "Testado"),
         ("T-011", "AG-003", "Evento repetido em 3 calendÃ¡rios", "Aparece uma vez", "pytest", date(2026, 10, 24),
          "Testado")],
        [9, 12, 40, 30, 30, 12, 14], {"Status": STATUS})
    aba(wb, "Erros e correÃ§Ãµes", ["Data", "Erro", "Causa", "CorreÃ§Ã£o", "Status"],
        [(date(2026, 10, 23), "Docker nÃ£o iniciava", "Recursos VirtualMachinePlatform/WSL pendentes de reboot", "shutdown /r aplicou instalaÃ§Ã£o pendente", "Resolvido"),
         (date(2026, 10, 23), "Imagem atendai/evolution-api nÃ£o encontrada", "Projeto migrou para evoapicloud", "Imagem evoapicloud/evolution-api:v2.3.7", "Resolvido"),
         (date(2026, 10, 23), "Import CLI n8n falhou", "Campo 'active' ausente no JSON", "Import com active=false", "Resolvido")],
        [12, 36, 40, 40, 12])
    aba(wb, "SeguranÃ§a e LGPD", ["ID", "Controle", "Status"], SEGURANCA, [9, 80, 26])
    aba(wb, "Deploy", ["Ambiente", "Onde", "Status"], DEPLOY, [18, 50, 16])
    c = aba(wb, "Custos", ["Item", "Modelo de cobranÃ§a", "Estimativa / observaÃ§Ã£o", "Valor mensal (R$)"],
            [x + (0,) for x in CUSTOS], [26, 26, 50, 18])
    total = c.max_row + 2
    c.cell(total, 3, "Total mensal estimado").font = Font(bold=True)
    c.cell(total, 4, f"=SUM(D2:D{c.max_row})").font = Font(bold=True)
    aba(wb, "Roadmap", ["Etapa", "Escopo", "Status"], ROADMAP, [12, 80, 16], {"Status": STATUS})

    aba(wb, "Igrejas", ["ID", "Nome", "Distrito", "AssociaÃ§Ã£o", "UniÃ£o", "Cidade", "EndereÃ§o", "Pastor responsÃ¡vel",
                        "Secretaria", "LideranÃ§a", "Qtd. membros", "SituaÃ§Ã£o", "Origem do dado"],
        None, [8, 24, 16, 16, 14, 16, 30, 20, 18, 18, 12, 14, 18])
    aba(wb, "Membros", ["ID interno", "ID oficial", "Nome", "Igreja", "SituaÃ§Ã£o", "Batismo", "Nascimento",
                        "Contato autorizado", "Departamento", "FunÃ§Ã£o", "Atualizado em", "Origem"],
        None, [10, 12, 26, 18, 14, 12, 12, 20, 16, 16, 14, 16])
    aba(wb, "LÃ­deres e departamentos", ["Nome", "Igreja", "Departamento", "Cargo", "InÃ­cio", "Fim",
                                        "Contato autorizado", "Responsabilidades", "Tarefas"],
        None, [24, 18, 18, 18, 12, 12, 20, 30, 30])
    aba(wb, "Agenda da AssociaÃ§Ã£o", ["TÃ­tulo", "InÃ­cio", "Fim", "HorÃ¡rio", "Local", "Departamento",
                                     "PÃ¡gina no PDF", "VersÃ£o do PDF", "ConfianÃ§a", "Status validaÃ§Ã£o"],
        None, [30, 12, 12, 10, 20, 16, 12, 12, 12, 16])
    aba(wb, "Agenda distrital", ["TÃ­tulo", "Data", "HorÃ¡rio", "Igreja/Local", "ResponsÃ¡vel", "Status"],
        None, [30, 12, 10, 22, 20, 14])
    rot = aba(wb, "Rotina semanal", ["Dia", "InÃ­cio", "Fim", "Atividade", "CalendÃ¡rio", "ObservaÃ§Ã£o"],
              ROTINA, [12, 12, 10, 52, 26, 36])
    rot.conditional_formatting.add("F2:F200", CellIsRule(operator="beginsWith", formula=['"CONFLITO"'],
                                                         fill=PatternFill("solid", fgColor="F8CBAD")))
    aba(wb, "Visitas pastorais", ["Data", "Igreja", "Pessoa/famÃ­lia", "Motivo (administrativo)", "ResponsÃ¡vel", "Status"],
        None, [12, 18, 24, 30, 18, 14])
    aba(wb, "Estudos bÃ­blicos", ["Interessado", "Igreja", "SÃ©rie", "LiÃ§Ã£o atual", "InÃ­cio", "Instrutor", "Status"],
        None, [24, 18, 20, 12, 12, 18, 14])
    aba(wb, "Indicadores ministeriais", ["Indicador", "Igreja", "PerÃ­odo", "Valor", "Tipo de dado", "Fonte", "Metodologia"],
        None, [26, 18, 12, 10, 16, 20, 40], {"Tipo de dado": ["Oficial", "AtualizaÃ§Ã£o local", "Pendente", "ProjeÃ§Ã£o"]})
    aba(wb, "Metas e resultados", ["Meta", "Igreja/Distrito", "PerÃ­odo", "Meta", "Realizado", "% atingido"],
        [("", "", "", 0, 0, "=IFERROR(E2/D2,0)")], [30, 20, 12, 10, 10, 12])
    aba(wb, "SincronizaÃ§Ãµes", ["Data", "Origem", "Destino", "Itens", "Novos", "Alterados", "Erros", "Status"],
        None, [16, 18, 18, 8, 8, 10, 8, 14])
    aba(wb, "Fontes oficiais", ["Fonte", "Origem", "ClassificaÃ§Ã£o", "SituaÃ§Ã£o"], FONTES, [36, 36, 16, 30])
    aba(wb, "HistÃ³rico de alteraÃ§Ãµes", ["Data", "DecisÃ£o / alteraÃ§Ã£o", "Motivo"], DECISOES, [12, 70, 46])
    aba(wb, "Conflitos de agenda", ["Dia", "Compromisso A", "Compromisso B", "SobreposiÃ§Ã£o", "SugestÃ£o", "DecisÃ£o do usuÃ¡rio"],
        [("TerÃ§a", "Visitas 18:00â€“20:00", "Mentoria 19:30â€“20:30", "19:30â€“20:00", "A definir com o usuÃ¡rio", "Pendente"),
         ("Quinta", "Visitas 18:00â€“20:00", "Mentoria 19:30â€“20:30", "19:30â€“20:00", "A definir com o usuÃ¡rio", "Pendente")],
        [12, 26, 26, 14, 30, 18])
    aba(wb, "PermissÃµes institucionais", ["Recurso", "Leitura", "Escrita", "Requer confirmaÃ§Ã£o", "ObservaÃ§Ã£o"],
        [("Google Calendar pessoal", "Sim", "Sim", "Sim", "ApÃ³s OAuth"),
         ("Agenda oficial ANP (PDF)", "Sim", "NÃ£o", "â€”", "Documento oficial nunca Ã© alterado"),
         ("Sistemas oficiais (ACMS etc.)", "ExportaÃ§Ã£o", "NÃ£o", "â€”", "Sem escrita em sistemas oficiais"),
         ("Mensagens a terceiros", "â€”", "NÃ£o", "Sim", "Desabilitado por padrÃ£o")],
        [32, 12, 12, 18, 40])
    aba(wb, "Treinamento do robÃ´", ["Passo", "Etapa", "Status", "ObservaÃ§Ã£o"],
        [t + ("NÃ£o iniciado", "") for t in TREINAMENTO], [8, 40, 16, 40], {"Status": STATUS})
    aba(wb, "ValidaÃ§Ã£o de dados reais", ["Conjunto", "Registros", "Validados", "DivergÃªncias", "Data", "ResponsÃ¡vel"],
        None, [26, 12, 12, 14, 12, 18])

    # ---------------- Dashboard ----------------
    dash["A1"] = "ROBÃ” IA â€” ASSESSOR PESSOAL, PROFISSIONAL E PASTORAL"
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

    dash["E4"], dash["F4"], dash["G4"] = "MÃ³dulo", "Total", "ConcluÃ­dos (Testado)"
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
