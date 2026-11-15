# Recuperação — plano pendente de homologação

NÃO executar com dados reais nesta fase. Nenhuma restauração foi executada.

## Escopo
- Bancos assessor, evolution e n8n: dump custom e papéis/permissões separados.
- assessor_dados: arquivos de negócio; assessor_credenciais: recuperação cifrada restrita.
- evolution_instances: sessões; nunca ativar duas instâncias da mesma sessão.
- n8n_data: configuração/material criptográfico compatível com o banco.
- Redis: verificar se é cache descartável ou fila/estado recuperável antes de excluir.
- Configuração sem segredos e versões/digests das imagens; chaves preservadas em
  custódia separada. Não regenerar SECRET_KEY ou chave do n8n para testar recuperação.

## Montagem aninhada
`/app/dados/backups` oculta o subdiretório homônimo do volume `/app/dados`.
Restaurar/inventariar os dois volumes separadamente; não reorganizar dados nesta fase.
Dumps de bancos diferentes não são snapshot global; estabelecer janela consistente
com escritores parados sob autorização, ou demonstrar estratégia equivalente.

## Backup externo
Cifrar antes do transporte; chave fora do armazenamento de backup, acesso mínimo,
retenção/imutabilidade aprovadas, checksum e monitoramento sem nomes privados.
Nenhuma cópia externa foi configurada. Marcador CONCLUIDO significa somente dumps
locais estruturalmente legíveis, não restauração bem-sucedida, completude dos volumes
ou segurança contra perda do servidor. Marcadores ausentes tornam conjuntos inválidos.
Conjuntos incompletos devem permanecer segregados; nenhuma limpeza automática.

## Ensaio sintético futuro, sob autorização separada
1. Ambiente descartável sem saída externa, credenciais falsas e nomes técnicos fictícios.
2. Criar fixture SQL com registros, relacionamentos e permissões sintéticos.
3. Dump -> checksum -> cifrar -> decifrar -> restaurar num destino descartável diferente.
4. Comparar contagens, conteúdo sintético, restrições, privilégios e revisão Alembic.
5. Simular dump falho, arquivo vazio/corrompido, falta de espaço, publicação interrompida,
   chave incorreta, volume ausente e incompatibilidade de versão.
6. Restaurar arquivos/sessões FICTÍCIOS; provar que não há agendador, envio, OAuth ou IA.
7. Registrar RPO/RTO medidos e evidência de rollback. Não declarar sucesso por tamanho.
8. Descarte somente dos recursos fictícios explicitamente identificados, nunca do projeto.

Auditoria independente, backup/restauração comprovados, permissões, TLS e revisão
institucional/LGPD continuam obrigatórios antes de produção.

## Integração de 07/11/2026
O Compose de preparação agora referencia backup-postgres.sh no perfil backup,
sem restart automático ou loop. Não foi executado. A senha de conexão deve estar
num passfile externo provisionado: o script copia-o para staging privado 0700,
com arquivo 0600, pois o libpq rejeita passfiles com permissões abertas. A cópia
não integra o conjunto publicado. O papel assessor_backup ainda não foi provisionado.
CONCLUIDO não é prova de restauração ou snapshot consistente entre bancos.
A checagem do agendador reconhece os novos conjuntos, conservando o formato antigo,
e informa que restauração não foi verificada. Observabilidade e recuperação real
ainda precisam de homologação; tamanho de arquivo não comprova recuperabilidade.
