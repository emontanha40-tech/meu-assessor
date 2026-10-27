# Automações — Meu Assessor

Atualizado em 25/10/2026. Regra: **nenhuma automação nova roda sem aprovação do pastor.** As que rodam estão no
catálogo de `app/assessor/automacoes.py`; as planejadas ficam listadas aqui até serem aprovadas.

## Controle operacional (como toda automação roda)

| Item | Como funciona |
|---|---|
| Identificador | código único no catálogo (`resumo_diario`, `aniversarios`…) |
| Registro de execução | tabela `execucao_automacao`: início, fim, situação (`sucesso`, `falha`, `em_andamento`), resultado, erro completo, tentativa, origem (`agendador` ou `manual`). Checagens sem nada a fazer ("fora do horário", "já feito hoje") não são gravadas |
| Novas tentativas | em falha, até **3 por dia**, com **10 minutos** entre elas; na terceira, o grupo recebe **um** aviso com o erro e o comando para tentar de novo |
| Sem duplicidade | não começa se a mesma automação está rodando (até 30 min); cada rotina mantém o seu "já feito hoje"; o agendador nunca roda duas checagens ao mesmo tempo |
| Pausa | `pausar automação <nome>` / `retomar automação <nome>` (tabela `automacao`) |
| Reexecução | `reexecutar <nome>`: roda na hora, mesmo fora do horário ou já feita (fica registrada como pedido do pastor) |
| Painel | `automações` no grupo; os mesmos dados em `automacoes.dados_painel` para o aplicativo (Pastor One) |
| Auditoria | o histórico de execuções fica no banco e entra na cópia diária |

O agendador faz uma checagem a cada 5 minutos (`agendador.py`); como o PC pode estar dormindo no horário, cada
rotina roda assim que possível, uma vez por dia, até 14h.

## Matriz

| Automação | Objetivo | Fonte de dados | Frequência | Dependências | Permissões | Resultado esperado | Critério de sucesso | Prioridade | Status |
|---|---|---|---|---|---|---|---|---|---|
| **Pausas da rotina** (`pausas_rotina`) | Adaptar a rotina semanal ao itinerário e às viagens | Google Agenda + itinerário | 1×/dia, de manhã | Google Agenda conectada | escrita na agenda do pastor (calendários do assessor) | pausas criadas nos dias de viagem | rodou antes do resumo; sem pausa duplicada | alta | ✅ em uso |
| **Resumo diário** (`resumo_diario`) | Agenda de hoje + fechamento de ontem + bloco curto de alertas (desde 26/10/2026) | Google Agenda, registros, planilha | 1×/dia, a partir de `RESUMO_DIARIO_HORA` até 14h | WhatsApp, Google | envio só ao grupo | mensagem no grupo | uma mensagem por dia | alta | ✅ em uso |
| **Aniversariantes do dia** (`aniversarios`) | Propor felicitações (envio só com o comando do pastor) | Cadastro do ACMS + contatos | 1×/dia, a partir da hora do resumo até 14h | WhatsApp, cadastro importado | envio só ao grupo; nada sai aos aniversariantes sem comando | lista com textos prontos | proposta única por dia | alta | ✅ em uso |
| **Lembrete dos boletins** (`lembrete_indicadores`) | Avisar quando o Power BI atualiza, até a leitura | Calendário dos boletins (C1S1 ~9, Integrados ~16) | nos dias de atualização; repete a cada 2 dias até gravar | WhatsApp | envio só ao grupo | aviso com o roteiro da leitura | para quando a leitura do mês é gravada | média | ✅ em uso |
| **Conferência da cópia do banco** (`copia_banco`) | Conferir se a cópia de hoje existe | `app/dados/backups` | 1×/dia, de manhã | serviço `backup` | leitura da pasta | arquivo do dia encontrado | arquivo de hoje com tamanho válido; senão, aviso no grupo | alta | ✅ em uso |
| **Cópia diária do banco** (serviço `backup`) | Cópia de segurança compactada, 30 dias | banco do assessor | 1×/dia (confere a cada 10 minutos) | Docker, Postgres | leitura do banco; escrita em `app/dados/backups` | `assessor-AAAA-MM-DD.sql.gz` | restauração testada (25/10/2026) | alta | ✅ em uso (fora do agendador; conferida pela automação acima) |
| **Registro do custo da IA** (`ia/custos.py`) | Saber o gasto com a OpenAI por dia/mês | respostas da OpenAI (tokens; duração do áudio) | a cada chamada | — | só números, nunca o conteúdo | `custo da IA` no grupo e dados para o app | total do mês confere com a fatura | alta | ✅ em uso (desde 25/10/2026) |
| Relatório mensal do distrito | Relatório com gráficos e PDF | `dados_*` de indicadores, fidelidade, ES | mensal, após a leitura do Power BI | gerador de PDF (novo) | envio só ao grupo | PDF no grupo e no app | cada número com fonte e período | alta | 📝 planejada (etapa F) |
| Alertas inteligentes | Meta abaixo, queda de participação, leitura atrasada, falha | `dados_*`, `execucao_automacao` | diária | preferências de alerta do pastor | envio só ao grupo, conforme configuração | alerta curto e acionável | nenhum alerta repetido; só os configurados | média | 📝 planejada (etapa G) |
| Importação de arquivos exportados | Importar automaticamente o arquivo do ACMS/Minha ES colocado na pasta | `app/dados/entrada` | ao chegar arquivo | — | leitura da pasta; escrita no banco com lote e histórico | importação com relatório | reimportar não duplica; sem par avisado | média | 📝 planejada |
| E-mail das assinaturas do Power BI | Detectar o e-mail "Subscription for Boletim…" e avisar | Outlook institucional | ao chegar | **aprovação da TI** (pedido em `docs/indicadores/04-pedido-ti-microsoft.md`) | só leitura de e-mail | aviso no dia certo | — | baixa | ⏳ depende da TI |

**Fora de questão:** robô que entra no ACMS, Power BI, 7Mount, Minha ES ou Outlook com a senha do pastor. As
fontes sem API continuam semi-automáticas: aviso no dia certo + leitura com o pastor + importação de arquivo.
