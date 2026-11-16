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

As portas atendem só este computador (`127.0.0.1`); outros aparelhos da rede local não alcançam o assessor.

O **n8n** fica ligado para automações futuras; hoje o assessor não depende dele. A chave de criptografia do n8n
está nos dados dele (volume `n8n_data`): não defina `N8N_ENCRYPTION_KEY` com outro valor no `.env`.

## Cópia de segurança do banco

O serviço `backup` faz **uma cópia por dia** do banco do assessor em `app/dados/backups/assessor-AAAA-MM-DD.sql.gz`
(fora do Git) e guarda os últimos 30 dias. Cópias com outro nome (as manuais, feitas antes de uma mudança grande)
não são apagadas. Para conferir: `docker compose logs backup`.

Para restaurar (substitui o banco atual; pare o assessor antes):

```bash
docker compose stop app
docker compose exec -T postgres sh -c "dropdb -U assessor assessor && createdb -U assessor assessor"
gunzip -c app/dados/backups/assessor-AAAA-MM-DD.sql.gz | docker compose exec -T postgres psql -q -U assessor -d assessor
docker compose start app
```

## Aplicativo (Pastor One) — acesso

A API do aplicativo (`http://127.0.0.1:8000/api/v1`, só leitura) pede login com **senha + código de 6 dígitos**
de um aplicativo autenticador no celular. O pastor cria o próprio acesso no terminal (a senha não aparece na tela):

```bash
docker compose exec app python -m assessor.api.usuario criar
```

Também: `desbloquear` (depois de 5 tentativas erradas) e `sair-de-tudo` (encerra todas as sessões).
Recuperar uma conta que já existe: `verificar-recuperacao`, `redefinir-senha` e `reinscrever-autenticador` (exigem cópia de segurança verificada; ver `docs/SEGURANCA.md`).
Detalhes em `docs/SEGURANCA.md`.

**Telas (Fase 2, só leitura):** http://127.0.0.1:8000/app/ — Painel, Igrejas, Membros, Aniversários, Visitas e
Agenda; Finanças e Fidelidade aparecem depois de confirmar o código (vale 10 minutos). No Chrome dá para instalar
como aplicativo (ícone na barra de endereço). Os dados nunca ficam guardados no navegador.

**Demonstração com dados fictícios** (banco separado `pastorone_demo`, sem agendador e sem WhatsApp):

```bash
docker compose --profile demo up -d app_demo
```

Abre em http://127.0.0.1:8001/app/ com a faixa "DADOS DE TESTE" (o login é o mesmo do pastor). Para recriar os
dados: apagar e criar o banco `pastorone_demo`, depois `docker compose --profile demo run --rm app_demo alembic
upgrade head` e `docker compose --profile demo run --rm app_demo python -m assessor.demo.semear`.

## Configuração (`.env`)

Copie `env-exemplo.txt` para `.env` e preencha. Variáveis principais:

- `POSTGRES_PASSWORD`, `EVOLUTION_API_KEY`, `N8N_ENCRYPTION_KEY`: senhas internas. **Não troque depois da primeira subida.**
- `GRUPO_ID`: o grupo do WhatsApp que o robô lê.
- `WEBHOOK_TOKEN`: código secreto que a Evolution manda em cada aviso (cabeçalho `X-Assessor-Token`, gravado no
  webhook da instância). Sem ele o assessor recusa a mensagem. Se trocar o código, troque nos dois lugares.
- `OPENAI_API_KEY`: liga a IA e a transcrição de áudio.
- `PASTOR_NOME`: nome do pastor atendido (ex.: `Eduardo`), usado nas saudações e no resumo diário.
- `GOOGLE_PLANILHA_ID`: planilha que recebe uma linha por ganho/gasto anotado.
- `DOLAR_BRL` (opcional): cotação para o custo da IA aparecer também em reais.
- `RESUMO_DIARIO_HORA`: hora do resumo e da lista de aniversariantes (padrão 06:30; se o PC estiver dormindo, sai ao acordar, até 14h).

Depois de editar o `.env`, rode `docker compose up -d app` para aplicar.

## No WhatsApp (grupo Meu Assessor)

- `status`: situação do sistema · `automações`: o que roda sozinho · `custo da IA`: gasto do dia e do mês
- `ajuda`: comandos disponíveis
- `conectar agenda`: link para ligar a Google Agenda (abra no PC do assessor)
- `resumo`: agenda de hoje · `rotina`: ver ou colocar a rotina semanal na agenda
- "o que tenho amanhã?", "organize minha semana", "marca reunião quinta às 15h" (pede confirmação)
- "gastei 30 de gasolina", "recebi o salário, 5 mil" (vai pra planilha) · "quanto gastei esse mês?"
- `aniversariantes` / `aniversariantes da semana` · `enviar 1 2` / `enviar todos` / `pular 2` /
  `mudar 1: texto` / `usar 3a` — nenhuma felicitação sai sem o comando do pastor
- PDF da agenda da ANP no grupo · `agenda anp` · `revisar anp` · `validar 12` / `ignorar 13`
- igrejas e distrito: "como está Sertaneja?", "visão geral do distrito", "anciãos de Uraí"
- indicadores do Power BI: "quantos dizimistas em Uraí?", "comunhão do distrito", "como ficou o boletim"
- fidelidade (🔒): "fidelidade de Uraí", "dizimistas recorrentes, sazonais e pontuais", "a Maria dizima?";
  de uma pessoa, mês a mês com o valor quando o relatório mensal do ACMS foi importado
  (`docker compose exec app python -m assessor.mordomia.contribuicoes /app/dados/acms/<arquivo> --tipo=dizimo`)
- Escola Sabatina: "presença na ES por igreja", "o Pedro vem à ES?" (🔒), "quem devo reclassificar"
- visitas e estudos: "visitei a família Silva hoje", "quem está sem visita em Sertaneja"
- 🗳️ Comissão de nomeações: "nomeações", "nomeações de Sertaneja" (resumo; no app, quadro completo, fidelidade
  dos líderes 🔒 e a Relação de Oficiais em PDF já preenchida com os ocupantes atuais)
- 🎯 Comissão Intencional (7Mount): "comissão intencional", "comissão intencional de Sertaneja", "... de março",
  "... plano anual", "... em PDF" (a pauta do mês pela agenda anual, já preenchida com o que o assessor tem; o que
  falta fica marcado para a comissão; detalhes em `docs/comissao-intencional.md`)
- 📘 Meu Secretário (especialista no Manual da Igreja): "Meu secretário, grupo pode ter diaconisa?", "o que o manual
  diz sobre transferência?" (resposta com a página; também na aba do app); "manual comissão de nomeações" = só trechos
- itinerário: "meu itinerário de novembro", "itinerário da semana que vem" (por semana e dia)
- alertas: "alertas", "alertas de Sertaneja" (curtos: uma linha por tipo; o detalhe fica no app) ·
  "desligar alerta de queda" / "ligar todos os alertas"
- relatório em PDF: "relatório do distrito em PDF", "relatório de Sertaneja em PDF" (o arquivo chega no grupo;
  só números agregados, pode encaminhar). No aplicativo: botão "Exportar PDF" no painel e na ficha da igreja
- qualquer pergunta, por texto ou áudio

Respostas com 🔒 são de uma pessoa só (a pedida), ficam fora do histórico enviado à IA e entram na auditoria.

## Leitura mensal dos indicadores

No dia em que o Power BI atualiza (C1S1 ~dia 9, Integrados ~dia 16), o assessor avisa no grupo. A leitura é feita
com o pastor no navegador do Claude (skill `ler-indicadores`). O comando
`python -m assessor.indicadores.leituras <arquivo>.json` mostra só a **prévia** (nada é gravado nem enviado);
com o ok do pastor, `... --gravar` grava e `... --gravar --enviar` grava e manda o resumo ao grupo
(`--enviar` sozinho é recusado).
Fidelidade (ACMS) e Escola Sabatina (Minha ES) entram pelos comandos de importação descritos na skill.

## Cadastro de membros (ACMS)

Coloque a exportação em `app/dados/acms/` (pasta fora do Git) e rode dentro do container:

```bash
docker compose exec app python -m assessor.pastoral.importar_acms /app/dados/acms/contatos-acms.csv
```

Sem `--gravar` só mostra os totais. Reimportar atualiza, não duplica e não apaga ninguém.
Depois, para ligar cada pessoa ao WhatsApp certo (variações do telefone + seus contatos salvos):

```bash
docker compose exec app python -m assessor.pastoral.contatos
```

Também mostra a prévia antes; `--gravar` grava. O telefone do ACMS nunca é alterado.

## Ambiente Python e validação de desenvolvimento

O ambiente desta versão usa **Python 3.14.10**. As dependências diretas ficam em `app/requirements.txt`;
o Docker instala o conjunto completo fixado em `app/requirements.lock`.

Para validar sem usar o Compose, o `.env`, as integrações reais ou o banco do pastor:

```powershell
python scripts/validar-python314.py
```

Requer Docker e Git. O roteiro monta um contexto só com fontes, executa os testes sem rede externa e cria um
PostgreSQL descartável em rede interna, sem portas publicadas ou volumes persistentes. Ao terminar, remove
somente os recursos que criou. Não executa migrações. Detalhes, auditoria e limites em
[`docs/validacao-python314.md`](docs/validacao-python314.md).

## Estrutura

```
app/                 backend Python (FastAPI)
  assessor/          código: canais, ia, agentes, indicadores, mordomia, pastoral, processamento, modelos
                     (consultas em duas partes: dados_* e o texto do WhatsApp em *_whatsapp.py)
  alembic/           migrações do banco
  tests/             testes automatizados
  dados/             importações, documentos e cópias do banco (fora do Git)
docs/ARQUITETURA.md  arquitetura e decisões
docs/indicadores/    estudos do Power BI, 7Mount, ACMS e Minha ES
n8n/                 modelos dos fluxos n8n (sem segredos)
docs/historico/      planilha-mestre do plano antigo e o gerador dela (só consulta)
```
