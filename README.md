# Meu Assessor

Assessor pessoal, profissional e pastoral com IA, operado pelo WhatsApp.
É o projeto inicial que vai evoluir para o Pastor One.

## Como ligar

```bash
docker compose up -d
docker compose ps
```

| Serviço | Endereço |
|---|---|
| Backend (saúde) | http://127.0.0.1:8000/health |
| Evolution (WhatsApp) | http://127.0.0.1:8080/manager |
| n8n | http://127.0.0.1:5678 |

## Configuração (`.env`)

Copie `env-exemplo.txt` para `.env` e preencha. Variáveis principais:

- `POSTGRES_PASSWORD`, `EVOLUTION_API_KEY`, `N8N_ENCRYPTION_KEY`: senhas internas. **Não troque depois da primeira subida.**
- `GRUPO_ID`: o grupo do WhatsApp que o robô lê.
- `OPENAI_API_KEY`: liga a IA e a transcrição de áudio.
- `PASTOR_NOME`: nome do pastor atendido (ex.: `Eduardo`), usado nas saudações e no resumo diário.

Depois de editar o `.env`, rode `docker compose up -d app` para aplicar.

## No WhatsApp (grupo Meu Assessor)

- `status`: situação do sistema
- `ajuda`: comandos disponíveis
- `conectar agenda`: link para ligar a Google Agenda (abra no PC do assessor)
- `resumo`: agenda de hoje · `rotina`: ver ou colocar a rotina semanal na agenda
- "o que tenho amanhã?", "organize minha semana", "marca reunião quinta às 15h" (pede confirmação)
- qualquer pergunta, por texto ou áudio

## Estrutura

```
app/                 backend Python (FastAPI)
  assessor/          código: canais, ia, agentes, processamento, modelos
  alembic/           migrações do banco
  tests/             testes automatizados
docs/ARQUITETURA.md  arquitetura e decisões
n8n/                 modelos dos fluxos n8n (sem segredos)
tools/               gerador da planilha-mestre
ROBO_IA_MASTER_PLAN.xlsx  centro de controle do projeto
```
