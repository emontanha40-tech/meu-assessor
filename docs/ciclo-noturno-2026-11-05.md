# Ciclo noturno de engenharia — 05/11/2026

Execução iniciada às 03h08 de Brasília e encerrada após concluir o escopo local permitido,
antes das 10h. Não houve trabalho agendado para continuar depois do relatório.
Branch `dev/python-3.14.10`, commit-base `cea874f`. Nenhum commit foi realizado.

## Preservação e segurança

Os 22 arquivos pendentes no início foram copiados integralmente para uma pasta temporária
local, com manifesto SHA-256 e registro dos commits de HEAD e main:
`/private/tmp/ma-ciclo-noturno-mgnf8gem/preservado/`.
Esse diretório contém apenas os arquivos de código/configuração/documentação pendentes,
sem `.env`, dados pastorais ou credenciais. Não substitui backup permanente do produto.

As proteções foram validadas pelo guardião: raiz física, diretório Git, branch, ambiente
explícito e conteúdo/execução do pre-push. O hook real foi comparado à fonte sem alteração.
Os testes locais verificam bloqueios de contexto, comandos destrutivos, main e refspecs.
O sandbox, os hooks e as configurações globais não foram alterados.

O único arquivo que já estava pendente e recebeu alteração adicional neste ciclo foi
`app/assessor/api/acesso.py`: preservados os controles anteriores, com correção de limite
de expiração e tipo de contexto. Os demais 21 conteúdos preexistentes foram preservados.
Nenhum arquivo foi descartado. Os modelos e as revisões Alembic não foram modificados.

## Arquivos desta entrega

Modificados:

- `app/assessor/api/acesso.py` — expiração e recusa de contexto inválido.
- `app/assessor/confirmacoes.py` — limite inclusivo de expiração e consumo condicional.
- `app/assessor/agentes/coordenador.py` — uso do consumo antes de executar a ação, inclusive PDF de comprovante.
- `app/assessor/seguranca.py` — descrição de falha sem corpo da exceção.
- `app/assessor/processamento.py` — sanitização de erro principal e falha do aviso.
- `app/assessor/automacoes.py` — diagnóstico de falha sem traceback/conteúdo externo.
- `app/tests/test_processamento.py` e `test_automacoes.py` — duas expectativas antigas
  ajustadas para o novo contrato de diagnóstico, mantendo os demais critérios.

Criados:

- `app/tests/test_ciclo_noturno_autorizacao.py` — 16 casos.
- `app/tests/test_ciclo_noturno_confiabilidade.py` — 12 casos.
- `app/tests/test_ciclo_noturno_dados.py` — sete casos.
- `app/tests/integracao/test_ciclo_noturno_postgres.py` — três casos preparados, não executados.
- `docs/plano-evolucao-100-pastores.md` — evolução, critérios e simulação de custos.
- Este relatório.

## Falhas reproduzidas, causa e correção

| Problema | Causa | Correção pequena | Tentativas |
|---|---|---|---:|
| Sessão aceita no limite exato de expiração | Comparação `>` em vez de `>=` | Expirar ao completar o prazo ocioso ou máximo | 1 |
| Contexto inválido gerava AttributeError | Helper acessava atributos antes de conferir o tipo | Recusa genérica AcessoNegado antes da consulta | 1 |
| Confirmação válida no instante exato do vencimento | Comparação `<` em vez de `<=` | Vencimento inclusivo | 1 |
| Confirmação repetida/recusada/expirada podia executar novamente pelo executor interno | Atualização incondicional de estado | UPDATE condicionado a pendente e prazo válido; executor só roda se uma linha foi consumida | 1 |
| Exceção do processamento e falha do aviso podiam expor conteúdo | repr/traceback e log.exception | Registro com classe e mensagem fixa; nenhum corpo ou cadeia da exceção nesses caminhos | 1 |
| Falha de automação podia expor conteúdo em banco e aviso | Mensagem e traceback externos persistidos | Descrição segura compartilhada nos registros e avisos de falha | 1 |

Uma falha adicional era do próprio teste: HTTPX não aceita texto Unicode arbitrário em
header str. O caso passou a enviar bytes, exercitando a recusa pelo aplicativo.
Esse ajuste não é contado como bug do produto. Nenhum problema exigiu três tentativas.

O consumo condicional utiliza colunas existentes e commit antes do executor. Uma segunda
tentativa com objeto ORM antigo não reexecuta a ação nos testes locais. Isso não comprova
concorrência distribuída, entrega exatamente uma vez ou recuperação do efeito após queda.

## Testes executados

Entrada protegida:

```zsh
python3 -B scripts/ma.py --ambiente testes testes protecao
```

| Execução | Resultado |
|---|---|
| Primeira regressão com novos contratos | 12 falhas, 457 aprovados, 16 pulados |
| Após as correções | 469 aprovados, 16 pulados |
| Após os testes adicionais de dados e snapshots | **478 aprovados, 19 pulados** |
| Conjunto de proteção na execução final | **24 aprovados**, incluindo a ponte da regressão |
| Verificação de espaços e sintaxe shell | Aprovadas |

Python local 3.13.17, SQLite exclusivamente em memória, diretórios temporários próprios,
credenciais fictícias e rede bloqueada pelo executor antes de importar a aplicação.
Foram adicionados 35 casos locais e três casos PostgreSQL. Não somar a ponte nem execuções
repetidas como testes independentes. O resultado final não tem falhas na suíte executada.

Os 19 testes pulados são de PostgreSQL: 16 preexistentes e três novos. A tentativa protegida
de Python 3.14.10/PostgreSQL descartável parou no acesso ao socket Docker antes do build.
Não houve container, rede ou banco criado por essa tentativa. Conforme a instrução do
ciclo, o bloqueio foi registrado sem elevação, sem contorno e sem pedir aprovação noturna.
O resultado Python 3.14/PostgreSQL do ciclo anterior não homologa as correções deste ciclo.

## Qualidade dos dados e confiabilidade

Os testes sintéticos verificaram FKs em SQLite com fiscalização explicitamente ativada,
ausência de fonte sem inventar indicadores, zero diferente de campo ausente, fonte/período,
reimportação de indicador sem duplicação, ambiguidade de igrejas homônimas, soma decimal
cifrada e reimportação financeira sem dobrar o registro mensal. Não foram alteradas regras
pastorais, fórmulas, modelos ou valores reais.

Também foram verificados tokens inválidos, expiração por HTTP, revogação, repetição de saída,
tentativas entre usuários e ausência de contexto. Webhooks repetidos executam uma vez no
fluxo sequencial testado; falha temporária de automação recupera após o intervalo vigente,
respeitando o limite existente de três tentativas. Nenhuma automação real foi habilitada.

Dois testes são caracterizações explícitas de limitações, não homologações positivas:

- após interrupção entre gravar a mensagem e completar processamento, o mesmo wa_id
  é descartado pela deduplicação e não há retomada durável;
- a chave de membro continua global, mesmo com igrejas em distritos distintos.

## Riscos residuais

1. Dados pastorais ainda não têm tenant/RLS; confirmação ainda é global, sem autor/conversa.
2. Consumo da confirmação não torna efeito externo transacional. Uma queda depois do commit
   pode deixar a ação sem execução e sem retry automático seguro.
3. Webhook em BackgroundTasks não fornece aceite durável; automações ainda não têm claim
   distribuído. Não foram feitos testes de carga ou concorrência entre processos.
4. Sanitização abrange os caminhos de erro tratados, não todos os logs de todos os módulos.
   Logs históricos e conteúdo de entrada não foram apagados, migrados ou reclassificados.
5. A API por usuário único não fixa permanentemente a identidade do proprietário. WhatsApp,
   importadores e credenciais OAuth ainda precisam de contexto autorizado e isolamento.
6. Falta revalidação deste código em Python 3.14.10/PostgreSQL, além de migração e restauração
   homologadas. Nenhum ambiente de produção foi consultado para avaliar seu estado.

## Estado Git e próximas cinco prioridades

O índice permanece sem arquivos preparados; HEAD e main permanecem nos mesmos commits.
As pendências anteriores incluem `.gitignore`, API, contexto autorizado, proteções locais,
VS Code, testes PostgreSQL e documentos. Somam-se as alterações listadas neste relatório.
Nenhuma dessas alterações foi commitada. A cópia temporária permite comparar o estado
anterior deste ciclo sem restaurar ou descartar trabalho.

1. Revalidar o conjunto completo em Python 3.14.10/PostgreSQL descartável quando houver
   permissão para o socket, incluindo consumo condicional de confirmação.
2. Definir vínculo explícito do proprietário e adaptar identidade do remetente WhatsApp,
   sem escolher automaticamente um usuário nem habilitar outro pastor real.
3. Propagar contexto aos importadores e consultas e aprovar o desenho das migrações de tenant/RLS.
4. Projetar e homologar inbox/outbox e coordenação de automações, com recuperação após queda.
5. Implantar orçamento reservado de IA, telemetria segura e ensaio de restauração; só depois
   medir carga sintética de 100 tenants e avaliar abertura do beta.

## Autorizações necessárias e encerramento

Pendente acesso adicional ao Docker para repetir a validação isolada. Migrações estruturais,
vínculo real do dono/canal, mudança de credenciais, qualquer ativação de usuário, contratação,
commit e publicação exigem decisões/autorização próprias. Não foram iniciados.

Não houve acesso a produção, envio externo, leitura/alteração de `.env`, mudança global,
alteração de main, exclusão de dados/volumes/backups ou agentes concorrentes. Os testes
do guardião usam commits apenas em repositórios fictícios temporários; não criam commit
no Meu Assessor. Limpeza automática restringiu-se aos recursos sintéticos dos testes.
O ciclo termina com o escopo local concluído e o bloqueio de homologação registrado.
