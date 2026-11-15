# MATRIX-GUARD-04 — admissão fechada da unidade v3

## Contrato

Entrada exata: `ma.py --ambiente testes unidade-v3 ACAO`, com ACAO em
`conferir`, `montar`, `manifesto`, `rollback`, `testes`, `dry-run`.
Não aceita destino, fonte, flag adicional, comando ou ambiente alternativo.
Contexto e integridade do hook são obrigatórios antes de qualquer operação.
Use a inicialização mínima explicitada em `matrix-env-03-validacao.md`.

| Ação | Resultado |
|---|---|
| conferir | Reconstrói código em temporário novo e compara inventário, bytes e manifesto |
| montar | Monta e confere cópia descartável; não publica unidade persistente |
| manifesto | Retorna inventário SHA-256 completo em JSON, hashes das entradas e base |
| rollback | Monta e confere base preservada sem aplicar patch da rota |
| testes | Executa somente test_assistente_unificado.py sobre a cópia descartável |
| dry-run | Executa somente Compose sintético, com --dry-run e --no-deps app |

As primeiras quatro ações validam o código selecionado, não serviço em execução.
Conferir não certifica a unidade v2 previamente montada, que permanece intocada.
Rollback não restaura nem carrega imagens, bancos ou containers.

Git fica centralizado em `ma.py`: árvore fixa de `cea874f`, blobs regulares de
código com nomes validados. Não há entrada CLI para Git livre. `git identidade`
é uma consulta adicional fixa de raiz e HEAD completo. O montador legado não é
executado nem importado pelas novas operações.

Ordem obrigatória: base Git, base-producao.patch, quatro hashes de produção,
unidade-minima.patch, quatro hashes novamente. Rollback omite somente o segundo
patch. Ambos os patches e o arquivo dos quatro hashes têm SHA-256 fixado no módulo.
O aplicador de unified diff é interno, sem fuzz ou comandos externos.

Somente arquivos de código com extensões enumeradas são selecionados. Dados,
credenciais, .env, links e arquivos especiais não integram a cópia. Assim, o
inventário não equivale ao antigo inventário integral de 174 arquivos da v2.
Destinos são novos em `/private/tmp/ma-v3-*`, fechados ao término. Nenhuma unidade
existente, backup ou manifesto anterior é substituído.

## Isolamento de processos

Testes e Compose exigem sandbox-exec com deny-default e rede negada, inclusive
sockets Unix. Não há fallback direto. Ambiente é construído do zero.
Testes usam SQLite em memória, chaves vazias, plugins externos desativados e apenas
o runtime Python cadastrado e a cópia temporária como fontes de execução.

Compose recebe JSON sintético criado pelo executor, projeto exclusivo, HOME e
DOCKER_CONFIG temporários, --env-file /dev/null, socket inexistente, imagem fictícia,
--no-build e --pull never. Nunca lê Compose pastoral ou .env. O único comando de
subida aparece subordinado a --dry-run; não existe admissão para subida real.
Ausência de daemon isolado pode impedir o plano mesmo em dry-run: isso deve retornar
bloqueio, sem tentar socket real. Um plano sintético aprovado não comprova que
somente app seria recriado no projeto operacional.

## Segurança e limites

Recusas novas retornam código 2 e mensagens de conjunto fechado; stdout/stderr dos
filhos não são publicados. As funções fundamentais de contexto, variáveis proibidas,
ambiente limpo e hook não foram alteradas. Política JSON, fonte do hook, patches e
hashes de preservação permanecem intactos.

Estes contratos não interceptam comandos diretos em outras ferramentas e não são
uma fronteira contra alteração dos próprios scripts. Escrita concorrente hostil
nos arquivos locais não é uma capacidade autorizada. Homologação dos subprocessos
reais deve ser distinguida dos testes com mocks; nenhuma aprovação simulada permite
contornar uma recusa real.

## Resultados em 13/11/2026

Raiz física e Git: `/Users/Windows/Documents/Meu assessor/Projetos/meu-assessor`.
Branch: `dev/python-3.14.10`. HEAD: `da9bc30747ed62cc83717620f72b4d4d0afc5d3c`.
Verificação oficial ao término: diagnostico, validar, git identidade, git status
e git verificar retornaram código 0; contexto e hook aprovados.
Estado inicial com numerosas alterações anteriores, todas preservadas. Não se
atribuiu autoria dessas alterações sem evidência adicional.

Dez métodos novos cobrem gramática positiva e negativa de cada ação, contexto,
hook, confinamento dos caminhos, Git fechado, preservação dos bytes, hash de fonte,
hardlink, manifesto adulterado/extra/ausente/link, patch divergente e sem quebra
final, preservação dos quatro hashes, sandbox obrigatório, plano com outro container
e ausência de fallback. Subprocessos Python/Compose nesses testes são simulados.

Histórico transparente da suíte oficial `ma --ambiente testes testes protecao`:

- Primeira execução: 111 verificações, código 1; dois problemas novos corrigidos
  (expectativa de fonte ausente e destino não vazio), além de falha H/I.
- Segunda execução: 111 aprovadas, código 0, em 24,016 s.
- Terceira execução, após a correção do marcador de quebra final: 111 aprovadas,
  código 0. O último ajuste de recusa de plano com outro container veio depois.
- Verificação final: 111 verificações em 39,754 s, código 1; os dez métodos novos
  aprovados, uma falha no laboratório H/I existente. O processo de concorrência
  recebeu `C2_JOURNAL` no construtor e o teste expirou com `_queue.Empty`.
  Não se presume causa raiz nem se aceita a execução verde anterior como substituta.
- Ponte da aplicação: 525 aprovados e 19 ignorados. Essas contagens não são
  testes novos da v3 nem devem ser somadas como verificações internas da proteção.

Evidência final da suíte: `/private/tmp/matrix-guard-04-verificacao.log`.
Não houve alteração dos testes H/I, do journal ou de suas regras para obter sucesso.

Usos reais da admissão, somente montagem descartável, sem serviços:

| Ação | Código | Arquivos | SHA-256 do manifesto JSON canônico |
|---|---|---|---|
| montar | 0 | 169 | a83d03a23775a1f81b2208d482b1749d4e8c924f0c7f739446ef77bb34a5f30d |
| conferir | 0 | 169 | a83d03a23775a1f81b2208d482b1749d4e8c924f0c7f739446ef77bb34a5f30d |
| manifesto | 0 | 169 | a83d03a23775a1f81b2208d482b1749d4e8c924f0c7f739446ef77bb34a5f30d |
| rollback | 0 | 167 | 279c110530311041197a380a8510c4e71b902402e69c6825835f934d062133ba |

Inventário completo de código retornado pela admissão:
`/private/tmp/matrix-guard-04-manifesto.json`. As quatro ações conferiram os quatro
hashes fixos de produção. Uma recusa inicial V3_DIFF identificou o marcador de quebra
final no patch original; o aplicador foi corrigido com teste, sem alterar o patch.

Não foram executados os subprocessos reais das ações testes/dry-run, nem ensaio de
saúde de rollback. A falha final de segurança impede avançar à MA-UNIFICADO-08.

Política e fonte do hook conservam os hashes registrados antes da implementação:

```text
771aa1c5aa9fc5164b5177e912cacbbac06ccec9e87f3915aa4dad7e04a8134e  scripts/protecao/politica.json
cf76297663b8875450cc6fb359f307ea4ec78d29a2873b6b86eeeb09019981c3  scripts/protecao/pre-push
```

Arquivos desta missão: scripts/ma.py, scripts/protecao/unidade_v3.py,
tests/protecao/test_unidade_v3.py e este relatório. Nenhum commit, deploy ou operação
em banco/container real. O montador legado e os artefatos anteriores não foram alterados.

**NO-GO para retomar MA-UNIFICADO-08.** Próximo passo: diagnosticar a falha de
concorrência H/I e corrigir sua causa com revisão específica que preserve os controles;
depois exigir a suíte integral aprovada. Sandbox/Compose reais continuam pendentes de
homologação, sem recorrer ao daemon operacional para completar o dry-run.

## Revisão da admissão — continuação MATRIX-GUARD-04

O contexto foi novamente aprovado pelos comandos oficiais, com a mesma raiz,
branch e HEAD. As admissões anteriores foram preservadas, sem recriá-las.
Foi reforçada somente a leitura de fontes fixas: caminhada por descritores de
diretório com O_NOFOLLOW, arquivo regular obrigatório, recusa de hardlink e FIFO,
e conferência de identidade/metadados antes e depois da leitura. A conferência
de destino também recusa explicitamente arquivos especiais.

Um método negativo adicional verifica symlink, FIFO de fonte e FIFO de destino,
sempre em temporário sintético. Não houve alteração no journal C2 nem no laboratório
H/I. A falha histórica continua relevante até diagnóstico e resolução de sua causa;
uma eventual execução verde não comprova correção de uma falha intermitente.

Resultado desta revisão: `ma --ambiente testes testes protecao`, 112 verificações
em 25,403 s, código **1**. Os 11 métodos específicos da unidade v3 passaram.
O laboratório H/I passou nesta execução, sem alteração de sua implementação.
A ponte da aplicação apresentou 524 aprovados, 19 ignorados e uma falha:
`test_codigo_nao_vale_duas_vezes_e_senha_errada_nao_entra` recebeu HTTP 200 onde
esperava 401 na reutilização do código. Não se conclui causa raiz nem se modifica
MFA, senha ou implementação de autenticação nesta missão. Não houve repetição para
obter uma execução verde. Log: `/private/tmp/matrix-guard-04-revisao.log`.

Diagnóstico, validação, Git root/HEAD, Git status e git verificar mantiveram código
0. Política e fonte do hook mantiveram os hashes anteriores. Arquivos alterados
nesta revisão: unidade_v3.py, test_unidade_v3.py e este relatório; ma.py preservado.

**Decisão mantida: NO-GO.** Não foram executadas as ações reais testes/dry-run nem
retomada a MA-UNIFICADO-08. É necessário diagnosticar a falha de autenticação sem
alterar os segredos/MFA, além de resolver a ocorrência intermitente H/I, e exigir
aprovação integral das verificações antes de homologar as operações restantes.
