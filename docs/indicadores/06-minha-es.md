# Minha ES (Escola Sabatina) — fonte da comunhão, missão e discipulado

Leitura em 24/10/2026, sessão do pastor (login pelo autenticador da USB: authenticator.usb.org.br → es.minhaes.org).
A conta abre a igreja de **Cornélio Procópio** (base de cálculo de 139–140 batizados), justamente a igreja que
**não aparece na tabela por igreja do C1S1** no Power BI.

## O que o sistema tem

- **Cartão Chamada e Quiz:** onde se lança a chamada da ES (é daqui que saem Participação, Comunhão, Missão,
  Discipulando, Batizando e Ensinando do 7Mount).
- **Discipulado:** Amigos de Fé, Amigo Estudando a Bíblia, Interessados (Recepção).
- **Configurações:** Transferências, Unidades, Vincular Membros, Usuários.
- **Relatórios:** Amigos de fé, Aniversariante, **Diagnóstico** (mensal/semanal), Participação, **Presença**,
  Unidades Ativas, Membros, **Relatório Integrado**, Presença de Unidade. Também Dons Espirituais.
- Painel inicial (24/10): 9 unidades ativas, 164 matriculados, 5 não matriculados, 1 dupla de Amigos de Fé,
  2 membros para vincular.

## Definições oficiais (texto do próprio relatório Diagnóstico)

Todas relativas ao **nº de membros batizados** e aos **últimos 3 meses**:
- **Participação:** membros e interessados que responderam a chamada (quiz ou cartão) de forma regular.
- **Presença:** membros e interessados com presença regular na ES.
- **Comunhão:** membros que estudaram diariamente a Bíblia e a lição.
- **Missão:** membros que testemunharam de Jesus de forma regular.
- **Discipulando:** membros que ministraram estudos bíblicos.
- **Batizando:** membros e interessados que ajudaram a levar alguém ao batismo.
- **Ensinando:** membros e interessados que estão ensinando novos na fé.

⚠️ No C1S1, Comunhão e Missão usam como base **quem responde a chamada**; aqui a base é o **nº de membros**.
Ex.: setembro, Comunhão 43 pessoas = 30,7% dos 140 membros, mas 56% dos 77 que responderam.

## Cornélio Procópio — Diagnóstico mensal 2026

| Mês | Base | Participação | Presença | Comunhão | Missão | Discipulando | Batizando | Ensinando |
|---|---|---|---|---|---|---|---|---|
| Junho | 139 | 56,1% (78) | 55,4% (77) | 33,1% (46) | 27,3% (38) | 5% (7) | 2,2% (3) | 5% (7) |
| Julho | 139 | 55,4% (77) | 54,7% (76) | 28,1% (39) | 22,3% (31) | 7,9% (11) | 2,2% (3) | 7,2% (10) |
| Agosto | 139 | 53,2% (74) | 51,1% (71) | 26,6% (37) | 25,2% (35) | 10,1% (14) | 3,6% (5) | 10,1% (14) |
| **Setembro** | 140 | **55% (77)** | **52,1% (73)** | **30,7% (43)** | **27,9% (39)** | **1,4% (2)** | **1,4% (2)** | **1,4% (2)** |

Diagnóstico parcial de outubro (painel, 24/10): Presença 18,3% · Comunhão 12,2% · Missão 9,8% · Discipulando
20,6% · Batizando 13,3% · Ensinando 13,9% (mês ainda aberto).

## Achados

1. **Discipulando, Batizando e Ensinando despencaram de agosto (14, 5, 14) para setembro (2, 2, 2).** Numa janela
   de 3 meses isso quase nunca é mudança real: é sinal de **relato que deixou de ser lançado** no quiz/cartão em
   setembro. Vale conferir com a secretaria da ES e os professores das 9 unidades.
2. **Comunhão e Missão estão estáveis** (~27–33% e ~22–28% dos membros).
3. **Cornélio Procópio tem 47% dos membros do distrito**: cada ponto aqui pesa no 7Mount do distrito.
4. Este sistema é a **origem** dos indicadores de relato. Lançar a chamada toda semana é a alavanca mais barata.

## Importação por pessoa (25/10/2026)

Relatório **Presença** (Excel) importado no assessor (`assessor/pastoral/escola_sabatina.py`, tabela `presenca_es`):
setembro/2026, Cornélio Procópio — **171 matriculados** (139 batizados, 32 interessados), 138 ligados ao cadastro
do ACMS. Presença no mês: 84 vieram ao menos uma vez (49%), 32 em todos os sábados, 87 em nenhum. Com lição: 71.
**Discipulando e estudo bíblico: 0 marcados** — confirma o relato não lançado em setembro.
O arquivo do sistema repete cada pessoa numa segunda linha zerada; a importação fica com a linha de maior presença.
E-mail e telefone da planilha não são guardados.

No WhatsApp: "como está a Escola Sabatina", "o Pedro vem à ES?" (só a pessoa pedida, fora do histórico da IA) e
"quem devo reclassificar" (fora de Frequente no ACMS, mas vem à ES ou dizima 4+ meses): **18 pessoas** em
Cornélio Procópio.

## Próximos passos

- Se a conta der acesso às outras igrejas (seletor de igreja), repetir a leitura para as 7.
- Relatórios **Presença** e **Membros**: por pessoa (com nomes). Ficam para o módulo de Escola Sabatina (Fase 2),
  com importação direta, sem passar nomes pela IA externa.
