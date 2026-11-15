# Motores de IA do Meu Assessor e estimativa de custo · 15/11/2026

Regra do pastor (15/11/2026): **ChatGPT preferencial**, **IA local** para o simples, **Claude** como alternativa sujeita a custo
autorizado, **nenhuma cobrança sem limite definido** e nada de meios não oficiais para usar a assinatura como API.

## 1. Assinatura ChatGPT Pro × API (fonte oficial da OpenAI, conferida em 15/11/2026)
- A assinatura do ChatGPT e a API são **cobradas separadamente**.
- **Benefício oficial**: assinantes Pro elegíveis recebem **créditos mensais de API** — US$ 100 (Pro US$ 100), US$ 200
  (Pro US$ 200) ou US$ 500 (Pro US$ 500) — para **uma** organização de API vinculada. Expiram no fim do ciclo (não acumulam).
- Como ativar (só o pastor pode, com o mesmo e-mail da assinatura): ChatGPT › Configurações › Faturamento › benefício de
  créditos de API › escolher a organização de API › confirmar. Depois, o saldo aparece em platform.openai.com › Billing.
- Quando os créditos acabam e não há crédito pago, a API **recusa** (erro 429 `credit_balance_exhausted`): não cobra sozinha.
  **Não ligar a recarga automática (Auto Recharge)**: assim nunca há cobrança automática.
- O Meu Assessor **não consegue ver o saldo** com a chave atual (exige chave de administrador). Conferir no painel da OpenAI.
Fontes: help.openai.com/en/articles/20001626 · developers.openai.com/api/docs/guides/chatgpt-api-credits ·
developers.openai.com/api/docs/pricing

## 2. Uso real hoje (app/dados/uso_cerebro.jsonl — só números)
| Mês | Perguntas ao cérebro | Custo (Claude) |
|---|---|---|
| outubro/2026 | 76 | US$ 1,63 |
| novembro/2026 (até dia 15) | 38 | US$ 1,82 |
Por pergunta: ~3.900 tokens fixos (instruções + ferramentas), **2 rodadas** de ferramentas em média, ~420 tokens de resposta.

## 3. Estimativa com o ChatGPT (preços oficiais por 1 milhão de tokens, tier Standard)
Hipótese por pergunta: ~12 mil tokens de entrada (metade com desconto de cache) e ~900 de saída (resposta + raciocínio).
| Modelo | Entrada / cache / saída | Por pergunta | 80/mês (hoje) | 300/mês (app + voz) | 600/mês (intenso) |
|---|---|---|---|---|---|
| **gpt-6.1-sol** (padrão configurado) | 2,00 / 0,10 / 10,00 | ~US$ 0,022 | ~US$ 1,80 | ~US$ 6,60 | ~US$ 13,20 |
| gpt-6.1-terra | 1,00 / 0,05 / 5,00 | ~US$ 0,011 | ~US$ 0,90 | ~US$ 3,30 | ~US$ 6,60 |
| gpt-6-luna (mais barato, menos capaz) | 0,10 / 0,01 / 0,50 | ~US$ 0,001 | ~US$ 0,10 | ~US$ 0,30 | ~US$ 0,70 |
| Áudio (whisper-1, já usado no WhatsApp) | US$ 0,006/min | — | 60 min ≈ US$ 0,36 | 150 min ≈ US$ 0,90 | 300 min ≈ US$ 1,80 |
| IA local (Ollama, qwen3:8b no Mac) | — | **US$ 0** | 0 | 0 | 0 |
Estimativa, não promessa: o custo real aparece na tela **Automações e IA** do Pastor One e no `/ia/orcamento`.
Com os créditos do Pro vinculados (US$ 100+/mês), o gasto previsto fica **dentro dos créditos**.

## 4. Proposta de configuração (só com autorização; muda o .env/compose da produção)
```
CEREBRO_MOTORES=openai,local,claude    # ChatGPT primeiro; local se o ChatGPT falhar/atingir o teto; Claude por último
CEREBRO_OPENAI_MODELO=gpt-6.1-sol
TETO_OPENAI_USD_MES=15                 # 0 = ChatGPT desligado. Sugestão: 15 (2× o cenário de 300 perguntas)
TETO_IA_USD_MES=25                     # teto da soma de TODAS as IAs (já existe hoje)
LOCAL_MODELO=qwen3:8b                  # IA local: ~17 s numa pergunta mínima; com o contexto real, 30 s ou mais
```
Para **Claude só com custo autorizado**: tirar `claude` de `CEREBRO_MOTORES` (fica `openai,local`).

## 5. Garantias no código (testadas: tests/test_cerebro_motores.py, tests/test_api_ia.py)
- ChatGPT **não liga** sem `TETO_OPENAI_USD_MES` > 0, nem com modelo sem preço na tabela (o teto não teria como contar).
- Atingiu o teto do ChatGPT no mês → avisa uma vez e passa ao próximo motor. Teto geral atingido → o cérebro pausa.
- Cada resposta registra tokens e custo (só números) — a mesma tabela do painel de custos.
- Mesmo cérebro em todos os motores: as mesmas ferramentas, regras, dado 🔒 direto ao pastor, ações com confirmação.
- IA local: dados não saem do Mac; o raciocínio interno (`<think>`) nunca chega ao pastor.
