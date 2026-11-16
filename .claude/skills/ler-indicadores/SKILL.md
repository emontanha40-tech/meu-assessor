---
name: ler-indicadores
description: Roteiro da leitura mensal dos indicadores oficiais (Power BI C1S1 e Integrados na Missão, 7Mount e ACMS) feita junto com o pastor no navegador do Claude. Use quando o pastor disser "vamos ler os indicadores", "chegou o boletim", "atualizou o Power BI" ou parecido.
---

# Leitura mensal dos indicadores (com o pastor presente)

Regras:
- Responder sempre em português do Brasil.
- **O pastor faz os logins.** Nunca digitar senha, nunca guardar senha, nunca rodar esta leitura sem ele.
- Só leitura nos sistemas oficiais: não alterar nada no Power BI, ACMS ou 7Mount.

## 1. Conferir as sessões no navegador do Claude
Abrir cada página e ver se já está logado. Se pedir login, avisar o pastor e esperar.

| Sistema | Página |
|---|---|
| Power BI — C1S1 Visão Geral | https://app.powerbi.com/groups/me/apps/be146e12-ff83-4924-83df-45f89ea5761a/reports/838cc775-46eb-4c59-a0c4-e2900f49cc9e/230d96986c10a9d601c9?experience=power-bi |
| Power BI — C1S1 Tabela Indicadores (por igreja) | https://app.powerbi.com/groups/me/apps/be146e12-ff83-4924-83df-45f89ea5761a/reports/838cc775-46eb-4c59-a0c4-e2900f49cc9e/e4de40ec61d063d90791?experience=power-bi |
| Power BI — Integrados na Missão Visão Geral | https://app.powerbi.com/groups/me/apps/be146e12-ff83-4924-83df-45f89ea5761a/reports/f81750c6-3094-470b-bed5-29278680c564/0ef43020db0dc84a7a12?experience=power-bi |
| Power BI — Integrados 7Mount | https://app.powerbi.com/groups/me/apps/be146e12-ff83-4924-83df-45f89ea5761a/reports/f81750c6-3094-470b-bed5-29278680c564/d21f92c7271f33d347ef?experience=power-bi |
| 7Mount | https://7mount.org/login |
| ACMS | https://www.acmsnet.org (painel: /Dashboard; a sessão abre numa igreja por vez — trocar a igreja no seletor) |
| Outlook (confirmar o e-mail "Subscription for Boletim…") | https://outlook.office.com/mail/ |
| Minha ES (Escola Sabatina) | https://es.minhaes.org/relatorios_mensais (Diagnóstico mensal; login pelo authenticator.usb.org.br) |
| ACMS — Fidelidade da Igreja | https://www.acmsnet.org/Report/SpiritualDiagnostic/SpiritualDiagnosticReports (dízimo, 4 vezes, "Quantidade por Igreja", distrito; sai em PDF numa janela) |
| ACMS — Valores mês a mês (🔒) | https://www.acmsnet.org/report/entrysummary/annualreportofdonors (ver o roteiro abaixo) |

### Valores mensais de dízimo e oferta (🔒, com o pastor logado)
Relatório "Relatório Anual de Dizimistas e Ofertantes" (Entradas). Para CADA igreja (trocar no seletor do canto,
"Alterar Entidade"), gerar dois arquivos com **Exportar para Excel** marcado e Período = mês atual:
1. só **1-Dízimo** marcado → `app/dados/acms/contribuicoes/<igreja>-dizimo-AAAA-MM.xlsx`;
2. todas as categorias **menos** 1-Dízimo, 60 e 61 (subvenções de dízimo) → `<igreja>-oferta-AAAA-MM.xlsx`.
O download chega em Downloads como `.tmp` (é Excel: começa com "PK"); mover e renomear. Conferir a coluna
"Nome da Igreja" de cada arquivo. Importar: `python -m assessor.mordomia.contribuicoes <arquivo> --tipo=dizimo|oferta
--periodo=AAAA-MM` (M01…M12 = 12 meses até o Período). **Nunca imprimir valores**: conferir só contagens; para ver o
formato de uma resposta, trocar todos os dígitos por "#". O "Tipo" do relatório é o tipo de PESSOA (1 = membro),
não a categoria.

No Outlook, a regra "Meu Assessor - destacar boletins Power BI" (criada em 24/10/2026) fixa no topo, sinaliza
(Hoje) e marca como importância Alta todo e-mail com "Meu Assessor -" no corpo (as assinaturas do Power BI).
Anotar a data de chegada de cada e-mail para confirmar o ciclo de atualização (C1S1 ~dia 9, Integrados ~dia 16).

## 2. Ler
- Conferir no topo "Dados atualizados em" e o filtro Período = "Mês fechado".
- **C1S1 Visão Geral:** pontos, monte, nível, variação no mês/12m; para cada um dos 12 indicadores: %, pessoas,
  pontos, meta, crescimento. Os rótulos com códigos e definições ficam em `aria-label`.
- **C1S1 Tabela Indicadores:** precisa de viewport largo (1440×900) e rolar a tabela para a direita, juntando as
  colunas por `aria-colindex` até a última (63). Uma linha por igreja: membros, monte, nível, pontos gerais,
  e (valor, pessoas, crescimento, pontos) para cada indicador.
- **Integrados:** Visão Geral (6 indicadores com pontos) e página 7Mount (nível e variação por igreja); valores
  por igreja nas páginas de cada indicador (gráfico "Detalhamento").
- **7Mount:** quando houver acesso, ler o equivalente e anotar as diferenças em relação ao Power BI.
- **ACMS** (acmsnet.org), menus úteis:
  - Membro → Pesquisar; Classificação (GER); Transferência — cadastro e situação.
  - Relatórios → Membro (Membros, Famílias, Estatísticas, Atualização de Membros); Igreja (Movimento, Análise de
    Movimentos); Departamentos (Oficiais de Igreja); Relatório Integrado; Escola Sabatina (Estatística, Cartão de
    Apontamentos); Pequenos Grupos.
  - Financeiro → Fidelidade (Extrato do Dizimista e Ofertante, Fidelidade da Igreja); Relatório Anual de
    Dizimistas e Ofertantes. **Dado financeiro individual: nunca colar em prompt de IA nem em documento do
    projeto; só para o módulo restrito de mordomia, quando ele existir.**
  - O painel inicial mostra saldos de caixa e bancos: não copiar.

## 3. Gravar e mandar
1. Montar `app/dados/indicadores/AAAA-MM-c1s1.json` e `AAAA-MM-bim.json` no formato de
   `assessor/indicadores/leituras.py` (o mês é o mês fechado). Só números lidos; nada estimado.
2. Prévia primeiro (não grava nem envia): `docker compose exec -T app python -m assessor.indicadores.leituras /app/dados/indicadores/<arquivo>.json`.
   Mostrar o resumo ao pastor e, **com o ok dele**, gravar (`... <arquivo>.json --gravar`). Só com autorização
   específica para enviar ao grupo: `... <arquivo>.json --gravar --enviar` (`--enviar` sozinho é recusado).
3. Se houver CSV novo do ACMS: importar com `--referencia=AAAA-MM-DD` (o histórico de mudanças fica guardado).
4. Fidelidade (dízimo e, se quiser, oferta): no ACMS, "Fidelidade da Igreja" → período = mês fechado, 4 vezes,
   "Nome de Membros", Excel, Mostrar Todo Distrito. O arquivo cai em Downloads; mover para `app/dados/acms/` e:
   `docker compose exec -T app python -m assessor.mordomia.fidelidade /app/dados/acms/<arquivo>.xlsx --periodo=AAAA-MM [--tipo=oferta]`
   (grava só os meses com lançamento; valores do Excel são ignorados). Nunca colar nomes ou valores em documento.
5. Escola Sabatina: no Minha ES, Relatórios → Presença → mês fechado → "Exporta para o Excel". O botão tenta abrir
   aba nova (o navegador bloqueia): montar o endereço `/relatorio_presenca_excel?...` a partir do formulário e
   abrir na própria aba; o arquivo cai em Downloads. Mover para `app/dados/es/` e:
   `docker compose exec -T app python -m assessor.pastoral.escola_sabatina /app/dados/es/<arquivo>.xls --periodo=AAAA-MM "--igreja=Cornélio Procópio"`
   (a conta do pastor no Minha ES abre só Cornélio Procópio).
4. Atualizar `docs/indicadores/` se aparecer indicador novo, mudança de fórmula ou de meta.
