# ACMS — Fidelidade da Igreja (dízimo) × Power BI

Leitura em 24/10/2026 no ACMS (acmsnet.org → Financeiro → Fidelidade → Fidelidade da Igreja), sessão do pastor.
Filtros: dízimo · período out/2025–set/2026 (12 meses) · tipo "Quantidade por Igreja" · distrito todo.
**Só quantidades por igreja: nenhum nome e nenhum valor foram lidos.**

## O relatório

O ACMS conta, para cada membro, em quantos dos 12 meses houve dízimo identificado, e agrupa por igreja.

| Igreja | 4 a 12 meses | 1 a 3 | Zero | Total |
|---|---|---|---|---|
| Congonhas | 3 | 2 | 4 | 9 |
| Cornélio Procópio | 79 | 16 | 42 | 137 |
| Nova Fátima | 9 | 3 | 13 | 25 |
| Santa Mariana | 31 | 3 | 19 | 53 |
| Sertaneja | 23 | 8 | 12 | 43 |
| Uraí | 8 | 4 | 2 | 14 |
| Vila Independência | 5 | 3 | 1 | 9 |
| **Distrito** | **158 (54%)** | **39 (13%)** | **93 (33%)** | **290** |

Os mesmos filtros existem para ofertas, para "Nome de Membros" e "Oficiais da Igreja" (lista nominal) e para
qualquer mês desde 11/2016, em tela, PDF ou Excel.

## Cruzamento com o Power BI (C1S1, set/2026)

**Membros engajados** (C1S1) = classificados como **Frequentes** **e** com dízimo em 4 ou mais meses dos últimos 12.

| Igreja | Dízimo 4+ (ACMS) | Engajados (Power BI) | Diferença |
|---|---|---|---|
| Congonhas | 3 | 3 | 0 |
| Nova Fátima | 9 | 9 | 0 |
| Santa Mariana | 31 | 25 | **6** |
| Sertaneja | 23 | 21 | **2** |
| Uraí | 8 | 8 | 0 |
| Vila Independência | 5 | 5 | 0 |
| Cornélio Procópio | 79 | ~59 (130 do distrito − 71 das outras) | **~20** |
| **Distrito** | **158** | **130** | **28** |

**Leitura:** 28 pessoas dizimam com regularidade (4+ meses), mas **não contam como engajadas** porque não estão
classificadas como "Frequente" no ACMS. Se elas de fato frequentam, **atualizar a classificação (GER)** no ACMS
sobe o indicador sem nenhuma mudança real de comportamento: Membros Engajados iria de 45% para até ~54%
(de 647 para ~870 pontos no C1S1). A maior parte está em **Cornélio Procópio (~20)** e **Santa Mariana (6)**.

Outros números úteis:
- **93 membros (33%) sem nenhum dízimo identificado em 12 meses.** Parte pode estar desatualizada no cadastro
  (a transferir, a resgatar), parte dizima sem identificação (doações não vinculadas: 6% no Power BI).
- **39 membros dizimaram de 1 a 3 meses**: estão perto da faixa de 4+, que é a régua do engajamento.

## Lista nominal (gerada em 24/10/2026, uso restrito do pastor)

Relatório "Nome de Membros" (mesmos filtros) baixado em Excel e cruzado com a classificação do ACMS no banco local.
Os nomes **não ficam no Git**: arquivos em `app/dados/acms/` (pasta fora do controle de versão).
- `dizimo-meses-2026-09.csv`: nome, nascimento, igreja e meses com dízimo (sem valores).
- `revisar-classificacao-2026-09.csv`: os dizimistas regulares que não estão como "Frequente".
- O Excel original (`fidelidade-dizimo-4x-2026-09.xlsx`) tem também **valor total, nome da mãe e profissão**:
  guardado só no PC, não usar fora do módulo restrito de mordomia.

Resultado (só totais aqui): **26 dizimistas regulares fora de "Frequente"**
- Cornélio Procópio: 17 (11 "a transferir", 4 "não frequente", 2 "a resgatar")
- Santa Mariana: 6 (5 "não frequente", 1 "a transferir")
- Sertaneja: 3 ("não frequente")
- 1 pessoa do relatório sem par no cadastro importado (nome/nascimento diferente).

Leitura: muitos marcados como **"a transferir"** dizimam 8 a 12 meses por ano na própria igreja e aparecem nas
unidades da Escola Sabatina — a classificação parece desatualizada.
