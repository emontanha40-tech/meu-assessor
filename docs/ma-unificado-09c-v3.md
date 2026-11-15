# MA-UNIFICADO-09C — sonda Python e dyld: abort resolvido, testes da v3 bloqueados por mime.types

13/11/2026. **O SIGABRT (-6) do dyld foi resolvido sem nova permissão além do módulo aprovado.
A suíte da v3 agora executa inteira no sandbox, mas 3 testes falham por uma negação
específica (leitura de `/etc/apache2/mime.types`). NO-GO técnico para os ensaios restantes
até decisão do proprietário. Nenhuma implantação executada.**

## Fase 0 e integridade

diagnostico, validar, git identidade, git status e git verificar: código 0 no início e no fim.
Branch `dev/python-3.14.10`, HEAD `da9bc30747ed62cc83717620f72b4d4d0afc5d3c`. Hashes idênticos
ao checkpoint: politica.json, pre-push, base-producao.patch, PRODUCAO-4-ARQUIVOS.sha256,
seguranca-totp-v3.patch, validacao-v3.patch e os dois manifestos. `acesso.py` mantém a correção
TOTP da MATRIX-GUARD-05 (`57a0c624…`). `unidade-v3 conferir`: aprovado, 177 arquivos.
`compose_lightsail.py` (perfil do Compose) e `ma.py` não foram alterados.

## Procedência e conteúdo de dyld-support.sb

`/System/Library/Sandbox/Profiles/dyld-support.sb`: `root:wheel`, flag `restricted`, volume de
sistema selado e somente leitura (SIP ativo), 3152 bytes, SHA-256
`bdfc2354c683c8fb95a39e63fbc8610e9739b0256c89ab880564edefbe73a5ce`. Sem imports transitivos;
42 linhas efetivas. Importado pelo `system.sb` e por perfis endurecidos da Apple (blastdoor,
CGPDFService, AudioConverterService.Hardened, quicklook-thumbnail-secure).

Concede somente: leitura/existência/mapeamento executável dos cryptexes e leitura/existência
de seus diretórios ancestrais e de `/`; as syscalls open, openat, fstatat, dup, getfsstat,
__mac_syscall e map_with_linking_np (o acesso a arquivos continua sujeito aos filtros de
arquivo); três comandos fcntl de assinatura de código; uma consulta mac-syscall do Sandbox.
O bloco `apple-internal` não se aplica a esta máquina. Sem escrita, rede, execução,
mach-lookup ou dados do usuário. **Aprovado.** Ressalvas: `Cryptexes/` e `Cryptexes/Incoming/`
são `drwxrwxrwx` (conteúdo ainda sujeito à validação de assinatura do dyld); os ancestrais e
o getfsstat expõem nomes de diretórios e pontos de montagem, nunca conteúdo.

## Permissões efetivamente acrescentadas

Uma única: `(import "/System/Library/Sandbox/Profiles/dyld-support.sb")` no perfil da v3,
verificado antes do uso (hash fixo, dono root, sem escrita para grupo/outros, sem link).
O alvo do único `process-exec` passou do lançador `bin/python3.13` para o executável real
`Python.app/Contents/MacOS/Python` (hash `102f695c…`): troca, não acréscimo. Nenhuma outra
regra de leitura, escrita, rede, mach-lookup ou exec foi adicionada. Perfil do Compose intocado.

## Ação sonda-python

`ma.py --ambiente testes unidade-v3 sonda-python`. Gramática fechada, hook obrigatório.
Roda `python -B -c pass` no executável validado por hash, em diretório descartável vazio,
sem HOME/segredos/rede/shell; registra código, sinal, crash, classificação e tamanhos
(nunca stdout/stderr). Desvio para registro: após a sonda, a mesma ação executa três
controles negativos constantes (rede, escrita fora da área, leitura de uma isca `.env`
**fictícia** fora da área; o `.env` real nunca foi aberto). Foram acrescentadas ao relatório
de falha do isolamento a classe da exceção (lista fixa) e códigos HTTP de asserções.

Resultado real (código 0): `python -c pass` código 0, sem crash, cwd vazio; controles
rede/escrita_fora/leitura_isca_env = bloqueado; nenhum crash report novo (6 antes, 6 depois).
O kernel registrou exatamente `network-outbound remote:*:9`, `file-write-create …/fora.txt` e
`file-read-data …/isca/.env`.

## Causas encontradas em sequência (todas com evidência, nenhuma por tentativa e erro)

| Etapa | Evidência | Correção sem nova permissão |
|---|---|---|
| SIGABRT no dyld | relatórios de crash, `dyld-support.sb` | módulo aprovado |
| exit 1 | `process-exec*` negado em Python.app (bin/python3.13 é lançador) | alvo do exec = executável real |
| exit 3 | PermissionError interno; pytest `logging.py:668-677` abre /dev/null para escrita | `-o log_file=<área descartável>` |
| exit 2 | `ZoneInfo("America/Sao_Paulo")` na importação; leitura de /private/var/db/timezone negada | `PYTHONTZPATH=` vazio: usa o tzdata 2024.2 fixado em requirements.lock |
| exit 1 (atual) | 3 testes de `/app/…` com PermissionError; `mimetypes.init()` faz `isfile` + `open` sem tratar erro em `/etc/apache2/mime.types` | **requer decisão** |

## Estado atual dos testes da v3

Suíte protegida: **128 aprovados**, código 0 (116 anteriores + 12 novos). `unidade-v3 testes`:
código 2, filho 1; suíte executou até o fim, com exatamente 3 falhas, todas em
`tests/test_app_visual.py`: `test_telas_servidas_com_cabecalhos_de_seguranca`,
`test_menu_da_especificacao_e_itens_restritos_escondidos`,
`test_service_worker_nao_guarda_dados`. Os demais testes não falharam.

Não executados: `testes-rollback` (mesmo perfil e mesmas 3 falhas esperadas; repetir seria
idêntico), ensaios ASGI (fazem parte das suítes acima) e `dry-run` (usa o perfil do Compose,
que a missão proíbe alterar; o relatório de crash do `docker` de 19:23 tem a mesma assinatura
do dyld, logo continua bloqueado).

## Decisão pendente

Opção A (mínima): permitir leitura do literal `/private/etc/apache2/mime.types` (arquivo
público da Apple, 61 KB, `root:wheel`). Opção B (não recomendada): injetar um shim no processo
de teste para anular `mimetypes.knownfiles`; é código fora do manifesto. Opção C: aceitar
NO-GO. Negações incidentais que **não** foram concedidas e não impedem o Python: timezone do
sistema (fora do pytest), /etc/passwd, vfs.disk-space, dtracehelper, mach-lookup de
opendirectoryd/notification_center/logd, `/usr/local/lib` (não atribuída a falha).

## Riscos residuais

- `dyld-support.sb` é interface privada da Apple ("sujeita a mudança"); hash fixo faz uma
  atualização do macOS recusar a ação até nova revisão.
- A suíte protegida cria 2 artefatos sintéticos `ma-v3-artefato-*` em /private/tmp a cada
  execução (comportamento anterior do teste de operações). Rodei-a cerca de dez vezes e uma
  vez executei `unidade-v3 rollback` desnecessariamente: 34 diretórios agora; nenhum removido.
- O tzdata do runtime (2024.2) é mais antigo que o do sistema; é o mesmo fixado no app.
- Não há equivalência WhatsApp × Voice validada nem homologação da imagem operacional.

Sem push, deploy, migração, banco, WhatsApp, MFA, containers reais ou ativação de maUnificado.
