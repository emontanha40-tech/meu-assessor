---
name: matrix-git-seguro
description: Inventariar alterações e planejar revisão Git privada no Meu Assessor pelo executor existente.
metadata:
  version: "0.1.0"
  layer: consultiva
---

Use somente as ações Git enumeradas no executor; não acrescentar flags ou caminhos.
Prefira inventário/exclusões sanitizados a saídas brutas. Diff não é automaticamente seguro: pode conter segredos.
Preserve índice, alterações e arquivos novos; um arquivo ignorado pode ter histórico anterior.
Confronte contagens atuais com o relatório, sem presumir que mudança de contagem significa corrupção.
Nenhuma operação de escrita Git é concedida por esta skill.

Referência: [contratos e autoridade](../../docs/guardiao-matrix-2/ARQUITETURA.md).
Esta skill é conhecimento; não concede permissões nem executa ferramentas por si mesma.
