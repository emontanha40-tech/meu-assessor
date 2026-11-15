# Integração controlada — 07/11/2026

NÃO APTO PARA PRODUÇÃO. Nenhuma subida, migração, Docker, AWS, credencial real ou
integração externa foi executada. Nenhum commit/push/deploy. Sem mudanças no Guardião.

## Contexto e preservação
Diagnóstico oficial e consulta fechada de exclusões retornaram 0 na sessão mínima
temporária autorizada; branch dev/python-3.14.10 e hook reconhecidos. A sessão principal
não foi alterada. Hashes de código/preparação/proteções registrados antes das edições.
Mudanças feitas por âncoras/AST, abortando em divergências, preservando corpos existentes.
As dez alterações rastreadas anteriores não foram revertidas. Arquivos novos/ignorados
foram preservados; os oito componentes anteriores foram integrados/reconciliados.

A consulta identificou `.vscode/settings.json.backup-20261105-134139` como único
possível temporário desprotegido, não rastreado e não ignorado. Conteúdo não aberto.
Não foi excluído ou alterado. Recomenda-se exclusão Git específica após aprovação;
nenhuma alteração de .gitignore nesta fase.

## Compose: forma única e limites
Somente os dois arquivos desta pasta: primeiro compose.production.yml, depois
compose.production.override.yml. Caminhos ../../app e ../../init são relativos a
esta pasta. Script de backup ./backup-postgres.sh permanece relativo a esta pasta.
Não combinar com docker-compose.yml da raiz e não usar o Dockerfile isoladamente:
seu CMD histórico contém Alembic; o Compose especifica somente Uvicorn.
Não foi executado compose config. Interpolação, fusão, secrets e rede exigem validação
fechada futura, sem .env real, daemon ou saídas brutas.

Perfis: whatsapp (Redis/Evolution), automacoes (n8n), backup (execução única),
demonstracao (app_demo e PostgreSQL demo separado). Perfis exigem ativação explícita,
mas não impedem seleção manual de serviço. Redes dados/cache/entrada e redes demo
são internas. Rede saida está declarada e NÃO associada; ativação externa exige patch
revisado. PostgreSQL/Redis sem ports; interfaces administrativas em loopback.
Aplicação padrão não tem egress, mas a segurança das imagens de terceiros e seus
efeitos sobre dados internos NÃO são garantidos apenas por perfis ou redes.

Volumes operacionais mantidos; /app/dados/backups sobrepõe subdiretório do volume pai:
restaurar ambos separadamente. Credencial da aplicação montada read-only.
Demo não tem bind de código, ORIGEM_ACESSO_URL ou banco operacional; requer senha
sintética e SECRET_KEY sintética separadas. Ainda não ativar com volumes reais.
Variáveis obrigatórias de demo e arquivo secret de backup podem ser validadas pelo
Compose mesmo com perfil desligado: provisionamento/sintéticos pendentes, sem ler .env.

## Política integrada
Settings usa homologacao por padrão, seis flags falsas e validação de contradições.
Produção exige modo explícito e permissões individuais; demonstração não aceita flags
operacionais. As verificações precedem scheduler, rotinas, processamento/envio WhatsApp,
Google/Microsoft OAuth, clientes Calendar/Sheets, OpenAI e cliente Anthropic.
Middleware recusa webhook e OAuth antes de dependências; respostas fixas 503, sem
copiar segredo. Adaptadores e chamadores diretos também verificam. Sem monkeypatch
de bibliotecas na aplicação ou alteração de autenticação/autorização existente.
Homologação não é ambiente operacional liberado pelo Guardião: o desenvolvimento
continua usando --ambiente desenvolvimento, testes usam --ambiente testes.

## Backup
Perfil backup chama /bin/sh /scripts/backup-postgres.sh; sem loop ou restart.
Três dumps custom com retorno explícito, validação pg_restore --list, publicação
exclusiva e marcador final. Nenhuma retenção destrutiva ou cópia externa.
Passfile externo e papel assessor_backup são pré-requisitos NÃO provisionados.
Permissões/montagens reais, disco cheio, concorrência, restauração e consistência
entre bancos/volumes precisam de testes específicos. A checagem do agendador reconhece o marcador e os três arquivos locais, conserva
a leitura do formato antigo e declara explicitamente que restauração não foi verificada.

## Testes e ativação futura
Somente `scripts/ma.py --ambiente testes testes protecao`, em sessão mínima autorizada.
Nova ponte tests/protecao/test_lightsail.py executa o roteiro sintético local; não
introduz ação ou opção no Guardião. SQLite em memória, temporários externos, rede
bloqueada e clientes fictícios. Descoberta também roda a ponte existente da aplicação.
Regressões funcionais antigas usam modo produção explicitamente nas fixtures, chaves
reais de IA vazias e clientes falsos; testes novos demonstram o padrão fechado real.
Teste de demo mantém efeitos desligados e espera recusa 503 antes do webhook.
Não interpretar testes de dicionários/modelos como homologação do Compose efetivo.

## Pendências e sequência
1. Validar testes e configuração efetiva por autorização fechada de Compose config.
2. Rever papéis de aplicação/migração/backup, ACL Redis e identidade entre serviços.
3. Provisionar credenciais/volumes separadamente; nunca gerar outra chave para dados antigos.
4. Ensaio sintético completo de recuperação, backups externos cifrados e RPO/RTO.
5. Auditoria independente, TLS, ingress e aprovação institucional/LGPD.
6. Inspeção AWS somente sob autorização própria; virada com backup final, uma
   instância operacional, rollback comprovado e ativação por integração.
Nenhuma autorização de produção é inferida deste relatório.

## Resultado final de validação local
Python 3.13.17. Comando efetivamente usado, somente pelo executor oficial:

```sh
/usr/bin/env -i PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=pt_BR.UTF-8 \
  PYTHONDONTWRITEBYTECODE=1 MA_AMBIENTE=testes \
  /Library/Frameworks/Python.framework/Versions/3.13/bin/python3 -B \
  scripts/ma.py --ambiente testes testes protecao
```

Execução final: código 0, 44 testes externos aprovados em 13,963 s (42 do Guardião
mais as duas pontes). A ponte da aplicação executou 478 aprovados e 19 ignorados
em 8,84 s; a ponte Lightsail executou 30 aprovados em 0,937 s. Não somar as pontes
como casos independentes adicionais aos testes internos. Os 19 ignorados exigem
PostgreSQL descartável e não foram exercitados. Nenhum banco PostgreSQL foi iniciado.

Duas execuções anteriores tiveram falha na asserção antiga que esperava três erros
para uma configuração que agora corretamente produz quatro alertas; o diagnóstico
da primeira execução estava oculto pela ordem de impressão da ponte. A ponte passou
a imprimir o resultado sintético antes da asserção, e o teste agora exige o conjunto
exato dos quatro erros, sem reduzir validações. Todas as verificações finais passaram.

## Arquivos desta integração
Alterados (sem substituir a configuração de desenvolvimento):
- app/assessor/{politica_operacional,config,main,agendador,automacoes,processamento}.py
- app/assessor/canais/evolution.py
- app/assessor/google/{oauth,calendar,sheets}.py
- app/assessor/microsoft/oauth.py
- app/assessor/ia/{provedor,cerebro}.py
- app/tests/conftest.py e app/tests/test_app_visual.py
- tests/lightsail/test_configuracao_proposta.py
- preparation/lightsail-24h/{compose.production.yml,compose.production.override.yml,
  backup-postgres.sh,validar-modelo-compose.py,PLANO.md,PLANO-MIGRACAO.md,OPERACAO.md,
  VALIDACAO-LIGHTSAIL.md,IMPLEMENTACAO-CONTROLADA.md,PLANO-RESTAURACAO.md,DOCKERIGNORE-PROPOSTO.txt}
Criados:
- scripts/testar-lightsail-local.py
- tests/protecao/test_lightsail.py
- tests/lightsail/test_integracao_operacional.py
- preparation/lightsail-24h/INTEGRACAO-20261107.md

Próximas autorizações: validação fechada de Compose config com valores sintéticos,
ensaio de restauração descartável, tratamento específico do backup VS Code e,
separadamente, eventual inspeção AWS. Não executar ações recusadas como alternativa.
