---
name: matrix-autocorrecao-controlada
description: Planejar correções locais e validar publicação reversível no laboratório sintético da Etapa C.
metadata:
  version: "0.2.0"
  layer: laboratorio-sintetico
---

A execução real continua desativada. `proposta_autocorrecao()` permanece não executável.
O laboratório usa contrato fixo admitido por `ma.admitir_contrato_sintetico()`, em testes,
e cria sua própria raiz temporária; não aceita destino, contrato em JSON ou comandos livres.
As correções são cópias versionadas: fontes intocadas e reversão lógica da publicação.
O motor não apaga artefatos concorrentes. A limpeza explícita pertence ao teste proprietário
dos fictícios, nunca a uma rotina genérica sobre arquivos do projeto.
Identifique hashes antes, escopo, patch e testes; alterações concorrentes impedem aplicação automática.
Uma reversão futura deve retirar somente mudanças próprias comprovadas, sem reset, clean ou sobrescrita.
Não alterar núcleo de autorização, sandbox, hooks ou credenciais por aprendizado.
Não interpretar a autorização do laboratório como ativação para modificar arquivos reais.

Referência: [contratos e autoridade](../../docs/guardiao-matrix-2/ARQUITETURA.md).
Esta skill é conhecimento; não concede permissões nem executa ferramentas por si mesma.

Detalhes: [contrato e limites da Etapa C](../../docs/guardiao-matrix-2/ETAPA-C.md).
