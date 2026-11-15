---
name: matrix-aws-producao
description: Preparar riscos e planos de produção sem acessar AWS ou executar alterações remotas.
metadata:
  version: "0.1.0"
  layer: consultiva
---

Nesta etapa, produzir somente plano e bloqueios; não conectar SSH, ler chave, acessar AWS ou serviços reais.
Produção exige autorização específica, backups/restauração comprovados e auditoria independente.
Separar identidade de usuário, identidade entre serviços e autorização por operação; uma chave não substitui usuário.
Não promover testes simulados a homologação de infraestrutura ou compatibilidade de imagens.
Não iniciar WhatsApp, n8n, migrações ou deploy por conclusão de um plano.

Referência: [contratos e autoridade](../../docs/guardiao-matrix-2/ARQUITETURA.md).
Esta skill é conhecimento; não concede permissões nem executa ferramentas por si mesma.
