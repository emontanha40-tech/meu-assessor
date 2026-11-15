# Meu Assessor unificado — fase 1 (13/11/2026)

WhatsApp, app e Assessor Voice são canais do MESMO Meu Assessor: um coordenador, as mesmas ferramentas e as mesmas fontes.

- `POST /api/v1/assistente` (sessão do app; MFA no login): roda `agentes.coordenador.coordenar(..., somente_leitura=True)`.
  Perfil somente leitura = mesmos atalhos de consulta, Meu Secretário, alertas/nomeações/itinerário/liderança e o cérebro com as
  ferramentas, SEM a ferramenta `acao`, sem envios, sem confirmações pendentes e sem o caminho antigo (que mistura ações).
- Dado restrito (🔒): as ferramentas restritas só são oferecidas com o código confirmado nos últimos 10 minutos; resposta
  restrita vai à auditoria (`app.assistente.restrito`) e nunca à conversa guardada.
- Conversa: por sessão, só em memória (`api/conversas.py`), mesmos rótulos do histórico do WhatsApp, apagada no logout.
- Resposta estruturada: `resposta`, `intencao`, `agente`, `restrito`, `disponivel`, `somente_leitura`, `restrito_liberado`, `canal`.
  Sem IA: `disponivel=false` e a frase "Não vou chutar".
- Correções achadas pela equivalência e válidas para todos os canais: nome completo de igreja vence palavra em comum
  (`pastoral/liderancas.igreja_da_frase`) e o filtro de sexo das rotas de membros usa a regra do cérebro.
- Testes: `tests/test_assistente_unificado.py`. A rota só passa a existir no servidor depois de reiniciar o app (decisão do pastor).
