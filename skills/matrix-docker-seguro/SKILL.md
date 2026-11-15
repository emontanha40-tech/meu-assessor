---
name: matrix-docker-seguro
description: Revisar Compose Lightsail e distinguir validação sintética de operações Docker com efeitos.
metadata:
  version: "0.1.0"
  layer: consultiva
---

A única validação implementada é `docker validar-lightsail`, pelo ma.py, com dois YAML e hashes fixos.
Sua execução real exige autorização específica por tentativa. Não executar nesta Etapa A/B.
Não tratar perfil Compose como bloqueio de seleção manual de serviço, nem config como homologação de runtime.
Sandbox, rede, sockets e leitura privada devem permanecer negados. Recusa não autoriza execução direta.
Containers descartáveis e Linux isolado são propostas futuras, com dados sintéticos e recursos limitados.

Referência: [contratos e autoridade](../../docs/guardiao-matrix-2/ARQUITETURA.md).
Esta skill é conhecimento; não concede permissões nem executa ferramentas por si mesma.
