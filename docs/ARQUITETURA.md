# Arquitetura — Meu Assessor

## Visão geral

```
WhatsApp (grupo "Meu Assessor")
        │
        ▼
Evolution API ──webhook──► app (FastAPI) ──repasse──► n8n (fluxos legados)
   ▲                         │
   │  sendText               ├─ Canal (EvolutionCanal; futuro: WhatsApp oficial)
   └─────────────────────────┤
                             ├─ Coordenador (Agente 1) ──► agentes especialistas
                             ├─ ProvedorIA (OpenAI GPT + Whisper)
                             └─ PostgreSQL (banco "assessor")
```

Tudo roda no `docker compose`: `postgres`, `redis`, `evolution`, `n8n`, `app`.

## Fluxo de uma mensagem

1. A Evolution envia `messages.upsert` para `POST /webhook/evolution`.
2. O app responde `200` na hora e processa em segundo plano.
3. Se `N8N_FORWARD_URL` estiver configurado, o evento é repassado ao n8n
   (exceto as respostas do próprio robô).
4. `processamento.processar`:
   - descarta qualquer conversa que não seja `GRUPO_ID`, **sem armazenar**;
   - descarta mensagens do robô (prefixo 🤖) e do n8n (✅ 📊 ⚠️);
   - grava a mensagem com `wa_id` único: webhook repetido cai na deduplicação;
   - áudio é baixado e transcrito (Whisper);
   - o Coordenador classifica a intenção e responde;
   - a resposta é enviada, e o ID dela é gravado. Assim, o eco no webhook nunca vira um loop;
   - cada execução gera um registro em `execucao_agente`, com o erro, se houver.

## Agenda (Etapa 2)

- **Conexão:** `GET /google/conectar` → consentimento do Google → volta para `http://127.0.0.1:8000/?code=…`
  (cliente OAuth "App para computador", PKCE). Tokens cifrados com Fernet (`SECRET_KEY`) na tabela `credencial_google`.
  O arquivo do cliente fica em `app/credenciais/google_oauth_client.json`, fora do Git.
- **Depois de conectar:** são criados os 7 calendários que faltarem (`garantir_calendarios` não duplica), e o
  robô pergunta no WhatsApp se pode criar a rotina.
- **Rotina:** tabela `rotina_item`, preenchida com a rotina do comando mestre. Cada item fixo vira um evento recorrente
  (`RRULE:FREQ=WEEKLY`) com `extendedProperties.private.origem = meu-assessor`. Itens condicionais não são fixados.
- **Confirmação:** criar evento ou rotina grava uma linha em `confirmacao_pendente`. Só um "sim" executa.
  A confirmação expira em 30 minutos (24 horas para a rotina).
- **Conflitos:** sobreposição de eventos com horário e "ocupados". São só reportados.
- **Resumo diário:** APScheduler dentro do app, `RESUMO_DIARIO_HORA` (padrão 06:30). Se o PC estiver dormindo
  no horário, o resumo ainda é enviado em até 2 horas.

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

| Intenção | Agente | Etapa |
|---|---|---|
| conversa, status, ajuda | Coordenador | 1 ✅ |
| agenda | Agenda Inteligente | 2 ✅ (aguarda conectar a conta) |
| institucional | Agenda ANP (PDF) | 3 ✅ |
| pastoral | Gestão Pastoral | 4 |
| indicadores, tarefas | Indicadores / Tarefas | 5 |
| financas, documentos, fiscal | Finanças / Documentos / Fiscal | 6 |
| pesquisa, comunicacao | Pesquisa / Comunicação | 7 |

Um agente ainda não construído responde com o estado real, sem simular dados.

## Regras de segurança aplicadas por desenho

- Segredos só no `.env`, que está fora do Git.
- O robô só lê um grupo. As demais conversas não são gravadas.
- Não existe ferramenta de pagamento ou transferência.
- Não há envio a terceiros: o canal só envia para o `chat_id` da mensagem recebida.
- Ações sensíveis passam pela tabela `confirmacao_pendente`, que entra em uso a partir da Etapa 2.

## Banco de dados

As migrações ficam em `app/alembic/versions`. Para criar uma nova:

```bash
docker compose run --rm app alembic revision --autogenerate -m "descricao"
```

## Testes

```bash
docker compose run --rm --no-deps -e DATABASE_URL=sqlite:// app pytest -q
```

## Decisões

As decisões novas ficam nas mensagens de commit e em `docs/`. O histórico do plano antigo está em
`docs/historico/ROBO_IA_MASTER_PLAN.xlsx` (aba **Histórico de alterações**), só para consulta.
