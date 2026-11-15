# Validação de preparação AWS Lightsail

## Atualização de integração — 07/11/2026

Estado atual: NÃO APTO PARA PRODUÇÃO. Esta atualização prevalece sobre conclusões
anteriores de ausência de bloqueios; o restante do texto é preservado como histórico.
O contexto, branch dev/python-3.14.10 e hook foram validados em sessão temporária
pelo executor oficial. Nenhum Guardião, hook ou Compose de desenvolvimento foi editado.
Detalhes atuais: [INTEGRACAO-20261107.md](INTEGRACAO-20261107.md).

## Registro anterior preservado

## Resultado
ESTRUTURA BASICA VALIDADA

## Bloqueios
- Nenhum nesta verificação

## Revisões
- O bind mount original de /app continua ativo. Substituir por imagem versionada antes da produção.
- Dockerfile contém migração automática; o override deve mantê-la desativada no startup.

## Antes da produção
- Verificar restauração real do PostgreSQL e demais volumes.
- Testar backups externos criptografados.
- Configurar HTTPS e conexão privada com Cloudflare.
- Verificar segredos e credenciais sem exibi-los.
- Validar segurança e autorização no backend.
- Garantir somente uma instância operacional.
- Revisar infraestrutura AWS e custos.
- Testar recuperação e rollback.

Nenhum serviço foi iniciado nesta verificação.
