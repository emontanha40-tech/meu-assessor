# Evolução para 100 pastores — atualização do ciclo de 05/11/2026

Este plano atualiza o diagnóstico em `plano-tecnico-100-pastores.md` sem substituir
o documento anterior. O monólito modular continua sendo a decisão. A beta real continua
individual; cenários com mais usuários são exclusivamente fictícios e isolados.

## Estado comprovado e fronteiras ainda ausentes

- Implementado: contexto imutável, identidade pelo token, controles de propriedade de
  sessões e contenção de consultas HTTP globais se houver mais de um usuário ativo.
- Neste ciclo: expiração no limite exato, recusa consistente de contexto inválido,
  consumo condicional de confirmação e diagnóstico sem corpo da exceção nos caminhos
  externos de processamento e automações tratados.
- Não implementado: tenant nos registros, RLS, vínculo permanente do dono, autorização
  de remetente WhatsApp, contexto nos importadores, inbox/outbox e scheduler distribuído.
- Ainda não homologado: carga de 100 pastores, migrações, restauração, concorrência real
  de TOTP e automações entre processos. Uma confirmação consumida pode perder o efeito
  externo em uma queda; impedir duplicação não equivale a retomar processamento.

## Etapas pequenas e critérios para avançar

| Etapa | Entrega | Critério |
|---|---|---|
| 1 — exclusividade | Vínculo explícito do proprietário; sessão/usuário ativo; proteção da criação de acesso | Identidade ambígua recusada, nenhum segundo usuário real habilitado; não escolher primeiro cadastro |
| 2 — canais e fronteiras | Contexto servidor aplicado ao adaptador WhatsApp, ferramentas e importadores | Instância, remetente e destino conferidos antes de armazenar ou chamar IA; CLI sem contexto recusada |
| 3 — expansão de esquema | Tenant e propriedade nas 33 tabelas, arquivos e credenciais; preenchimento com manifesto | IDs e cifras preservados; zero órfãos não classificados; FKs compostas e unicidades validadas em banco fictício |
| 4 — defesa PostgreSQL | Papel limitado, RLS de leitura/escrita, contexto por transação | SQL direto, joins e pool A→B→sem contexto sem vazamento; papel comum não executa DDL/TRUNCATE |
| 5 — processamento durável | Inbox/outbox, workers do mesmo código, scheduler coordenado | Aceite só após persistir trabalho; reinício em cada fronteira sem perda silenciosa; resultado externo incerto reconciliado |
| 6 — operação | Métricas, orçamento reservado de IA, backup/restauração e incidentes | Sem conteúdo pastoral na telemetria; quotas concorrentes; restauração completa ensaiada |
| 7 — capacidade | 100 tenants e cargas inteiramente sintéticas | Metas abaixo medidas, revisão de segurança concluída, nenhuma ativação real automática |

As etapas 3 e 4 exigem autorização própria antes de alterar estrutura ou políticas do banco.
Antes de introduzir revisões ativas, separar migração da inicialização: o Dockerfile atual
executa Alembic no startup padrão. Nenhuma revisão foi criada neste ciclo.

## Isolamento pastoral e importadores

Tenant é o espaço privado, não o nome do pastor nem do distrito. Manter OrgUnidade,
Igreja e Membro; não duplicar banco por pastor. Dados sem igreja também recebem tenant.
Organização em comum não autoriza acesso entre pastores. Mudança de distrito não transfere
automaticamente notas privadas ao sucessor.

Adaptar buscas por nome em `comum.py`, consultas `dados_*`, importadores de ACMS, indicadores,
fidelidade, contribuições e presença. Deduplicação e atualização devem ser limitadas ao
tenant; homônimos continuam exigindo desambiguação. A chave de membro hoje global e a
confirmação hoje global são limitações explicitamente caracterizadas pelos testes.

Arquivos ficam em namespace por tenant, com autorização nos metadados e no download.
Hash de arquivo não é autorização. Tokens OAuth pertencem ao tenant/usuário e seu estado
temporário tem sessão, prazo e consumo único. Preservar as chaves atuais e planejar rotação
posteriormente, sem alterá-las durante testes ou preparação.

## WhatsApp, filas e efeitos externos

Manter a interface Canal e a Evolution atual enquanto houver homologação. A interface
precisa expor identidade do remetente e vínculo de instância; grupo permitido sozinho não
comprova ser o proprietário. Não resolver número/LID por semelhança.

Usar PostgreSQL como primeira fila durável evita um novo serviço só para fila. Workers
fazem claim transacional com lease, tentativas limitadas, atraso progressivo e justiça
entre tenants. Ordenar ações por conversa quando necessário. Redis só entra como cache
ou limitador quando medido; n8n permanece periférico, sem segundo cérebro.

Registrar a intenção do efeito externo em outbox. Sem chave idempotente do provedor,
timeout após envio precisa de reconciliação ou revisão, não repetição cega. Não prometer
entrega exatamente uma vez. A atualização condicional de confirmação feita neste ciclo
reduz repetição do executor, mas não substitui essa arquitetura.

## Testes de carga e monitoramento

Hipótese inicial de ensaio, a revisar com métricas da beta: 100 tenants, 50 mil membros no
total, 100 sessões autenticadas e 20 consultas/s por 30 minutos. Incluir um tenant ruidoso,
100 tarefas da manhã, mídias dentro do limite e provedores substituídos por simuladores
lentos/indisponíveis. Testar crescimento do histórico além do cadastro inicial.

Metas propostas, ainda não alcançadas por benchmark:

- Zero vazamento entre tenants em API, canal, arquivos, cache, IA e importação.
- p95 abaixo de 500 ms e p99 abaixo de 1,5 s nas consultas previamente definidas.
- p95 abaixo de 1 s para aceite durável de webhook, sem esperar a IA.
- Zero trabalho aceito perdido em reinício; efeitos incertos ficam identificados.
- Reserva total de conexões documentada por processo, com margem para backup e manutenção.
- Progresso dos demais tenants durante saturação de um deles.
- RPO alvo de 15 minutos e RTO de 4 horas, dependentes de recuperação testada; o dump
  diário atual não comprova essas metas.

Medir tamanho/idade da fila, duração por operação, taxa de falha, retries, ambiguidades de
entrega, uso/custo de IA, locks, conexões, CPU/memória e idade da última cópia restaurada.
Correlacionar por identificador técnico; não usar nomes, mensagens, telefones ou prompts
como labels. Os caminhos de erro tratados agora guardam classe e mensagem fixa, sem
traceback: futura investigação deve usar códigos e contexto técnico seguro. Registros
antigos e outros pontos de log não foram limpos nem integralmente sanitizados.

## Estimativa de custo por usuário — simulação, não cotação

Não foram consultadas faturas, chaves ou dados reais, nem contratada infraestrutura.
Os preços abaixo são somente os valores de referência hoje codificados em
`app/assessor/ia/custos.py`, não preços comerciais atuais verificados. Modelos e preços
precisam de confirmação com o provedor antes de qualquer orçamento ou lançamento.

Hipótese: 30 pedidos que usam IA por dia durante 30 dias, total de 6 mil tokens de entrada
e 1,5 mil de saída por pedido, somando todas as voltas/ferramentas. São 900 pedidos,
5,4 milhões de tokens de entrada e 1,35 milhão de saída por mês. Comandos determinísticos
não entram nessa conta. Não assumir que a pergunta equivale a uma única chamada.

| Cenário simulado | Referência de entrada/saída por milhão | IA por pastor/mês |
|---|---|---:|
| Apenas caminho leve | US$ 0,15 / US$ 0,60 | US$ 1,62 |
| Apenas caminho forte | US$ 4,00 / US$ 20,00 | US$ 48,60 |
| Hipótese de 80% leve e 20% forte | Combinação dos dois anteriores | US$ 11,02 |

A combinação é uma hipótese de orçamento, não roteamento implementado ou autorizado.
O cenário forte ultrapassa o teto de referência de US$ 25/mês; o fallback atual não é um
limite global rígido, pois ainda pode chamar IA paga. Reservar orçamento antes da chamada
é uma entrega necessária. Modelo sem preço conhecido não pode ser contabilizado como zero.

Extras hipotéticos pela mesma tabela: 100 minutos de áudio = US$ 0,60; 100 pesquisas =
US$ 1,00. Imagens precisam de medição de tokens; cache, retries e documentos alteram o uso.

Fórmula: custo por usuário = IA + áudio/pesquisa + armazenamento/tráfego variável + F/N,
onde F é o custo fixo mensal medido e N o número real de usuários atendidos. Se, apenas
como exemplo aritmético, F fosse US$ 100–300 e N=100, o rateio seria US$ 1–3; somado ao
cenário misto e extras acima, US$ 13,62–15,62 por usuário/mês, antes dos itens omitidos.
Com N=1, o mesmo rateio seria US$ 100–300, não US$ 1–3. Não há promessa de máquina suficiente
por esse preço. Tributos, suporte, meios de pagamento, armazenamento e tráfego adicionais
não estão incluídos; não usar a simulação como preço de venda.

## Aprovação do beta privado

O beta permanece exclusivamente do proprietário. Para homologar sua continuidade técnica:
regressão pastoral aprovada, usuário ativo e sessão válidos, recusas genéricas de identidade,
ações com confirmação, segredos fora dos arquivos versionáveis e backup restaurado em teste.
Revisar os riscos residuais antes de qualquer hospedagem.

Para futura abertura: vínculo permanente do dono, isolamento integral comprovado com dois
tenants e carga de 100, privilégios separados, recuperação ensaiada, orçamento de IA,
revisão de segurança e requisitos institucionais/privacidade aprovados. Só então decisão
explícita do proprietário sobre cada ativação. Nenhum teste libera uma conta real.
