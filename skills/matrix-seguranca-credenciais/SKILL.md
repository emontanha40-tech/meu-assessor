---
name: matrix-seguranca-credenciais
description: Classificar metadados técnicos suspeitos sem abrir ou revelar credenciais e dados pastorais.
metadata:
  version: "0.1.0"
  layer: consultiva
---

Use classificações e contagens; não publicar nomes privados. O classificador não lê arquivos.
Não abrir .env, credenciais OAuth, chaves, bancos ou dados pastorais para diagnosticar o Guardião.
Heurísticas por nome são incompletas; nenhum alerta não comprova segurança ou ausência de publicação anterior.
Se houver suspeita, interrompa o conteúdo afetado e proponha revisão específica sem copiar o segredo.
Não registrar valores ou dados pessoais na memória técnica.

Referência: [contratos e autoridade](../../docs/guardiao-matrix-2/ARQUITETURA.md).
Esta skill é conhecimento; não concede permissões nem executa ferramentas por si mesma.
