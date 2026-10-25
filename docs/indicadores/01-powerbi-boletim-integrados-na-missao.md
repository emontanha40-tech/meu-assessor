# Power BI — Boletim Integrados na Missão (app "USB Eclesiástico")

Leitura feita em 24/10/2026 no Power BI da conta do pastor (somente leitura, telas e rótulos de acessibilidade).
Período dos dados: **setembro de 2026 (mês fechado)**. (A capa do app mostra "Dados atualizados em 15/04/26";
a data de atualização de cada relatório ainda precisa ser conferida.)
Os filtros mostram "Todos", mas os números já vêm **restritos ao distrito do pastor** (segurança por linha do
Power BI): total de 287 membros, contra 291 pessoas no cadastro ACMS.

## Onde fica

App **USB Eclesiástico** (União Sul Brasileira, "Integrados na Missão"). Seções do menu:

| Seção | Páginas |
|---|---|
| Boletim Integrados na Missão | Visão Geral, 7Mount, Comunhão Diária, Dizimistas Mês, Ofertantes Mês, Doações Vinculadas, Fidelidade Institucional, Instrutores Bíblicos, Batismos Qualidade, Batismos Quantidade, Batismos Efetivos, Novas Congregações, Presença na ES, Participação na ES, Atualização Estimada, Filhos Não Batizados, Membros, Educação Adventista, Tabelas |
| Boletim C1S1 | Visão Geral, 7Mount C1S1, Batismos (Quantidade, Qualidade, Q×Q, Efetivos, Crescimento), Membros/Líderes/Novas Gerações Engajados, Dizimistas, Ofertantes, Comunhão, Missão, Estudos Bíblicos, Batizando, Ensinando, Participação, Estimativa de Atualização da Secretaria, Fidelidade Institucional, Doações Não Vinculadas, Novas Congregações, Histórico/Tabela Indicadores, Tabela Batismos |
| Boletim Pastoreio | (link externo) |
| Boletim Departamentos | Crianças e Adolescentes, Desbravadores e Aventureiros, Jovens, Mulheres, Mipes, Evangelismo, Mordomia Cristã, Ministerial, Capelania, Alunos |
| Gestão Eclesiástica | — |
| Recolta 2026 / 2025 | Alvo × Alcançado, Recolta por pessoa |
| Maná | Alvo |
| Pesquisa Nomes | Lista, Líderes, Localização |
| Análise Doações | Resumo, Indicadores, Ranking, Tabela Campos, Lista Conferência |

Outros relatórios na conta: DSA – Dízimos e Ofertas, DSA – Ranking 7me, DSA – Aux. Equipamento e Formação
Profissional, Tesouraria USB, ACMS – USB Reports, Evangelismo Distrital – Loanda.

## Códigos das medidas (engenharia reversa)

O relatório expõe o nome interno das medidas DAX nos rótulos dos visuais. Padrão: **`BIM-NN[.s]. <medida>`**
(BIM = Boletim Integrados na Missão). Isso mostra como o modelo está montado:

| Código | Indicador | Medidas encontradas |
|---|---|---|
| BIM-00 | 7Mount (pontuação geral) | Descricao monte e pontuacao · Variacao Mensal Pontuacao Geral Abs · Variacao Anual Pontuacao Geral Abs · Crescimento Medio Geral |
| BIM-01 | Comunhão Diária | Pontos · Comunhão Diária (qtde) · % Comunhão Diária · % Variacao |
| BIM-02 | Dizimistas Mês | Pontos · Dizimistas Mês · % · % Variacao |
| BIM-03 | Ofertantes Mês | Pontos · Ofertantes Mês · % · % Variacao |
| BIM-04 | Instrutores Bíblicos | Pontos · Instrutores Bíblicos · % · % Variacao |
| BIM-05 | Batismos Qualidade | Pontos · Novos Conversos · Batismos Qualidade · % · .1 Novos Conversos Líderes · .2 Missão Novos Conversos · .3 Ofertantes Novos Conversos |
| BIM-06 | Batismos Quantidade | Pontos · Admissões Acum_12M · % · .1 Admissões NG Acum_12M · .2 Admissões Acum. (Ano Atual) · .3 (Ano Passado) |
| BIM-07 | Doações Vinculadas | Doações Totais · % Variacao |
| BIM-08 | Fidelidade Institucional | Colaboradores Adventistas · .1 Recorrentes · .2 Sazonais · .3 Pontuais · .4 Não Dizimistas |
| BIM-09 | Batismos Efetivos | % Variacao |
| BIM-11 | Presença na ES | % Variacao |
| BIM-12 | Participação na ES | % Variacao |
| BIM-13 | Atualização Estimada | % Variacao |
| BIM-14 | Filhos Não Batizados | % Variacao |
| BIM-15 | Membros | Membros · .1 Líderes · .2 NG · .3 NC |
| BIM-16 | Educação Adventista | .1 Adventistas em idade escolar na EA · .2 Alunos adventistas · .3 Bolsistas · .4 Professores |

(BIM-10 não apareceu; provavelmente é Novas Congregações.)

## Os 6 indicadores que dão pontos (cartões principais)

Só estes têm **Pontos** e **Meta**. "Variação" = mesmo mês do ano anterior.

| Indicador | Definição oficial (texto do relatório) | Numerador | Base | Resultado | Meta | Variação | Pontos |
|---|---|---|---|---|---|---|---|
| 🟥 Comunhão Diária | Membros batizados que mantêm comunhão diária (Bíblia, lição da ES e oração), sobre o total de batizados | 119 | 287 | **41%** | 44% | −7,8% | 551 |
| 🟥 Dizimistas Mês | Pessoas (batizadas ou não) que, em média, dizimam de forma **identificada** a cada mês | 133 | 284 (média) | **47%** | 46% | +1,3% | 937 |
| 🟥 Ofertantes Mês | Pessoas (batizadas ou não) que, em média, ofertam de forma identificada a cada mês | 89 | 284 (média) | **31%** | 28% | +0,8% | 761 |
| 🟩 Instrutores Bíblicos | Batizados que relataram, ao menos 1 vez nos últimos 3 meses, estar dando estudos bíblicos | 16 | 287 | **6%** | 9% | +14,3% | 143 |
| 🟩 Batismos Qualidade | Batizados nos últimos 12 meses que dizimaram ao menos 1 vez nos últimos 3 meses **e** frequentam a ES, sobre os batizados nos últimos 12 meses | 2 | 11 | **18%** | 16% | −39,4% | 393 |
| 🟩 Batismos Quantidade | Batismos + rebatismos + profissões de fé nos últimos 12 meses, sobre o total de batizados | 15 | 287 | **5,2%** | 7% | +15,4% | 397 |

Cores do menu: 🟥 = Identidade/fidelidade, 🟩 = Discipulado/missão, ⬜ = indicadores de apoio (sem pontos).

### Recortes de cada indicador (mesma regra aplicada a 3 grupos)

| Indicador | Liderança (base 103) | Novas Gerações (base 53) | Novos Conversos (base 11) |
|---|---|---|---|
| Comunhão Diária | 74 · 72% | 14 · 26% | 4 · 36% |
| Dizimistas Mês | 61 · 61% | 21 · 40% | 3 · 33% |
| Ofertantes Mês | 48 · 48% | 11 · 21% | 0 · 0% |
| Instrutores Bíblicos | 13 · 13% | 4 · 8% | 1 · 9% |

- **Liderança** = oficiais de igreja (103 = 36% dos membros). Na Visão Geral alguns recortes usam "oficiais a partir de 17 anos".
- **Novas Gerações (NG)** = 53 membros. Bate com adolescentes (10–16) 7 + jovens (17–30) 46: **NG = batizados de 10 a 30 anos**.
- **Novos Conversos (NC)** = 11 = batizados nos últimos 12 meses.

### Por igreja (setembro/2026)

| Igreja | Membros | Comunhão | Dizimistas | Ofertantes | Instrutores | Bat. Quant. | Presença ES | Particip. ES | Atualização | 7Mount nível |
|---|---|---|---|---|---|---|---|---|---|---|
| Cornélio Procópio | 135 | 32% | 45% | 31% | 1% | 3,7% | 45% | 57% | 81% | 1 |
| Santa Mariana | 53 | 49% | 53% | 35% | 17% | 1,9% | 55% | 74% | 77% | 3 |
| Sertaneja | 43 | 44% | 46% | 30% | 12% | 7,0% | 66% | 79% | 88% | 4 |
| Nova Fátima | 25 | 76% | 35% | 30% | 0% | 16,0% | 63% | 80% | 92% | 4 |
| Uraí | 14 | 43% | 62% | 29% | 0% | 7,1% | 58% | 50% | 93% | 2 |
| Congonhas | 9 | 67% | 26% | 26% | 0% | 0,0% | 58% | 78% | 89% | 2 |
| Vila Independência | 8 | 0% | 92% | 50% | 0% | 12,5% | 0% | 0% | 100% | 4 |

⚠️ Vila Independência tem 0% em comunhão, presença e participação na ES. Parece **falta de lançamento** (chamada da
ES e quiz não registrados), não falta de vida espiritual. É o ganho mais barato do distrito.

## 7Mount (gamificação)

- Distrito: **Monte Moriá — Nível 3 — 530 pontos**. −99 pontos no mês, −62 em 12 meses, crescimento médio −2,6%.
- Escala de montes (do mais baixo ao topo): **Jordão, Sinai, Nebo, Moriá, Carmelo, Hermom, Sião, Oliveiras, O Topo**.
- Congregações por nível: 1 → Cornélio Procópio; 2 → Congonhas, Uraí; 3 → Santa Mariana; 4 → Nova Fátima, Sertaneja, Vila Independência.
- Variação de pontos no último mês: Sertaneja +24, Uraí +11, Vila Independência 0, Santa Mariana −18, Congonhas −79, Nova Fátima −144, Cornélio Procópio −191.
- Histórico do distrito (out/25 → set/26): 592, 530, 629, 466, 592, 503, 614, 611, 523, 616, 545, 571, 615…

**Ainda não descoberto:** a fórmula que transforma resultado + meta + crescimento em pontos. Os pontos não seguem o
percentual (Dizimistas 47% = 937 pts; Comunhão 41% = 551 pts; Instrutores 6% = 143 pts). Hipótese: pontos
proporcionais a resultado ÷ meta, mais um bônus de crescimento, com teto por indicador. Próximo passo: página
"7Mount C1S1" e "Tabela Indicadores" do Boletim C1S1, e o relatório "DSA – Ranking 7me".

## Indicadores de apoio (sem pontos)

| Indicador | Definição oficial | Resultado | Variação |
|---|---|---|---|
| Doações Vinculadas (BIM-07) | Doações do mês ligadas ao doador certo | 266 doações · 94% vinculadas (histórico 94–99%) | −3,9% |
| Fidelidade Institucional (BIM-08) | Regularidade do dízimo de obreiros e funcionários das instituições (nível Associação) | 529 colaboradores · 63% recorrentes (8–12 meses) · 14% sazonais (4–7) · 8% pontuais (1–3) · 14% não dizimistas | +1,6% em 3 meses |
| Batismos Efetivos (BIM-09) | Batizados nos últimos 12 meses que dizimaram nos últimos 3 meses e frequentam a ES, sobre o **total de membros** | ~1,1% | −33,3% |
| Novas Congregações | Congregações abertas nos últimos 12 meses | nenhuma no período | — |
| Presença na ES (BIM-11) | Matriculados (membros + interessados) que relataram presença, sobre os matriculados | 51% | −0,6% |
| Participação na ES (BIM-12) | Membros e interessados que responderam a chamada (quiz ou cartão) **ao menos 4 vezes em 3 meses**, sobre os **membros batizados** | 64% | −2,1% |
| Atualização Estimada (BIM-13) | Estimativa de membros ativos; "para crescer basta atualizar a lista de membros" | 84% (~238 de 287) | −0,7% |
| Filhos Não Batizados (BIM-14) | Interessados com até 12 anos, sobre os batizados | 17% | −6,5% |
| Membros (BIM-15) | Total de batizados no mês | 287 | +2,9% |
| Educação Adventista (BIM-16) | Adventistas de 5 a 17 anos na Educação Adventista | 0% no distrito (motivo a confirmar); na Associação: 1.174 alunos adventistas (31%), 463 bolsistas, 112 professores | — |

## Achados para o plano 2027 (primeiras pistas)

1. **Participação na ES conta interessados no numerador mas só batizados na base.** Por isso adolescentes chegam a
   143%. Trazer interessados para responder a chamada sobe o índice.
2. **Dizimistas e ofertantes só contam se forem identificados.** Envelope sem nome ou sem ligação ao doador não conta
   (Doações Vinculadas 94%: 6% das doações se perdem para o indicador).
3. **Comunhão Diária, Instrutores e Participação dependem de relato** (quiz/cartão da ES). Igreja que não lança fica
   em 0% mesmo tendo membros fiéis (caso Vila Independência).
4. **Atualização Estimada sobe só limpando a lista de membros** (o próprio relatório diz isso).
5. **Batismos Qualidade tem base pequena (11 NC):** cada novo converso integrado vale cerca de 9 pontos percentuais.
   Ofertantes entre os novos conversos está em 0%.
6. **Cornélio Procópio (135 membros, 47% do distrito) está no nível 1 e perdeu 191 pontos no mês.** É ela que puxa o
   distrito para baixo.
