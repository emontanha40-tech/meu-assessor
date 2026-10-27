# Arquitetura — Meu Assessor

Atualizada em 25/10/2026, depois da consolidação (etapas 1 a 6).

## Visão geral

```
WhatsApp (grupo "Meu Assessor")
        │
        ▼
Evolution API ──webhook + código secreto──► app (FastAPI)
   ▲                                          │
   │  sendText                                ├─ Canal (EvolutionCanal; futuro: WhatsApp oficial)
   └──────────────────────────────────────────┤
                                              ├─ Coordenador ──► agentes especialistas
                                              ├─ ProvedorIA (OpenAI GPT + Whisper)
                                              ├─ Agendador (resumo, pausas, aniversários, lembretes)
                                              └─ PostgreSQL (banco "assessor") ◄── backup diário
```

Tudo roda no `docker compose`: `postgres`, `redis`, `evolution`, `app`, `backup` e `n8n`. O n8n fica ligado
para automações futuras, mas o assessor não depende dele hoje. As portas atendem só este computador (`127.0.0.1`).

## Fluxo de uma mensagem

1. A Evolution envia `messages.upsert` para `POST /webhook/evolution` com o cabeçalho `X-Assessor-Token`.
   Sem o código certo (`WEBHOOK_TOKEN`), a resposta é `401` e nada é processado. Sem código configurado, o
   webhook fica fechado.
2. O app responde `200` na hora e processa em segundo plano.
3. `processamento.processar`:
   - descarta qualquer conversa que não seja `GRUPO_ID`, **sem armazenar**;
   - descarta mensagens do próprio robô (prefixo 🤖);
   - grava a mensagem com `wa_id` único: webhook repetido cai na deduplicação;
   - áudio é baixado e transcrito (Whisper);
   - o Coordenador classifica a intenção e passa ao agente;
   - a resposta é enviada, e o ID dela é gravado. Assim, o eco no webhook nunca vira um loop;
   - cada execução gera um registro em `execucao_agente`, com o erro, se houver.
4. Cada chamada à IA registra só números (modelo, tokens, segundos de áudio e custo estimado) em `uso_ia`
   (`ia/custos.py`); o pastor vê com "custo da IA". O conteúdo nunca é guardado ali.
5. Respostas com dado individual restrito começam com 🔒 (`comum.MARCA_RESTRITA`). Elas não entram no histórico
   enviado à IA (viram "[dado restrito]") nem no `execucao_agente.saida`.

## Camadas: dados × texto (preparo do aplicativo)

As consultas são feitas em duas partes, para que o WhatsApp e o futuro aplicativo usem a mesma lógica:

| Parte | O que faz | Exemplos |
|---|---|---|
| `dados_*` | Consulta o banco e devolve **só dados** (dicionários prontos para JSON, sem asterisco nem emoji) | `painel.dados_ficha_igreja`, `painel.dados_distrito`, `painel.dados_indicador`, `fidelidade.dados_por_igreja`, `fidelidade.dados_pessoa`, `escola_sabatina.dados_resumo`, `escola_sabatina.dados_revisar_classificacao`, `leituras.dados_resumo`, `membros.dados_pessoa`, `dados_por_cargo`, `dados_contar`, `dados_listar`, `dados_aniversarios_mes`, `acompanhamento.dados_visitas_periodo`, `dados_sem_visita`, `dados_estudos`, `dados_relatorio`, `dados_detalhes_visita` 🔒, `aniversarios.dados_lista_do_dia`, `dados_semana`, `agenda.dados_consulta`, `dados_resumo_dia`, `servico.dados_por_dia`, `registro.dados_ontem`, `dados_mes`, `lembrete.dados_leituras`, `processamento.dados_status`, `automacoes.dados_painel`, `custos.dados_custos` |
| `*_whatsapp.py` | Só formatação: transforma os dados no texto do grupo, sem acessar o banco | `painel_whatsapp`, `fidelidade_whatsapp`, `escola_sabatina_whatsapp`, `boletim_whatsapp`, `membros_whatsapp`, `acompanhamento_whatsapp`, `aniversarios_whatsapp`, `agenda_whatsapp`, `registro_whatsapp`, `lembrete_whatsapp`, `status_whatsapp`, `automacoes_whatsapp`, `custos_whatsapp` |

Desde 25/10/2026 **todas as consultas** têm a parte de dados (etapa B do plano do Pastor One). As ações (anotar, enviar,
pausar, criar compromisso) continuam nos agentes e serão expostas ao aplicativo com confirmação.

A **API do aplicativo** (`assessor/api/`, rotas `/api/v1`) expõe esses `dados_*` só para leitura, com login de senha +
código de 6 dígitos (ver `docs/SEGURANCA.md`).

As funções antigas (`ficha_igreja`, `visao_distrito`, `por_igreja`…) continuam com o mesmo nome e resultado:
chamam `dados_*` e depois o texto. Um aplicativo novo é só mais uma "porta de saída" sobre os mesmos `dados_*`.

**Regra do pastor:** todo dado sai **por igreja**: responde para uma igreja quando ela é citada, tem uma linha por
igreja no distrito, entra na ficha da igreja e numa coluna da visão do distrito (ver `CLAUDE.md`).

## Peças comuns (`assessor/comum.py`)

Meses (`MESES`, `mes_extenso`, `mes_curto`), porcentagem (`pct`), normalização de nomes sem acento
(`normalizar`), busca de igreja (`igreja_por_nome`: com duas de mesmo nome, não adivinha) e de pessoa
(`buscar_por_nome`) e a marca 🔒. Todos os módulos usam estas, sem cópias.

## Membros e cadastro do ACMS

- `pastoral/importar_acms.py`: importa o CSV do ACMS; reimportar atualiza, não duplica e não apaga. Cada
  importação registra a data de referência em `lote_importacao`, e cada mudança de um membro fica em
  `membro_historico`.
- Hierarquia DSA → USB → ANP → distrito (`org_unidade`), com as igrejas ligadas ao distrito (`igreja.distrito_id`).
- Consultas individuais restritas ficam na auditoria (`log_auditoria`: ação e escopo, sem o conteúdo).

## Indicadores (Power BI: C1S1 e Integrados na Missão)

- A leitura mensal é feita com o pastor presente (skill `ler-indicadores`) e gravada por `indicadores/leituras.py`
  em `indicador_valor`. Cada número de igreja fica **ligado à igreja do cadastro** (`igreja_id`); o nome que veio
  do Power BI continua guardado. Nome sem par no cadastro é avisado na gravação.
- **Visão unificada** (`painel._unificados`): o mesmo indicador nos dois boletins (dizimistas, ofertantes,
  batismos em quantidade: `catalogo.MESMA_DEFINICAO`) aparece uma vez, com o boletim **mais atualizado** (mês
  fechado mais recente; no empate, a data de atualização do Power BI). Comunhão e batismos de qualidade têm conta
  diferente nos dois boletins e mostram os dois números, cada um com a sua base (`catalogo.DEFINICOES`).
- Fórmula dos pontos do 7Mount e definições: `docs/indicadores/`.
- Lembretes no dia em que cada boletim costuma atualizar (C1S1 ~dia 9, Integrados ~dia 16), repetidos até a
  leitura ser gravada (`indicadores/lembrete.py`).

## Fidelidade (ACMS) e Escola Sabatina (Minha ES)

- **Fidelidade** (`mordomia/fidelidade.py`): guarda só em quantos dos últimos 12 meses houve lançamento
  (`fidelidade_membro.meses`), **nunca valores**. Categorias do Power BI (Fidelidade Institucional): recorrente
  8–12 meses, sazonal 4–7, pontual 1–3, não dizimista 0. Regular (4+) é a régua de "membros engajados".
- **Escola Sabatina** (`pastoral/escola_sabatina.py`): lista por pessoa do relatório de Presença do Minha ES
  (`presenca_es`, sem e-mail e telefone; hoje só Cornélio Procópio) e, para as outras igrejas, presença e
  participação do Power BI. "Quem devo reclassificar" cruza ES e dízimo com a classificação do ACMS.

## Agenda (Etapa 2)

- **Conexão:** `GET /google/conectar` → consentimento do Google → volta para `http://127.0.0.1:8000/?code=…`
  (cliente OAuth "App para computador", PKCE). Tokens cifrados com Fernet (`SECRET_KEY`) na tabela `credencial_google`.
  O arquivo do cliente fica em `app/credenciais/google_oauth_client.json`, fora do Git.
- **Depois de conectar:** são criados os 7 calendários que faltarem (`garantir_calendarios` não duplica), e o
  robô pergunta no WhatsApp se pode criar a rotina.
- **Rotina:** tabela `rotina_item`, preenchida com a rotina do comando mestre. Cada item fixo vira um evento recorrente
  (`RRULE:FREQ=WEEKLY`) com `extendedProperties.private.origem = meu-assessor`. Itens condicionais não são fixados.
  O itinerário em PDF gera pausas da rotina (`pausa_rotina`).
- **Confirmação:** criar evento ou rotina grava uma linha em `confirmacao_pendente`. Só um "sim" executa.
  A confirmação expira em 30 minutos (24 horas para a rotina).
- **Conflitos:** sobreposição de eventos com horário e "ocupados". São só reportados.
- **Agendador** (APScheduler dentro do app): de manhã, nesta ordem, pausas da rotina, resumo diário
  (`RESUMO_DIARIO_HORA`, padrão 06:30), proposta de aniversários e lembrete dos indicadores. Se o PC estiver
  dormindo, sai ao acordar, até 14h. Uma tarefa com erro não impede as outras. Tudo passa pelo **controle
  operacional** (`automacoes.py`): registro de cada execução, até 3 tentativas por dia, aviso no grupo quando
  desiste, pausa e reexecução. A conferência da cópia do banco é a quinta automação. Matriz em `docs/AUTOMACOES.md`.

## Agenda oficial da ANP por PDF (Etapa 3)

1. Um PDF chega no grupo. Ele é guardado em `app/dados/documentos/<sha256>.pdf`, sem nenhuma alteração,
   e é registrado em `documento`. O robô pergunta se é a agenda da ANP (`processar_pdf_anp`).
2. Depois do "sim", para cada página (até 40): o `pdfplumber` extrai texto e tabelas, a página vira imagem JPEG,
   e os dois vão para a IA de visão (`OPENAI_MODEL_DOCUMENTOS`, padrão `gpt-4o`). O prompt proíbe inventar:
   campo ausente fica `null`, e cada evento traz confiança (alta, média ou baixa) e uma dúvida, quando houver.
3. Os eventos vão para `evento_anp` (versão em `agenda_fonte`) e são comparados com a versão anterior
   (`anp/versoes.py`): novo, alterado ou igual. Os ausentes só são **reportados**.
4. O robô manda um resumo. Um segundo "sim" (`sincronizar_anp`) valida os eventos de confiança alta,
   e também os iguais que já tinham sido aprovados antes, e os envia ao calendário "ANP — Agenda Oficial".
   Um evento alterado atualiza (PATCH) o mesmo evento no Google. Nada é apagado.
5. Os eventos incertos esperam revisão: `revisar anp`, `validar 12 15`, `validar todos`, `ignorar 13`.

## Agentes

| Intenção | Agente (módulo) | Situação |
|---|---|---|
| conversa, status, ajuda, comandos, ensinar | Coordenador (`coordenador.py`, `comandos.py`) | ✅ |
| agenda | Agenda Inteligente (`agenda.py`) | ✅ |
| institucional | Agenda ANP por PDF (`institucional.py`) | ✅ |
| registro, financas | Registros e finanças pessoais (`registro.py`, planilha Google) | ✅ |
| pastoral, indicadores | Membros, igrejas, indicadores, fidelidade e ES (`membros.py`) | ✅ |
| acompanhamento | Visitas e estudos bíblicos, detalhe sigiloso cifrado (`acompanhamento.py`) | ✅ |
| alertas | Alertas por igreja, ligar/desligar (`alertas.py`, `alertas_whatsapp.py`) | ✅ |
| relatorio_pdf | Relatório em PDF do distrito e por igreja (`relatorios/pedido.py`, `relatorios/pdf.py`) | ✅ |
| pesquisa, comunicacao, outros | ainda não construídos | responde com o estado real |

Um agente ainda não construído responde com o estado real, sem simular dados. A IA só entende o pedido e escolhe
entre valores do banco; as consultas são feitas pelo código, só leitura.

## Relatórios em PDF (etapa F)

`relatorios/pdf.py` monta o PDF (fpdf2, A4) com os mesmos `dados_*` do WhatsApp e do app: distrito (resumo,
tabela por igreja, pontos de atenção, 7Mount, fidelidade por categoria, presença na ES, acompanhamento) e igreja.
Só números agregados, nunca nomes de pessoas ou valores; fonte e data no rodapé de cada página. Pedido no grupo
sem IA (`relatorios/pedido.py`: precisa citar "relatório" e "PDF"; igreja por nome ou apelido), enviado por
`processamento.enviar_documento` (Evolution `sendMedia`). No app: `GET /api/v1/relatorios/distrito.pdf` e
`/relatorios/igreja/{id}.pdf`, restritos (trazem a fidelidade por igreja) e auditados.

## Alertas (etapa G)

`alertas.py` calcula na hora, sem rotina nova: falha de automação (só se a última tentativa falhou), leitura do
Power BI atrasada, abaixo da meta (na igreja, comparada com a meta do distrito), queda no mês, chamada da ES não
lançada e frequentes sem dízimo regular — por igreja. Cada tipo liga/desliga pelo grupo (preferência
`alerta:<tipo>`; sem preferência = ligado). **Regra do pastor (26/10/2026): o WhatsApp é curto** —
`alertas_whatsapp.py` mostra uma linha por tipo dizendo onde está ("distrito e 7 igrejas"); o texto completo
fica no app (`GET /api/v1/alertas`, quadro no Painel e na ficha da igreja, tela Automações). O resumo da manhã
traz as mesmas linhas curtas.

## Regras de segurança aplicadas por desenho

- Segredos só no `.env`, que está fora do Git. Dados (`app/dados/`) e cópias do banco também ficam fora do Git.
- O webhook exige o código secreto, e as portas atendem só este computador.
- O robô só lê um grupo. As demais conversas não são gravadas.
- Não existe ferramenta de pagamento ou transferência.
- Não há envio a terceiros: o canal só envia para o `chat_id` da mensagem recebida. Felicitações de aniversário
  só saem com o comando do pastor.
- Ações sensíveis passam pela tabela `confirmacao_pendente`.
- Dado individual (fidelidade, ES, visita sigilosa): só da pessoa pedida, marcado com 🔒, fora do histórico da IA
  e registrado na auditoria. Fidelidade nunca guarda valores em dinheiro.
- Logins nos sistemas oficiais (ACMS, Power BI, 7Mount, Minha ES, Outlook) são sempre feitos pelo pastor; não
  há robô que entre nesses sistemas com a senha dele.

## Banco de dados

27 tabelas do assessor, com migrações em `app/alembic/versions` (só acrescentam e têm volta). Para criar uma nova:

```bash
docker compose run --rm app alembic revision --autogenerate -m "descricao"
```

Antes de uma migração que mexe em dados, faça uma cópia manual e teste a migração indo e voltando numa cópia do
banco. A cópia diária automática e a restauração estão no `README.md`.

## Testes

```bash
docker compose run --rm --no-deps -e DATABASE_URL=sqlite:// app pytest -q
```

214 testes em 25/10/2026. Nas mudanças de organização interna, além dos testes, as respostas com os dados reais
são comparadas antes e depois (precisam sair idênticas).

## Decisões

As decisões novas ficam nas mensagens de commit e em `docs/`. O histórico do plano antigo está em
`docs/historico/ROBO_IA_MASTER_PLAN.xlsx` (aba **Histórico de alterações**), só para consulta.
