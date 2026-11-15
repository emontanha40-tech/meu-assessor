# Comissão Intencional (7Mount)

Pedido do pastor (14/11/2026): incluir o "Comissão Intencional — Plano Anual" como dado do projeto e, no mesmo
padrão do assistente da Comissão de Nomeações, preencher a pauta com o que o assessor já tem.

- Arquivo original: `app/dados/conhecimento/comissao-intencional-plano-anual.pdf` (fica só no computador, como a
  Relação de Oficiais; a pasta `dados/` não vai para o Git).
- Estrutura no código: `app/assessor/pastoral/comissao_intencional.py` (agenda, pautas e itens; nenhum número do
  exemplo do PDF).

## Agenda anual

| Mês do trimestre | Meses | Pautas |
|---|---|---|
| 1º | jan, abr, jul, out | Novos na Fé · Novas Gerações · Roda do Discipulado / Escola Sabatina |
| 2º | fev, mai, ago, nov | Relatório Integrado · Classificação de Membros |
| 3º | mar, jun, set, dez | Dizimistas regulares · Ofertantes regulares |

## De onde vem cada item

| Pauta | Já preenchido pelo assessor | Fica para a comissão |
|---|---|---|
| Novos na Fé | batizados nos últimos 24 meses (ACMS), com classificação, cargo e presença na ES | separar batismo de rebatismo; ações |
| Novas Gerações (10 a 30 anos) | matriculados e com lição (Minha ES), com cargo (ACMS), fidelidade 4+ meses (só contagem), envolvimento na missão (discipulando ou estudo bíblico na Minha ES) | estudo diário, culto familiar e de pôr do sol, participação no MJ, Desbravadores e Aventureiros; ações |
| Roda do Discipulado | trimestre anterior, mês a mês: Presença (Integrados), Comunhão, Missão, Batizando, Ensinando (C1S1) e Discipulando (Minha ES) | análise |
| Relatório Integrado | pontuação do Integrados, onde há mais pontos a ganhar (C1S1), departamentos sem líder no ACMS | o relatório da secretaria; destaques, análise, ministérios a fortalecer e ações |
| Classificação de Membros | contagem do ACMS com a data da exportação ("3. A transferir" = assiste em outra igreja adventista) | — |
| Dizimistas / Ofertantes | % do mês (boletim mais recente), regulares 4+ meses em 12 (ACMS), meta do Power BI quando houver | meta de crescimento; pactuantes (o sistema não tem) |

## Um relatório por igreja (regra do pastor, 14/11/2026)

"Para cada igreja o relatório será diferente, com base de análise por igreja. Quando eu pedir a igreja, deve se
acessar os dados da igreja mencionada."

- A igreja citada (nome, palavra do nome ou apelido, em qualquer parte da frase) decide de quem são os dados: tudo vem
  só daquela igreja. Nada do distrito ou de outra igreja entra no relatório dela. Se a frase citar duas igrejas, o
  assessor pede uma por vez.
- Cada pauta traz uma **base de análise** montada pelo código com os números daquela igreja: o ponto mais fraco, o que
  subiu ou caiu no trimestre, a distância até a meta, quem rever na classificação etc. "💡" = sugestão para a
  comissão, nunca decisão.
- Testes: `app/tests/test_comissao_intencional.py` (Sertaneja e Uraí recebem análises diferentes, sem misturar).

## Onde usar

- WhatsApp: "comissão intencional" (uma linha por igreja), "comissão intencional de Sertaneja", "... de março",
  "... plano anual", "... em PDF".
- App: aba **Comissão Intencional** (escolhe igreja e pauta; botão Exportar PDF); coluna na tabela **Igrejas**; resumo
  na ficha da igreja (`comissao_intencional`).
- API: `GET /api/v1/comissao-intencional/{igreja_id}?mes=1..12|todas` e
  `GET /api/v1/relatorios/comissao-intencional/{igreja_id}.pdf?mes=...`.

Regras: só consulta (nada é gravado); fidelidade só em contagens, nunca valores nem por pessoa; o PDF traz nomes dos
Novos na Fé, então é documento interno da comissão.
