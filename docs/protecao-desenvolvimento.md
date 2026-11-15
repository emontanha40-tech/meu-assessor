# Proteção local do desenvolvimento — Meu Assessor

Implementação autorizada em 05/11/2026. Nenhum commit, push, merge, deploy, migração real,
acesso a serviços reais, alteração global ou alteração de `.env` faz parte da instalação.

## Estado e escopo

O guardião usa o caminho físico `/Users/Windows/Documents/Meu assessor/Projetos/meu-assessor`, o diretório Git
cadastrado localmente e a branch exata `dev/python-3.14.10`. Mudanças de branch ou worktree
exigem revisão do cadastro, não edição automática para fazer uma verificação passar.
Somente desenvolvimento e testes são ambientes operacionais permitidos. Homologação,
produção, ambiente ausente e ambiente desconhecido são recusados.

O arquivo `.ma/contexto.local.json` contém apenas caminhos e identificação, sem segredos.
É ignorado pelo Git. Não é uma assinatura criptográfica nem fronteira contra um usuário
que possa alterar os próprios arquivos. A política está em `scripts/protecao/politica.json`.

O instalador não altera `core.hooksPath`. Na presença dessa configuração ou de pre-push
diferente, ele para antes da instalação para preservar a integração existente. Reexecução
com conteúdo idêntico é aceita; conteúdo divergente é preservado. Na primeira etapa, a escrita do pre-push foi bloqueada pelo sandbox. Após autorização
específica, o hook foi instalado com a regra de proteção das branches principais. Não havia
hook preexistente para copiar; o cadastro local anterior foi preservado em
`.ma/contexto.pre-push-anterior.json`. O diagnóstico verifica presença, conteúdo e execução.

## Comandos

Execute a partir da raiz física ou de um subdiretório do mesmo repositório. Exemplos para zsh:

```zsh
/Library/Frameworks/Python.framework/Versions/3.13/bin/python3 -B /Users/Windows/Documents/Meu assessor/Projetos/meu-assessor/scripts/ma.py --ambiente desenvolvimento diagnostico
/Library/Frameworks/Python.framework/Versions/3.13/bin/python3 -B /Users/Windows/Documents/Meu assessor/Projetos/meu-assessor/scripts/ma.py --ambiente desenvolvimento git status
/Library/Frameworks/Python.framework/Versions/3.13/bin/python3 -B /Users/Windows/Documents/Meu assessor/Projetos/meu-assessor/scripts/ma.py --ambiente desenvolvimento git verificar
/Library/Frameworks/Python.framework/Versions/3.13/bin/python3 -B /Users/Windows/Documents/Meu assessor/Projetos/meu-assessor/scripts/ma.py --ambiente testes testes protecao
```

Git permite somente `status`, `diff`, `verificar`, `log`, `inventario` e `exclusoes`. Não aceita comandos arbitrários,
opções adicionais, push, reset, clean, merge ou troca de branch. Docker permite somente
`docker versao`, que consulta a versão do cliente sem acessar o daemon, e a ação fechada
`docker validar-lightsail`, descrita ao final. Nenhum comando Docker arbitrário foi liberado. Operações `sensivel`
sempre falham. Não há opção `--force` ou variável de aprovação para liberar operações críticas.

### Piloto documental C.1

A admissão adicional `--ambiente desenvolvimento piloto-c1` tem gramática exata,
sem argumentos de fonte, destino ou transformação. Seu contrato imutável aceita
somente `docs/guardiao-matrix-2/ETAPA-C.md`, até 8.192 bytes, com SHA-256
`d134a7317e3fc4a5046c7ab100be93c817517c919ca3337a56c0f09ebaaedc4e`.
A fonte é aberta somente para leitura, com recusa de links simbólicos e múltiplos
hardlinks. Hash e identidade são conferidos repetidamente; divergências bloqueiam.
O contrato sintético anterior permanece separado e inalterado.

Somente uma cópia criada em `/private/tmp/ma-autocorrecao-c1-*` pode receber
normalização CRLF para LF e uma única quebra final. Comparação exata da transformação,
tokens, diff e reversão lógica verificam o resultado. Arquivos são criados exclusivamente,
sem substituir fontes. Artefatos próprios ficam preservados para revisão; limpeza significa
fechar descritores, sem apagar alterações concorrentes. O relatório contém evidências técnicas.

O executor verifica contexto de desenvolvimento e hook íntegro antes da admissão;
uma capacidade interna expira e só pode ser consumida uma vez. Isso não constitui
autorização assinada independente, sandbox novo ou bloqueio persistente de novas
invocações. Cada nova execução real exige autorização do proprietário. A autorização C.1
abrange uma execução após testes aprovados, sem ativar autocorreção geral.
Os testes sintéticos C.1 integram `--ambiente testes testes protecao` por ponte fixa.
Não se deve executar o piloto real para testar a implementação.

O comando `testes python314` chama o roteiro isolado já existente, com ambiente limpo,
socket local explícito e diretório Docker isolado. Não usa Compose, credenciais Docker
pessoais ou `.env`. Exige acesso ao socket do Docker e pode baixar imagens/pacotes públicos.
Não foi executado nesta instalação para evitar solicitar acesso adicional ao daemon.
Não envolve endpoints de produção; falhas de permissão devem ser reportadas, não contornadas.

Variáveis herdadas de contexto Git (como `GIT_DIR`, `GIT_WORK_TREE` e `GIT_CONFIG*`)
ou com prefixos `DOCKER_` e `COMPOSE_` bloqueiam o guardião;
`MA_AMBIENTE` contraditório também bloqueia. Elas não são removidas silenciosamente na
entrada. Ao receber esse alerta, use uma sessão sem essa configuração após conferir sua
origem. Na sessão Codex desta instalação havia `COMPOSE_PROJECT_NAME`, e a recusa foi
testada. Os processos filhos permitidos recebem somente variáveis enumeradas, sem chaves
de IA, banco, HOME pessoal ou endpoints herdados.
A validação de entrada aceita `HOME`, `USER` e `LOGNAME`, variáveis normais de identidade
no macOS e no VS Code. Elas não são propagadas aos subprocessos protegidos: a função
`ambiente_limpo()` constrói uma lista explícita independente do ambiente recebido.
Credenciais, contextos Git/Docker/Compose e `GIT_PAGER` continuam provocando recusa na
entrada; não há remoção silenciosa dessas variáveis para obter aprovação.
Variáveis auxiliares como `GIT_ASKPASS` do VS Code não provocam bloqueio, mas também não
são repassadas aos filhos; o Git protegido é somente de leitura e não solicita credenciais.

## Terminal e VS Code

As cinco tarefas estão em `.vscode/tasks.json`, com execução `process`, executável e script
absolutos, ambiente explícito e diretório do workspace sujeito à validação do guardião:

- MA — Diagnóstico Seguro
- MA — Desenvolvimento
- MA — Testes Isolados (suíte das proteções, sem Docker)
- MA — Verificação Git
- MA — Validação de Ambiente

O perfil local `MA — Sessão protegida` é o padrão do Terminal integrado neste workspace.
Feche e reabra o terminal para carregá-lo. A tarefa Desenvolvimento e o comando abaixo
também abrem a sessão no Terminal do macOS, sem alterar arquivos globais do zsh:

```zsh
/Library/Frameworks/Python.framework/Versions/3.13/bin/python3 -B /Users/Windows/Documents/Meu assessor/Projetos/meu-assessor/scripts/ma.py --ambiente desenvolvimento desenvolvimento
```

O prompt mostra projeto, diretório físico, branch, ambiente e alerta antes de cada comando.
O nome visual da aba não é usado como identificação. A sessão ignora configurações pessoais
e não herda credenciais. A função `ma` é apenas um atalho ao mesmo script; requer os mesmos
argumentos, inclusive `--ambiente`. Para sair, use `exit`.

Desenvolvimento abre um shell; **não inicia a aplicação**. O Compose atual contém dados
pastorais e o Dockerfile executa Alembic no comando padrão. Uma configuração de aplicação
totalmente fictícia deverá ser implementada e homologada separadamente antes de autorizar
inicialização pela ferramenta. Tarefas não fazem migrações nem acionam automações.

## Verificação de atividade

`validar` e `diagnostico` retornam 0 quando contexto e hook estão corretos; 2 para bloqueio
de contexto e 3 para hook pendente ou alterado. O indicador fica em alerta se o hook estiver
pendente. Os comandos protegidos de leitura e testes continuam disponíveis, mas não se
deve interpretar isso como instalação completa do pre-push.

O hook instalado bloqueia atualização e exclusão dos destinos `refs/heads/main` e
`refs/heads/master`, inclusive por refspec partindo de outra branch ou em lote. Permite
outros destinos, inclusive branches de desenvolvimento; entrada vazia não tem atualização
a bloquear. Entrada malformada é recusada. Não testa conexão com remoto. O comando
protegido `ma ... git push` continua indisponível: permitir pelo hook não autoriza o agente
a executar um push. O hook pode ser simulado diretamente, sem executar `git push`.

Se `core.hooksPath` for alterado posteriormente, o Git pode deixar de usar esse hook.
O diagnóstico passa a informar pendência quando encontra essa configuração local. Não a altere
sem revisar a instalação; clientes podem fornecer configurações diferentes das verificadas.

## Testes e limites

Os testes em `tests/protecao/test_protecao.py` usam repositórios temporários fictícios.
Cobrem contexto positivo, subdiretório, outro repositório, diretório externo, link para
fora, raiz e Git divergentes, main/outra branch, HEAD destacado, ambiente contraditório,
variáveis herdadas, remoção de segredos dos filhos, bloqueios Git/Docker/sensíveis,
pre-push recusando destinos e instalação que preserva conteúdo existente. Nenhum push
real é executado. O teste pode criar um commit apenas no repositório fictício descartável.

Estas proteções previnem erros ao usar os caminhos previstos. Não interceptam `rm`,
`git`, `docker`, `alembic`, Python ou SSH executados diretamente. Não bloqueiam operações
no Docker Desktop, Finder, outros terminais ou processos. `--no-verify`, alteração ou
remoção do hook e mudanças de configuração Git podem contornar o pre-push. Labels de
terminal e `AGENTS.md` são alertas/instruções, não barreiras de acesso.

Não foi instalado filtro universal de comandos, monitoramento de todos os processos,
bloqueio remoto de branch ou sistema que reconheça credenciais reais pelo conteúdo.
O controle preventivo consiste em recusar operações não enumeradas e não repassar
credenciais aos processos autorizados. O sandbox do Codex permanece ativo; ele não
impede necessariamente exclusões dentro de áreas onde a sessão já pode escrever.

## Manutenção e reversão

Não mude configurações globais. Antes de alterar esta camada, registre o estado dos
arquivos e confirme que nenhuma configuração de outro trabalho será substituída.
Uma reversão futura deve retirar apenas arquivos desta instalação, conferir o conteúdo
do pre-push antes de removê-lo e preservar o plano técnico e todos os dados anteriores.
Não use `git clean`, `reset --hard`, exclusão de volumes ou limpeza geral para desinstalar.
Não há rotina destrutiva de desinstalação automática nesta versão.

## Evidência desta instalação

- 21 testes automatizados aprovados, com dados e repositórios fictícios.
- Cinco verificações adicionais do executável real recusaram produção, reset, Compose,
  migração e diretório externo, com código 2 e sem executar a operação solicitada.
- Abertura e saída do shell interativo aprovadas; indicador mostrou projeto e alerta
  do hook pendente. Um conflito inicial de variáveis do próprio lançador foi corrigido
  e recebeu teste de regressão.
- Consulta protegida da versão do cliente Docker aprovada, sem acesso ao daemon.
- Sintaxe zsh e verificação de espaços do Git aprovadas.
- Instalação de `.git/hooks/pre-push` bloqueada por permissão do sandbox; nenhuma
  elevação foi tentada. Conteúdo do hook testado somente em repositório fictício.
- Interface gráfica do VS Code não foi operada; tarefas e configurações JSON foram
  verificadas por testes, e o lançador foi exercitado por subprocesso local.
- Suíte Python 3.14/PostgreSQL não repetida nesta instalação; não houve acesso ao Docker
  daemon, a banco ou às integrações reais. Código funcional da aplicação não foi alterado.

## Finalização do pre-push

Instalação concluída após autorização específica do proprietário, em `dev/python-3.14.10`.
Fonte revisável: `scripts/protecao/pre-push`; cópia executável local: `.git/hooks/pre-push`.
Nenhum hook preexistente foi encontrado. Nenhuma configuração global foi modificada.

A suíte foi ampliada para 22 testes. Simulações diretas do hook instalado verificam main,
refspec de desenvolvimento para main, exclusão e lote misto bloqueados; desenvolvimento
e ausência de atualizações permitidos. Nenhum teste envia dados ao GitHub. A permissão
concedida pelo hook não comprova conectividade, credenciais ou autorização do servidor.
O bloqueio remoto de branch continua sendo uma proteção separada, não instalada aqui.

## Consulta isolada do hook

`hook_ativo()` consulta `git config --local --get core.hooksPath` com o mesmo ambiente
mínimo usado nas demais consultas Git, sem HOME pessoal ou credenciais herdadas.
A verificação detecta a configuração local e confere o arquivo do hook cadastrado;
não comprova a configuração efetiva de outros clientes Git, que podem carregar
configurações globais, de sistema ou opções próprias. Nenhum hook é executado nessa consulta.

O comando `desenvolvimento` continua validando a entrada antes de construir o shell
isolado. A aceitação das três variáveis normais não libera `GIT_PAGER` nem outros
contextos proibidos, e não representa autorização para limpar o ambiente automaticamente.

## Inventário privado e regras de exclusão

As ações `git inventario` e `git exclusoes` não aceitam argumentos adicionais. Ambas
validam o contexto e exigem também o hook cadastrado íntegro antes de consultar metadados.
Usam `/usr/bin/git`, sem shell, com ambiente mínimo e opções internas fixas:

- `ls-files --cached -z`: nomes presentes no índice, não conteúdo de blobs.
- `ls-files --others -z`: nomes não rastreados, inclusive ignorados.
- `check-ignore --no-index --verbose --non-matching -z --stdin`: regra aplicável
  aos nomes anteriores e aos alvos técnicos `.env` e
  `app/credenciais/google_oauth_client.json`, mesmo se rastreados.

O protocolo usa bytes e delimitadores NUL, sem interpretar nomes como opções. Retorno 1
é aceito somente na consulta de exclusões, quando não há correspondência de regra.
No modo verbose utilizado, uma regra negada também pode ser reportada com retorno 0:
correspondência não equivale a exclusão efetiva. Padrão positivo classifica como ignorado;
padrão iniciado por `!` classifica como não ignorado; os três campos vazios de regra
indicam ausência de correspondência. Erros reais, respostas incompletas e inconsistências
interrompem a ação. Regras negadas não significam exclusão. A saída bruta, padrões e origem das regras nunca
são publicados. Os relatórios JSON mostram contagens e somente os dois caminhos técnicos
fixos; `.ma/` aparece apenas nas contagens. Nomes privados não são expostos.

As duas ações compartilham o levantamento privado, identificado pelo campo `acao`;
`exclusoes` acrescenta a classificação fechada do backup técnico descrita abaixo.
Rastreado com regra de exclusão continua rastreado. Arquivo ausente no inventário não é
necessariamente existente: os alvos fixos são consultados mesmo quando ausentes.
A detecção de temporários é heurística por nome (`.backup`, `.bak`, `.tmp`, `.log`, `~`),
não aprovação automática para excluir ou versionar. A consulta pode enumerar muitos
arquivos ignorados; não lê seus conteúdos, não verifica histórico e não certifica ausência
de segredos em arquivos de código. As regras locais podem incluir fontes adicionais do
Git; os relatórios não publicam seus caminhos ou conteúdo. Não há acesso remoto.

Essas permissões não autorizam escrita, configuração, filtros externos, argumentos livres
ou execução de hooks. Os controles continuam locais e não interceptam comandos diretos.
A implementação e os testes novos aguardam validação autorizada antes do uso no projeto real.

### Backup técnico fixo no relatório de exclusões

Somente `git exclusoes` acrescenta `backup_tecnico`, referente exclusivamente a
`.vscode/settings.json.backup-20261105-134139`. Não aceita caminhos adicionais.
O alvo é incluído na consulta de regras mesmo quando ausente do inventário, sem abrir
seu conteúdo. O relatório informa presença no inventário, rastreamento, regra efetiva,
condição não rastreado/não ignorado e contagem de temporários desprotegidos fora do alvo.
Essa contagem considera somente não rastreados e não ignorados da heurística existente.
Ausência no inventário não é prova absoluta de inexistência física; uma regra pode cobrir
um alvo ausente. Rastreamento e exclusão são estados independentes. Os nomes dos demais
temporários e regras brutas não são publicados. A saída de `git inventario` é preservada.
A classificação nova aguarda homologação isolada antes de consulta no repositório real.

## Validação fechada de Compose Lightsail — implementação, Etapa A

Ação: `docker validar-lightsail`. Implementada sob autorização específica; execução
real de Compose NÃO autorizada nesta etapa. O comando futuro, somente após aprovação:

```sh
/usr/bin/env -i PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=pt_BR.UTF-8 \
  PYTHONDONTWRITEBYTECODE=1 MA_AMBIENTE=desenvolvimento \
  /Library/Frameworks/Python.framework/Versions/3.13/bin/python3 -B \
  scripts/ma.py --ambiente desenvolvimento docker validar-lightsail
```

Executar somente na raiz do Meu Assessor. Os argumentos acima são fechados; nenhuma
flag extra, caminho, arquivo ou subcomando é aceito. Contexto/ambiente/branch continuam
validados pela mesma função; hook pre-push íntegro é obrigatório para a ação nova.
A sessão principal não é alterada. Variáveis proibidas continuam recusadas na entrada.

Implementação auxiliar: `scripts/protecao/compose_lightsail.py`. Só lê os dois YAML
fixos de preparation/lightsail-24h, base antes do override; recusa links e referências
externas como env_file/include/extends/configs/provider. Contextos reais app/init e o
script de backup são verificados por metadados, sem copiar dados ou credenciais.
As cópias temporárias preservam a estrutura relativa; contextos ficam vazios, e
script/passfile são fictícios. Isso valida o modelo e a resolução dos caminhos, não
homologa build, conteúdo das imagens ou execução dos serviços.

O processo usa o Docker cadastrado, sem shell, e somente a sequência fixa compose
config --format json, com os dois -f na ordem definida, --env-file /dev/null,
--profile '*' (inspeciona todos os perfis, sem os iniciar) e nome de projeto isolado.
HOME, DOCKER_CONFIG, TMPDIR e passfile são exclusivamente temporários; ambiente é
construído do zero com valores sintéticos e COMPOSE_DISABLE_ENV_FILE=1.

Sandbox macOS /usr/bin/sandbox-exec é OBRIGATÓRIO: deny-default, deny network*,
leitura de dados restrita aos temporários e recursos do sistema/Docker; não permite
ler o repositório real, .env pessoal, .docker pessoal, chaves ou credenciais. Escrita
restrita ao temporário. Endpoint Docker aponta para socket inexistente no temporário;
a negação de rede também cobre sockets Unix. Não há fallback direto se o sandbox
falhar, estiver indisponível ou se o cliente/plugin não funcionar sob essas restrições.
A lista de recursos de leitura/execução é fixa; instalações diferentes podem ser
bloqueadas e precisam de revisão, nunca ampliação automática.

A saída bruta stdout/stderr não é publicada. Retornos: JSON com status e verificações
booleanas (serviços/perfis/redes/portas/montagens/caminhos/dependências/ambiente/fontes
externas), código 0 para aprovado; 2 para reprovação/bloqueio. Falhas, timeout, protocolo
inválido e arquivos ausentes bloqueiam; limite de resposta de 2 MiB e timeout 30 s.
Mensagens não incluem conteúdo, valores recebidos ou stderr do cliente.

Os testes da ação usam exclusivamente subprocessos simulados e executáveis fictícios
não Docker. A descoberta oficial `ma --ambiente testes testes protecao` mantém as
regressões anteriores e inclui os testes novos. Sandbox e Compose REAIS só poderão
ser homologados na Etapa B. A camada não intercepta comandos diretos de outras apps,
nem protege contra um proprietário que altere os scripts ou recursos permitidos.

### Evidência da Etapa A

Execução final pelo comando protegido `ma --ambiente testes testes protecao`,
Python 3.13.17: 61 verificações aprovadas em 14,231 s, exit 0. Inclui 17 casos novos
mockados; pontes: aplicação 478 aprovados/19 ignorados (8,85 s), Lightsail 30 aprovados
(1,206 s). As 42 regressões anteriores permaneceram inalteradas e aprovadas.
Hashes dos dois YAML são fixados no módulo; divergência exige nova revisão, sem
argumento ou variável para substituir o conteúdo aprovado. Nenhum Docker real foi
executado. A operação real no sandbox continua pendente da Etapa B.

## Diagnóstico estruturado da ação Lightsail — melhoria autorizada

Esta revisão não autoriza repetir a ação real. Somente implementação e testes com
subprocessos simulados. O comando, os dois YAML/hash, o ambiente e o perfil do sandbox
permanecem restritos como na Etapa A. Nenhum probe de versão/plugin foi acrescentado.
A disponibilidade real do plugin é confirmada somente pelo comando final; antes disso
permanece nao_verificado. Não há fallback, retry ou leitura de stderr de tentativa anterior.

Erros retornam JSON sanitizado com `status: bloqueado`, `erro.codigo`, `erro.etapa`,
`erro.mensagem` e estados das oito etapas. Reprovação de modelo mantém status reprovado
com verificações booleanas e E07_CONFIGURACAO. Códigos/nomes/mensagens vêm de constantes;
stdout/stderr bruto é usado apenas em memória e não é copiado ao relatório ou a arquivos.
Código de saída continua 2 para recusa/reprovação e 0 para aprovação.

| Etapa | Códigos | Interpretação |
|---|---|---|
| 1 — contexto/integridade | E01_CONTEXTO, E01_HOOK, E01_ARGUMENTOS, E01_FONTES | contexto, hook, entrada ou YAML fixos recusados |
| 2 — executável | E02_EXECUTAVEL | cliente cadastrado ausente/inválido |
| 3 — plugin | E03_PLUGIN | resposta conhecida do cliente indica Compose indisponível |
| 4 — ambiente sintético | E04_AMBIENTE | temporário, cópias ou variáveis sintéticas não preparados |
| 5 — sandbox | E05_INDISPONIVEL, E05_PREPARACAO, E05_APLICACAO, E05_INICIO | indisponibilidade, perfil, indício de recusa ou falha ao iniciar |
| 6 — execução | E06_COMPOSE, E06_TIMEOUT, E06_INDETERMINADO, E06_INESPERADO | rejeição indicada, timeout, origem incerta ou exceção inesperada |
| 7 — resposta | E07_PROTOCOLO, E07_LIMITE, E07_CONFIGURACAO | JSON/modelo inválido, limite ou reprovação |
| 8 — limpeza | E08_LIMPEZA | remoção dos temporários não confirmada; nunca retornar sucesso |

Em falha de limpeza, codigo_anterior preserva o código conhecido anterior, sem texto
bruto. Não há tentativa alternativa de limpeza fora do TemporaryDirectory criado.
Estados possíveis: nao_executado, nao_verificado, preparado, aprovado e reprovado.
Preparar o perfil não comprova aplicação bem-sucedida do sandbox. Limpeza aprovada
significa remoção concluída ou ausência de temporário criado pela ação.

Classificação de stderr usa somente assinaturas fixas, limitadas aos primeiros 64 KiB.
Mensagens localizadas, falhas do carregador, sinais, stderr vazio ou textos diferentes
podem resultar em E06_INDETERMINADO. Assinaturas são indícios, não prova independente
da origem do erro. Não classificar genericamente todo "Operation not permitted" como
sandbox. A falha real anterior continua indeterminada: não foi reexecutada nesta revisão.

## Evidência de validação desta revisão
Execução somente pelo executor oficial, em sessão mínima autorizada:
`scripts/ma.py --ambiente testes testes protecao`, Python 3.13.17.
Resultado: código 0; 69 verificações protegidas aprovadas em 15,448 s, incluindo
25 casos mockados da ação (17 preservados e oito métodos novos com múltiplos cenários).
Ponte aplicação: 478 aprovados e 19 ignorados, 9,45 s. Ponte Lightsail: 30 aprovados,
1,339 s. Pontes não devem ser contadas novamente como testes independentes internos.
Nenhuma ação Docker real foi executada. A verificação protegida de diferenças retornou 0.

Comparação SHA-256 confirmou: _perfil e _ambiente idênticos; funções anteriores de
ma.py, exceto o despacho main autorizado para emissão de diagnóstico, idênticas.
Política JSON, AGENTS.md, fonte pre-push, testes anteriores do Guardião, Compose de
desenvolvimento e os dois YAML Lightsail permanecem com os mesmos hashes.

A falha anterior não foi reanalisada por saída bruta e continua sem causa confirmada.
Na próxima execução autorizada, E05_APLICACAO poderá indicar assinatura de recusa do
sandbox, E03_PLUGIN indisponibilidade indicada do plugin, E06_COMPOSE rejeição indicada
do modelo, ou E06_INDETERMINADO quando a evidência não permitir distinguir. Não há
promessa de identificar qualquer falha de sistema; não ampliar permissões para isso.

## Matrix 2.0 — camada consultiva A/B

Arquitetura e matriz: [guardiao-matrix-2/ARQUITETURA.md](guardiao-matrix-2/ARQUITETURA.md).
Resultados: [guardiao-matrix-2/ENTREGA-A-B.md](guardiao-matrix-2/ENTREGA-A-B.md).
As oito skills locais e a memória técnica informam a análise; não concedem privilégios.
Não há novos comandos, ambientes ou autorizações. ma.py e política permanecem idênticos.
O relatório de bloqueio Compose acrescenta analise_contextual; falha nessa análise mantém
recusa e isolamento. Nenhuma autocorreção ou reutilização de evidência libera execução.
Etapas C/D/E e repetição da validação real exigem novas autorizações específicas.

## Etapa C — somente laboratório sintético

[Contrato e limites](guardiao-matrix-2/ETAPA-C.md),
[entrega e testes](guardiao-matrix-2/ENTREGA-C.md).
O ma admite internamente contrato fixo somente em testes, sem nova ação CLI e sem
raiz/destino livres. Escrita real no projeto continua não ativada. Publicação é de
cópias novas; reversão não reescreve fontes nem apaga artefatos concorrentes.
O procedimento de testes permanece ma --ambiente testes testes protecao.
Nenhuma permissão, hook, regra de ambiente ou sandbox foi flexibilizada.
