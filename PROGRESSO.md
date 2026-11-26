# Progresso — Meu Assessor

## Preparação do ambiente
Instruções comuns preparadas em 15/11/2026. Nenhuma funcionalidade foi implementada ou homologada nesta instalação.

## Tarefa atual
Definir uma missão pequena com critério de pronto a partir do estado real do projeto.

## Evidências e pendências
- ✅ Contexto, branch e hook verificados por sessão isolada autorizada
- ✅ Consulta Git (status, branch, log) autorizada e concluída
- ✅ Alterações locais em AGENTS.md e CLAUDE.md preservadas
- ❌ Testes, backup externo e custos ainda não verificados por esta preparação
- ❌ Serviços e dados reais não acessados (proteção do Guardião ativa)
- ❌ Nenhum comando "diagnostico_completo" implementado ou necessário

## Etapa 16/11/2026 — cobertura do ACMS e "novos na fé"
**Objetivo:** catalogar as consultas do ACMS acessíveis ao perfil do pastor, comparar com o Meu Assessor e entregar
a menor consulta que responde "quais são os novos na fé desta igreja?".

**Mudanças (nada commitado):**
- `docs/ACMS-CATALOGO-COBERTURA.md`: catálogo (menus, relatórios, filtros, formatos), cobertura × lacunas e desenho.
- `app/assessor/pastoral/novos_na_fe.py` e `novos_na_fe_whatsapp.py`: consulta por igreja/distrito, fonte e lacunas.
- Ferramenta `novos_na_fe` (`ia/ferramentas.py`), rota `GET /api/v1/novos-na-fe` (`api/rotas.py`), chave
  `novos_na_fe` na ficha da igreja e coluna na visão do distrito (`indicadores/painel.py`).
- `app/tests/test_novos_na_fe.py`: testes com dados fictícios.

**Verificações:**
- ✅ Levantamento no ACMS só por leitura de menus e formulários (nada gerado, baixado ou copiado).
- ✅ Sintaxe dos 6 arquivos alterados/criados conferida (análise estática).
- ✅ **`testes python314` executado em 16/11/2026** (Guardião, ambiente limpo, Docker descartável): build e
  `pip check` aprovados; suíte geral **579 aprovados, 19 pulados, 0 falhas**; integrações PostgreSQL **19 aprovadas**;
  recursos descartáveis removidos. O log não lista teste por teste, então os 18 de `test_novos_na_fe.py` estão
  incluídos na suíte, mas não individualizados.
- ✅ Os 18 testes de novos na fé estão entre os 579 aprovados: a contagem estática (análise do código) dá 579 com
  o arquivo e 561 sem ele. Não foi repetida a execução.
- ✅ Origem do `contatos-acms.csv`: não documentada; metadados indicam montagem às 13:03 de 24/10/2026, após três
  exportações do ACMS (indício, não prova). Código de membro do ACMS existe, mas sem documentação de formato,
  unicidade ou estabilidade: `id_oficial` segue vazio.
- ⚠️ A 1ª chamada ao Guardião foi recusada por `SSH_AUTH_SOCK` herdado; foi refeita com ambiente explícito limpo.
- ❌ Não validado contra o ACMS real (exigiria gerar relatório com nomes).

**Limitações:** usa só a Data de Batismo (não separa batismo, rebatismo e profissão de fé); janela de hoje para trás,
não "mês fechado" do Power BI; texto do WhatsApp da ficha não alterado.

**Competência outubro/2026 (leitura dos indicadores):** BIM lido (atualizado em 11/11/26), prévia fora do projeto;
C1S1 ainda publica setembro (09/10/26); Minha ES e ACMS aguardam autorização para baixar arquivos.

**Passo 1 — novos na fé × classificação GER (16/11/2026):** `dados_novos_na_fe(..., classificacao)` filtra pelo valor
EXATO do cadastro (valor inexistente é recusado, listando os existentes), traz contagem por classificação em cada
igreja e no distrito, e lacuna para novos sem classificação. Ferramenta, rota e texto do WhatsApp atualizados;
`_classificacao` agora prefere o nome inteiro ("frequentes" = "1. Frequente", não "2. Não frequente").
✅ `testes python314`: **590 aprovados** (579 + 11 novos), 19 pulados, 0 falhas; 19 integrações PostgreSQL aprovadas.
Total em `test_novos_na_fe.py`: 29 testes.

**`leituras.py` com prévia por padrão (16/11/2026):** o comando de terminal agora só mostra a prévia (calcula e faz
rollback); `--gravar` persiste; `--enviar` só com `--gravar` e só depois de gravar com sucesso (códigos de saída:
0 ok, 1 erro sem efeito, 2 uso errado, 3 gravado com envio falho). `leituras.gravar()` (biblioteca usada por 11
arquivos de teste e pelo `demo/semear.py`) **não mudou**. README, skill `ler-indicadores` e doc 03 atualizados.
✅ `testes python314`: **601 aprovados** (590 + 11 novos em `tests/test_leituras_cli.py`), 19 pulados, 0 falhas; 19
integrações PostgreSQL aprovadas (contagem estática 601 = log real 601). ✅ Assinaturas do Power BI **verificadas
em 16/11/2026**: as duas existem e estão **ativadas** (frequência: a cada atualização, no máximo 1 por dia, desde
24/10). Falha não explicada: o BIM atualizou em 11/11 e **nenhum e-mail chegou**; o C1S1 não atualizou desde 09/10
(ausência esperada). Detalhes e como restaurar em `docs/AUDITORIA-ATUALIZACAO-POR-EMAIL.md` §7.

**Auditoria da atualização por e-mail:** `docs/AUDITORIA-ATUALIZACAO-POR-EMAIL.md` (só metadados; nada baixado).

## Próximo passo
1. (feito) Rodar `testes python314`. Falta rodar com `-v` para individualizar os 18 testes, se quiser.
2. Validar a lista de uma igreja contra o relatório Membro/Movimento do ACMS (autorização para gerar com nomes).
3. Documentar como o `contatos-acms.csv` é gerado; depois, importador de Movimento (com prévia).
4. Competência outubro/2026: aguardar C1S1; decidir os downloads da Minha ES e do ACMS.
