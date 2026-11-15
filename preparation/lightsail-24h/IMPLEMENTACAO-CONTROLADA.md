# Implementação controlada — 07/11/2026

## Atualização de integração — 07/11/2026

Estado atual: NÃO APTO PARA PRODUÇÃO. Esta atualização prevalece sobre conclusões
anteriores de ausência de bloqueios; o restante do texto é preservado como histórico.
O contexto, branch dev/python-3.14.10 e hook foram validados em sessão temporária
pelo executor oficial. Nenhum Guardião, hook ou Compose de desenvolvimento foi editado.
Detalhes atuais: [INTEGRACAO-20261107.md](INTEGRACAO-20261107.md).

## Registro anterior preservado

## Estado verdadeiro
Implementação PARCIAL. Nenhum teste executado. NÃO APTO para produção.
O diagnóstico oficial retornou 2, recusando GIT_PAGER. Não se alterou o ambiente.
Não foram executados Git direto, Compose, containers, SSH ou serviços.
Nenhum arquivo preexistente foi editado. A branch informada pelo diagnóstico é
`dev/python-3.14.10`; integridade do hook e inventário Git não foram revalidados.

## Novos componentes, ainda sem integração
- `app/assessor/politica_operacional.py`: política imutável, homologação fechada,
  efeitos enumerados, produção requer permissão individual; contradições recusadas.
- `backup-postgres.sh`: três dumps custom, status explícitos, validação estrutural,
  publicação exclusiva e marcador CONCLUIDO. Sem sobrescrita ou retenção destrutiva.
- `tests/lightsail/`: testes unitários com dados sintéticos e subprocessos simulados.
- `validar-modelo-compose.py`: verificações puras de um modelo normalizado em memória;
  não executa Docker e não valida os YAML atuais. O executor Compose permanece pendente.
- `PLANO-RESTAURACAO.md`: escopo e critérios de recuperação.

ATENÇÃO: a política nova NÃO está conectada à aplicação. O comportamento antigo
permanece: iniciar Uvicorn ainda pode iniciar o agendador. NÃO iniciar a aplicação.
O backup novo NÃO é chamado pelo Compose. A política não substitui autorização,
segurança do usuário, isolamento de rede ou o Guardião Matrix.

## Edições preexistentes interrompidas pelo bloqueio
1. `compose.production.yml`: trocar `./app` por `../../app` nos builds e `./init`
   por `../../init`; remover bind de código e cópia de identidade real do demo.
   Separar perfis `whatsapp`, `automacoes`, `backup`, `demonstracao`.
   Postgres sem ports na rede interna dados; Redis sem ports na rede interna cache;
   app em dados/entrada interna; saída externa somente na ativação operacional aprovada.
   Substituir pipeline antigo por `sh /scripts/backup-postgres.sh`, com script montado
   read-only e autenticação via passfile provisionado separadamente. A imagem precisa
   de pg_dump/pg_restore compatíveis. Credenciais obrigatórias devem falhar se ausentes.
2. `compose.production.override.yml`: consolidar complemento obrigatório de segurança,
   eliminar configurações duplicadas e confirmar a fusão de perfis e volumes.
3. `app/assessor/config.py`: campos operacionais tipados; flags falsas por padrão;
   criação explícita de PoliticaOperacional, sem converter strings por bool().
4. `main.py`: verificar antes do lifespan, webhook, OAuth e tarefas em background.
5. `agendador.py`: verificar inicialização e execução direta; não chamar backup
   recuperável apenas com base no tamanho de arquivo.
6. Adaptadores Evolution, Google OAuth/Calendar/Sheets, Microsoft OAuth e IA:
   exigir o efeito correspondente ANTES de qualquer chamada HTTP ou leitura de token.
7. PLANO.md, PLANO-MIGRACAO.md, OPERACAO.md, VALIDACAO-LIGHTSAIL.md:
   reconciliar a documentação atual com o estado parcial e os bloqueios reais.
   DOCKERIGNORE-PROPOSTO.txt deve referenciar o .dockerignore já existente,
   preservando suas exclusões mais abrangentes.

## Uma única composição proposta, não executada
Da raiz: primeiro `preparation/lightsail-24h/compose.production.yml`, depois
`preparation/lightsail-24h/compose.production.override.yml`. Não misturar com o
Compose pastoral original. A localização do primeiro arquivo define caminhos relativos.
Não há comando de subida autorizado. As correções de caminhos ainda NÃO foram aplicadas.

## Validação posterior, não autorizada por este documento
1. Autorizar sessão isolada temporária para contexto, inventário e diferenças pelo
   Guardião, sem modificar sua política. Não remover variáveis na sessão atual.
2. Revisar e integrar as alterações existentes após confirmação de estado.
3. Autorizar suíte EXATA `tests/lightsail/test_*.py`, com Python identificado,
   ambiente mínimo e bytecode desabilitado. Não usar a descoberta ampla de protecao:
   há uma ponte para testes da aplicação naquela pasta. Não executado aqui.
4. Só após autorização fechada, preparar validador Compose: executável identificado,
   argumentos fixos, dois arquivos fixos, --env-file /dev/null, ambiente sintético,
   COMPOSE_DISABLE_ENV_FILE=1 e saída JSON capturada em memória. Sem build, daemon,
   interpolação de segredos reais ou impressão de saída bruta. Recusas interrompem.
   Este validador ainda NÃO foi implementado; não substituir por Docker direto.
5. Testes de integração: demonstrar que os chamadores reais recusam efeitos,
   HTTP/token/IA não chamados, scheduler não criado, callbacks/webhook fechados e
   flags contraditórias impedem startup. Testar ausência de logs privados.
6. Restaurar dados sintéticos em ambiente descartável, sob autorização própria.

### Suíte nova preparada, não executada
`test_politica_operacional.py`: seis métodos; `test_backup_lightsail.py`: seis;
`test_configuracao_proposta.py`: seis. Total: 18 métodos, sem resultado de execução.
Os testes de backup usam cópia temporária do script com substituição apenas do destino
fixo /backups e executáveis pg_dump/pg_restore fictícios; verificam falhas, publicação,
preservação de arquivo anterior, permissões e ausência de mensagem privada na saída.
Isso não homologa clientes PostgreSQL reais, restauração, concorrência, disco cheio
ou perda abrupta do processo. Configuração usa somente dicionários sintéticos.

## Privilégios e infraestrutura pendentes
O script novo exige assessor_backup, que ainda NÃO existe e não será criado aqui.
Separar papéis de aplicação, migração, Evolution, n8n e backup; não executar init em
banco existente. Rever ACL Redis e autenticação entre serviços sem substituir
identidade/autorização do usuário. Sem portas públicas de PostgreSQL/Redis.
Homologação não deve ter rede de saída, chaves reais ou volumes restaurados reais.

## Implantação gradual
Revalidar contexto -> integrar patches -> testes unitários/configuração -> restauração
sintética -> inspeção AWS separadamente autorizada -> TLS/identidade/volumes ->
auditoria independente -> backup final e virada de uma única instância -> ativação
individual de integrações, com rollback comprovado. Nenhuma dessas etapas foi executada.
