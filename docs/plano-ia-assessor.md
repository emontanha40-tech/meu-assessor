# Plano — WhatsApp curto e IA "total" no Meu Assessor (etapa H)

Pedido do pastor (26/10/2026): o WhatsApp fica **curto** (agenda, rotina, coisas rápidas e o que for definido); os
dados grandes vão para o **app Pastor One**; e o assessor ganha uma **IA que entende qualquer pedido**, sem
palavras-chave, responde sobre qualquer assunto como o ChatGPT/Claude e cruza o pedido com os dados do pastor.

Plano aprovado pelo pastor em 26/10/2026; começando pela H1. Nada além da H1 é implementado sem nova aprovação.

---

## 1. Como é hoje e por que fica limitado

Hoje a IA só **classifica** a frase ("isto é agenda", "isto é membros") e o código busca a resposta. Por isso:
- frases fora do padrão às vezes caem no lugar errado (ex.: "anciãos da central" virou a lista de 50 líderes);
- a IA não consegue **juntar** duas consultas ("anciãos de Uraí que fazem aniversário este mês e não visito");
- assuntos gerais (sermão, dúvida, texto) ficam fora.

## 2. O modelo novo: IA com caixa de ferramentas

```
Pastor (texto ou áudio)
   │
   ├─ atalhos rápidos (sem IA, grátis, instantâneos): "resumo", "alertas", "enviar 1", "status"…
   │
   └─ IA (o resto) ──► escolhe as ferramentas ──► consulta o banco do assessor ──► cruza ──► responde
                         (pode usar várias, em sequência)
```

- **Ferramentas = as consultas que já existem.** O assessor já tem 36 funções `dados_*` (agenda, membros,
  liderança, aniversários, visitas, estudos, indicadores, histórico, alertas, Escola Sabatina, automações,
  custos, relatório em PDF…). Cada uma vira uma ferramenta com descrição em português.
- **A IA não inventa número.** Todo dado vem de uma ferramenta; se não houver, ela diz que não tem e de onde
  viria. Cada resposta com dado diz a fonte e a data (regra que já vale hoje).
- **Pedido duvidoso:** a IA cruza as leituras possíveis, entrega a mais provável e diz o que entendeu
  ("entendi Cornélio Procópio pela palavra *central*; se era outra, me diga").
- **Assunto geral:** responde direto, como uma IA comum (sermão, estudo, texto, dúvida, ideia).
- **Memória:** as últimas mensagens da conversa (já existe) e as preferências que o pastor ensinou.
- **Mesmo cérebro no app:** depois, a caixa "Pergunte ao assessor" dentro do Pastor One usa a mesma IA.

## 3. Regras que continuam valendo

1. **Dado 🔒 não vai para a IA externa.** As ferramentas de fidelidade de uma pessoa, detalhe de visita,
   Escola Sabatina de uma pessoa e finanças pessoais entregam o resultado **direto ao pastor**; a IA recebe só
   "resultado entregue". Totais por igreja (sem nomes) podem ir à IA — a decidir (item 6).
2. **Agir pede "sim".** Consultar é livre. Marcar compromisso, registrar visita ou gasto, enviar felicitação
   ou qualquer mensagem a terceiros vira uma confirmação pendente, como hoje.
3. **WhatsApp curto** (seção 4). Se a resposta passar do limite, vai o resumo + "detalhes no app".
4. **Custo visível:** o painel de custo da IA continua contando tudo; limite mensal com aviso (item 6).
5. **Os atalhos atuais continuam.** Se a IA estiver fora do ar, o assessor segue respondendo os comandos
   principais.

## 4. WhatsApp curto: o que muda (levantamento das respostas reais)

Medi o tamanho das respostas já enviadas no grupo (só o tamanho, sem ler o conteúdo):

| Pedido | Hoje | Proposta no WhatsApp | No app |
|---|---|---|---|
| "Agenda anual – novembro" | 535 linhas | só os eventos do mês, uma linha cada, no máximo 15 | tela **Agenda ANP** (nova) com o ano todo |
| "Calendário do ano" | 110 linhas | quantidade por mês + os próximos 5 | Agenda ANP |
| Lista de liderança grande | 73 a 175 linhas | até 15 nomes; acima disso, contagem por categoria | lista completa na ficha da igreja |
| "Como está Sertaneja?" | 24 a 28 linhas | 6 a 8 linhas com o essencial | ficha completa (já existe) |
| Itinerário do mês | 30 linhas | ok (agenda é prioridade no WhatsApp) | Agenda |
| Alertas | 35 linhas | ✅ já ficou curto (4 a 6 linhas) | Painel |

**Regra geral:** resposta no WhatsApp com até ~15 linhas. O que passar disso vira resumo + "📱 detalhes no app".
Agenda, rotina, aniversários do dia e comandos rápidos ficam como estão.

## 5. Etapas (cada uma com testes, conferência no grupo e aprovação)

| Etapa | Entrega | Como saber que deu certo |
|---|---|---|
| **H1. WhatsApp curto** ✅ (27/10/2026) | limite de ~15 linhas; versões curtas da agenda anual, calendário, liderança grande e ficha da igreja; tela **Agenda ANP** no app | nenhuma resposta longa no grupo; o detalhe está no app |
| **H2. IA com ferramentas (só consultas)** | IA nova para tudo que não é atalho; ferramentas de leitura; 🔒 direto ao pastor | teste com 50 frases reais do histórico do grupo: a IA nova acerta mais que a atual |
| **H3. Ações pela IA** | a IA prepara agenda, visita, gasto e felicitação como confirmação pendente | nada é feito sem "sim" |
| **H4. Conhecimento geral e app** | respostas gerais (sermão, texto, dúvida); pesquisa na internet, se aprovada; caixa "Pergunte ao assessor" no Pastor One | mesma resposta no WhatsApp e no app |

### O que a H1 entregou (27/10/2026)

- Agenda de período longo (mês): uma linha por compromisso, no máximo 15; o que se repete 3+ vezes no período
  (rotina) sai da lista; evento de vários dias aparece uma vez; "📱 período completo no app".
- **Itinerário** (`agentes/itinerario.py`, sem IA): só o período pedido ("de novembro", "deste mês", "da semana
  que vem"; sem período = 30 dias), numerado por semana (domingo a sábado) e por dia, o lugar uma vez só por dia.
- Liderança: até 15 pessoas, uma linha por pessoa; acima disso, contagem por departamento.
- Ficha da igreja: ~9 linhas com o essencial. Alertas: uma linha por tipo.
- App: Agenda com período (7 dias, este mês, próximo mês) e categoria (ANP, Associação, itinerário…);
  quadro **Liderança** na ficha da igreja.

## 6. Decisões do pastor

1. **Qual IA?** Hoje: OpenAI `gpt-4o-mini` (barata, mas limitada). Opções: um modelo mais forte da OpenAI ou o
   Claude (Anthropic, exige outra chave). **Recomendação:** testar os dois com as mesmas 50 frases reais e
   escolher pelo resultado e pelo custo medido.
2. **Limite de gasto por mês** com aviso no grupo ao chegar perto (sugestão: US$ 20; estimativa de uso normal
   US$ 5 a 20 — a confirmar no teste).
3. **Pesquisa na internet** (notícias, endereços, informações gerais): sim ou não.
4. **Totais por igreja de fidelidade** (sem nomes, sem valores) podem ir à IA para ela cruzar? Recomendação:
   sim. Dados de uma pessoa: nunca.

**Respostas do pastor (27/10/2026):**
1. IA: **OpenAI, modelo mais forte** (a chave já existe); o código fica pronto para trocar de provedor.
2. Limite de gasto: sem resposta ainda (sugestão US$ 20/mês com aviso a 80%).
3. Pesquisa na internet: **sim**, com a fonte citada; dados do pastor nunca vão para a pesquisa.
4. Fidelidade: o pastor quer acesso total e rápido, com nome. Em conferência: o banco guarda só os **meses**
   com lançamento (nunca valores); a consulta de uma pessoa pode chegar ao pastor na hora sem passar pela IA
   externa. A forma final depende da confirmação dele.

**Atualização (27/10/2026) — decisões finais da H2:**
- IA: **Claude Opus 5.5** pela API da Anthropic (o pastor cria a conta e a chave; a API é cobrada por uso, à parte
  das assinaturas). Áudio continua no Whisper e PDFs no gpt-4o (OpenAI).
- Teto: **US$ 25/mês** (aviso a 80%); acima dele o cérebro pausa e volta o caminho antigo.
- Fidelidade: acesso direto — dado 🔒 vai ao pastor sem passar pela IA.
- Nível de IA: um só (Opus 5.5, esforço médio, pensamento adaptativo) por **3 semanas** de uso real. Cada resposta
  anota ferramentas, rodadas, tokens e custo em `app/dados/uso_cerebro.jsonl` (fora do Git, sem o texto).
- **Por volta de 17/11/2026:** relatório do uso real e o **modo adaptativo profundo** (grátis / leve / médio /
  forte escolhido sozinho, perguntas repetidas viram comandos grátis), e a base para precificar o Pastor One.

## 7. Próxima ação recomendada

Começar pela **H1 (WhatsApp curto)**: não depende de nenhuma decisão acima, não aumenta custo e já resolve o
"tudo grudado". Em paralelo, o pastor decide os itens da seção 6 para a H2.
