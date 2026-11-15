# Meu Assessor — Preparação 24h

## Atualização de integração — 07/11/2026

Estado atual: NÃO APTO PARA PRODUÇÃO. Esta atualização prevalece sobre conclusões
anteriores de ausência de bloqueios; o restante do texto é preservado como histórico.
O contexto, branch dev/python-3.14.10 e hook foram validados em sessão temporária
pelo executor oficial. Nenhum Guardião, hook ou Compose de desenvolvimento foi editado.
Detalhes atuais: [INTEGRACAO-20261107.md](INTEGRACAO-20261107.md).

## Registro anterior preservado

## Origem
Configuração extraída do docker-compose.yml local.
Nenhum serviço foi iniciado ou modificado.

## Serviços identificados
- postgres
- redis
- evolution
- n8n
- app
- app_demo
- backup
- postgres_data
- redis_data
- evolution_instances
- n8n_data

## Volumes declarados
- postgres_data
- redis_data
- evolution_instances
- n8n_data

## Estratégia de implantação
1. Preservar banco, volumes, configurações e credenciais existentes.
2. Criar servidor Linux com Docker Compose V2.
3. Manter banco, Redis, Evolution e n8n sem exposição pública.
4. Preparar transporte HTTPS e conexão privada à API.
5. Implantar os serviços inicialmente sem envios nem agendador ativos.
6. Restaurar cópia protegida e validar em ambiente isolado.
7. Testar login, consultas, WhatsApp e integrações.
8. Realizar virada controlada com somente uma instância operacional.
9. Manter rollback e backups externos verificados.

## Bloqueios antes da ativação
- Validar compatibilidade Linux das imagens.
- Proteger dados e segredos conforme LGPD.
- Validar backup e restauração de todos os volumes necessários.
- Não mudar N8N_ENCRYPTION_KEY ou SECRET_KEY.
- Não executar duas instâncias do agendador ou WhatsApp.
- Homologar autenticação entre Cloudflare Worker e FastAPI.
- Aprovar provisionamento e custos AWS.

Esta pasta é de preparação, NÃO é uma implantação pronta.
