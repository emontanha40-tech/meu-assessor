# MATRIX-GUARD-05 — autenticação e estabilidade H/I

Data: 13/11/2026. **GO técnico para retomar MA-UNIFICADO-08; não é GO para implantação.**

## Preflight e preservação

Comandos executados exclusivamente pelo ma.py, com inicialização mínima explícita
da MATRIX-ENV-03. Leituras e edições de arquivos foram feitas por ferramentas de
arquivo, sem comandos externos de inspeção ou testes diretos.

Diagnóstico, validar, git identidade e git status retornaram 0. Raiz física/Git:
`/Users/Windows/Documents/Meu assessor/Projetos/meu-assessor`; branch
`dev/python-3.14.10`; HEAD `da9bc30747ed62cc83717620f72b4d4d0afc5d3c`.
Alterações anteriores preservadas. A árvore de colaboração continha somente o
agente raiz; isso não é um monitor universal de editores ou processos externos.

## Causas comprovadas e correções

### Autenticação

O teste antigo dizia reutilizar o mesmo código, mas chamava duas vezes o helper
`entrar`, que recalcula TOTP pelo relógio corrente. Na virada de 30 segundos,
dois códigos distintos podem ser aceitos corretamente. A reprodução controla o
relógio tanto na rota quanto no serviço: dois códigos de passos adjacentes retornam
200; o mesmo payload reapresentado após a virada retorna 401. O teste antigo agora
reapresenta exatamente o mesmo payload, sem mudar a expectativa de rejeição.

A investigação também comprovou uma falha independente na aplicação: duas sessões
ORM que leram o mesmo último passo antes de atualizar conseguiam criar duas sessões
de login com o mesmo TOTP. A regressão sincroniza duas threads após a leitura do
usuário, em conexões independentes de SQLite descartável. Antes da correção,
retornou dois tokens e falhou. Não se tratava de cache global ou reutilização de
fixtures: era uma verificação seguida de escrita sem condição atômica.

`codigo_valido` agora faz UPDATE condicional no banco: último passo menor que o
passo apresentado, mesmo usuário, segredo cifrado e hash da senha. Somente uma
linha alterada autoriza consumo. O campo ORM é expirado após sucesso. O consumo
fica na mesma transação do chamador; rollback não confirma um consumo. Não houve
migração, mudança de janela TOTP, senha ou segredo real. Login, reconfirmação e
os consumidores existentes usam a mesma função.

Regressões adicionais verificam replay com cache ORM antigo e rollback seguido de
novo consumo e rejeição após commit. O vetor público sintético fixo nos testes de
fronteira evita coincidência aleatória entre códigos adjacentes.

### H/I

O construtor C2 lia o snapshot inicial sem coordenar com os escritores. Um escritor
com flock exclusivo podia substituir `eventos.json` entre open e fstat do leitor.
O inode antigo ficava sem links; a verificação de arquivo regular recusava-o e o
construtor levantava C2_JOURNAL. No processo H/I esse erro não era capturado como
resposta, resultando no timeout da fila observado anteriormente.

A nova regressão força exatamente essa interlevação usando eventos e um escritor
com descritor independente. Antes da correção, reproduziu C2_JOURNAL no construtor.
Agora a leitura inicial adquire flock compartilhado, confere a integridade e lê
antes de liberar. O escritor concorrente é recusado com D_OCUPADO; após liberar
o leitor, uma nova solicitação pode consumir a autorização exatamente uma vez.
Permanecem todas as verificações de links, identidade, protocolo, hashes, cota e
persistência. Não foram adicionados retries, skips ou aceitação de corrupção.

## Execução e regressões

Foram adicionados dois roteiros de lista fechada, somente em ambiente testes e
com hook obrigatório:

```text
ma.py --ambiente testes testes guard05-autenticacao
ma.py --ambiente testes testes guard05-hi
ma.py --ambiente testes testes protecao
```

O primeiro seleciona somente test_api.py e test_totp_consumo.py no roteiro existente
de regressão local: SQLite sintético, diretório temporário, chaves de teste, plugins
externos desativados e rede recusada. O segundo roda o laboratório H/I nas ordens
normal, reversa e intercalada. Não admite nomes de arquivo, caminhos ou comandos
livres. Testes novos do dispatcher conferem comando fixo, hook e recusa de flags.

Durante a preparação, o roteiro H/I inicialmente recusou GIT_CONFIG_NOSYSTEM,
pois o ambiente reservado aos subprocessos Git havia sido passado a um roteiro
que revalida a entrada. A construção do ambiente desses dois novos filhos foi
corrigida para a lista explícita PATH e PYTHONDONTWRITEBYTECODE, como nas pontes
existentes. Nenhuma variável proibida foi liberada na política de entrada.

| Verificação | Resultado |
|---|---|
| Reprodução de autenticação antes da correção, com relógio da rota controlado | 20 aprovados, 1 falha: dois tokens concorrentes |
| Reprodução determinística H/I antes da correção | C2_JOURNAL no ponto observado, código 1 |
| Autenticação específica após correção | 23 aprovados, código 0 |
| H/I normal | 16 aprovados, código 0 |
| H/I reversa | 16 aprovados, código 0 |
| H/I intercalada | 16 aprovados, código 0 |
| Suíte integral protegida final | 114 verificações aprovadas, 23,796 s, código 0 |
| Diagnóstico e validar finais | ambos 0; contexto e hook aprovados |
| Git identidade, status e verificar finais | todos 0 |

Os testes específicos também integram as pontes da suíte integral, que passou após
o último ajuste da fixture TOTP. Contagens de pontes não devem ser somadas novamente
como verificações internas da proteção. A suíte não homologa PostgreSQL real ou
operações de containers. Nenhum teste foi ignorado para encobrir as falhas tratadas.

## Arquivos desta missão

- app/assessor/api/acesso.py — consumo transacional condicional do TOTP.
- app/tests/test_api.py — replay do payload fixo.
- app/tests/test_totp_consumo.py — cinco regressões sintéticas.
- scripts/protecao/autocorrecao_c2.py — snapshot inicial protegido por leitura compartilhada.
- tests/matrix_hi/test_preparacao.py — reprodução determinística da corrida.
- scripts/ma.py — duas seleções fixas de testes, com hook obrigatório.
- scripts/testar-fundacao-autorizacao.py — seleção fechada de autenticação.
- scripts/testar-matrix-hi.py — seleção fechada das três ordens.
- tests/protecao/test_guard05.py — dois métodos de segurança dos novos roteiros.
- docs/matrix-guard-05.md — este relatório.

As alterações foram feitas sobre o estado inicial pendente, sem substituição geral,
commit, descarte ou limpeza de arquivos do proprietário.

## Integridade e retomada

Política e fonte do hook mantiveram os hashes de referência:

```text
771aa1c5aa9fc5164b5177e912cacbbac06ccec9e87f3915aa4dad7e04a8134e  scripts/protecao/politica.json
cf76297663b8875450cc6fb359f307ea4ec78d29a2873b6b86eeeb09019981c3  scripts/protecao/pre-push
```

O patch base-producao.patch e PRODUCAO-4-ARQUIVOS.sha256 também permaneceram intactos.
Nenhuma exceção de ambiente, acesso a produção, mudança de MFA real, container,
banco real, push, deploy ou ativação maUnificado foi realizada.

As duas falhas estão explicadas e cobertas por reproduções determinísticas; a suíte
integral passou. Está liberada a retomada técnica da MA-UNIFICADO-08.

Na retomada, conferir novamente o estado e os contratos da v3. A montagem usa base
e patches fixos; não incorpora automaticamente a correção feita em acesso.py no
working tree. Essa diferença precisa ser reconciliada explicitamente sem apagar
a referência dos quatro hashes de produção. As ações reais de testes/dry-run v3,
rollback de serviço e eventual homologação PostgreSQL continuam pendentes. Nenhum
resultado desta missão autoriza implantação.
