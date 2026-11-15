# Meu Assessor — migração controlada 24h

## Atualização de integração — 07/11/2026

Estado atual: NÃO APTO PARA PRODUÇÃO. Esta atualização prevalece sobre conclusões
anteriores de ausência de bloqueios; o restante do texto é preservado como histórico.
O contexto, branch dev/python-3.14.10 e hook foram validados em sessão temporária
pelo executor oficial. Nenhum Guardião, hook ou Compose de desenvolvimento foi editado.
Detalhes atuais: [INTEGRACAO-20261107.md](INTEGRACAO-20261107.md).

## Registro anterior preservado

## Objetivo
Hospedar o Meu Assessor em Linux, mantendo o banco central
e as integrações existentes. Pastor One continuará na Cloudflare.

## Estrutura recomendada
- Docker Compose V2.
- PostgreSQL 16, Redis 7 e Evolution API existentes.
- FastAPI com IA e agendador existentes.
- n8n existente.
- Volumes persistentes protegidos.
- API acessível somente por conexão autenticada e privada.
- SSH restrito por chave e endereço autorizado.

## Bloqueios obrigatórios
1. Não iniciar este Compose antes da restauração dos volumes.
2. Verificar app/.dockerignore antes de construir a imagem.
3. Preservar SECRET_KEY e N8N_ENCRYPTION_KEY existentes.
4. Preservar banco PostgreSQL e sessão Evolution.
5. Inspecionar os volumes n8n_data e evolution_instances.
6. Verificar credenciais Google/Microsoft e redirects.
7. Não ativar duas instâncias com WhatsApp/agendador.
8. Aplicar migrações somente após backup e teste de restauração.
9. Não expor PostgreSQL, Redis, n8n ou Evolution publicamente.
10. Não habilitar API real no Worker antes da autenticação
    entre serviços e do vínculo de identidade do usuário.

## Sequência de implantação
1. Escolher servidor e validar capacidade/custo.
2. Instalar Linux atualizado, Docker Engine e Compose V2.
3. Configurar firewall e SSH por chave.
4. Preparar armazenamento e credenciais protegidas.
5. Validar volumes e backup completo da origem.
6. Restaurar em ambiente isolado, sem agendador/envios.
7. Homologar banco, API, autenticação e integrações.
8. Criar conexão segura com Cloudflare.
9. Fazer backup final e interromper escritores na origem.
10. Sincronizar diferenças e ativar uma única instância.
11. Testar WhatsApp, agenda, dados e alertas.
12. Manter procedimento comprovado de rollback.

## Backup
O serviço atual realiza pg_dump local do banco assessor.
Isso NÃO representa backup integral de todos os volumes.

Preparar cópias criptografadas externas dos bancos e volumes.
Validar restauração periódica em ambiente isolado.

## Pendências antes de produção
- Confirmar hospedagem e faturamento AWS.
- Testar compatibilidade das imagens com a arquitetura Linux.
- Configurar criptografia externa dos backups.
- Configurar HTTPS e conexão privada.
- Revisar permissão institucional e LGPD.
- Executar auditoria de segurança abrangente.

Nenhuma implantação foi autorizada por este arquivo.
