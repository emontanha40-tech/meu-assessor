# MA-UNIFICADO-09D — mime.types liberado; suítes da v3 e do rollback aprovadas; dry-run ainda bloqueado

13/11/2026. **As suítes da unidade v3 e do rollback passam no sandbox (código 0). O dry-run do
Compose continua bloqueado pelo mesmo abort do dyld, e o perfil do Compose permanece intocado
por determinação do proprietário. Nenhuma implantação executada.**

## Preflight e integridade

diagnostico, validar, git identidade, git status e git verificar: código 0 no início e no fim.
Branch `dev/python-3.14.10`, HEAD `da9bc30747ed62cc83717620f72b4d4d0afc5d3c`. Hashes de
política, hook, patches, manifestos e `acesso.py` idênticos ao checkpoint. Correção TOTP da
MATRIX-GUARD-05 presente (UPDATE condicional com `rowcount == 1`, `object_session`).
`compose_lightsail.py` (`ccbd4b83…`) e `ma.py` (`50011205…`) com o mesmo hash do início.

## Correção mínima

Única permissão nova: `(literal "/private/etc/apache2/mime.types")` na lista de
`file-read-data` do perfil da v3 (mesma linha de /dev/null, urandom, random). Caminho canônico
(`/etc` é link para `/private/etc`); literal, sem diretório, prefixo ou regex; sem escrita.
Arquivo `root:wheel`, regular, volume selado; verificado antes do uso por hash fixo
(`57265fdf030202387c23e44283d440cab368a031214566b538b4b27064ed23df`), dono root e sem
escrita para grupo/outros.

Causa já comprovada: `mimetypes.init()` faz `isfile` + `open` sem tratar erro em
`/etc/apache2/mime.types`; o `PermissionError` quebrava qualquer `FileResponse` do Starlette.

## Sonda ampliada (controles) — resultado real, código 0

`python -c pass`: código 0, sem crash, cwd vazio. Sem crash report novo.

| Controle | Esperado | Resultado | Negação do kernel |
|---|---|---|---|
| mimetypes_init (positivo, `init()` real) | ok | ok | nenhuma para mime.types |
| rede | bloqueado | bloqueado | network-outbound remote:*:9 |
| escrita_fora | bloqueado | bloqueado | file-write-create …/fora.txt |
| leitura_isca_env (isca fictícia) | bloqueado | bloqueado | file-read-data …/isca/.env |
| leitura_etc_hosts | bloqueado | bloqueado | file-read-data /private/etc/hosts |
| leitura_apache2_vizinho (httpd.conf, mesmo diretório de mime.types) | bloqueado | bloqueado | file-read-data /private/etc/apache2/httpd.conf |

O vizinho no mesmo diretório permanecer negado prova que a permissão é do literal. O `.env`
real nunca foi aberto; os vizinhos de /etc só foram abertos e fechados, sem ler conteúdo.

## Suítes da v3

Não há ação para rodar apenas os testes estáticos (criá-la exigiria autorização); os três
testes de `/app/…` fazem parte da suíte, que foi executada uma vez por composição.

| Ação | Código | Arquivos | Testes | Manifesto |
|---|---|---|---|---|
| unidade-v3 testes | 0 | 177 | 448 aprovados, 6 ignorados | `f83e1a8f…a6b8` (igual à referência) |
| unidade-v3 testes-rollback | 0 | 175 | 427 aprovados, 6 ignorados | `56ac4ca9…9c54` (igual à referência) |

Os 6 ignorados são `tests/integracao/test_postgres.py` (`PostgreSQL descartável não
solicitado`); não há homologação PostgreSQL. Os 3 testes antes falhos
(`test_app_visual.py`) passaram. A diferença de 21 testes entre v3 e rollback corresponde à
rota/conversa unificada retirada no rollback. As negações restantes do kernel são
incidentais e nenhuma impediu a execução: leitura do banco de fusos do sistema (a aplicação usa
o tzdata do runtime por `PYTHONTZPATH` vazio), `/etc/passwd`, `vfs.disk-space`,
`mach-lookup` de opendirectoryd/notification_center/logd, `/dev/dtracehelper`,
`/usr/local/lib`, `/Library/Fonts`. Nenhuma foi concedida.

Suíte protegida do Guardião: **130 aprovados**, código 0 (128 + 2 novos).

## Fase 3 — dry-run do Compose

`unidade-v3 dry-run`: código 2, `V3_ISOLADO`, filho -6. Relatório de crash novo
(`docker-2026-11-13-203449.ips`): `/Applications/Docker.app/Contents/Resources/bin/docker`
arm64 nativo, `SIGABRT` em `dyld4::CacheFinder` → `ignition_halt`, igual ao Python antes do
módulo; nenhuma negação do kernel registrada para o docker. Causa: o perfil do Compose
(`_perfil`) não inclui o `dyld-support.sb`. Perfil do Compose não alterado.

### Menor alteração necessária (para decisão posterior, não aplicada)

1. **Necessária, comprovada:** importar o mesmo `dyld-support.sb` (já auditado, hash fixo) no
   perfil do dry-run. `_perfil` é compartilhado com `docker validar-lightsail` (Etapa A, com
   hashes e homologação próprios); alterá-lo muda aquele sandbox. Preferível um construtor
   próprio da v3, que reutiliza o texto de `_perfil` e acrescenta só o `import`, deixando
   `compose_lightsail.py` byte a byte igual.
2. **Provável depois do item 1, ainda não verificada:** o plugin `compose` só está vinculado em
   `~/.docker/cli-plugins` (configuração real, que não foi aberta); o `DOCKER_CONFIG` sintético
   está vazio e o docker não acha plugins em /usr/local/lib. Esperado `E03_PLUGIN`. Correção
   sem permissão nova: o Guardião cria no diretório sintético um link `cli-plugins/docker-compose`
   para o plugin em `Docker.app`, já coberto pelos subpaths de leitura/execução do perfil.
3. **Hipótese em aberto:** `compose --dry-run up` pode exigir um daemon alcançável para inspecionar
   recursos; o socket é inexistente de propósito. Se falhar, a prova de "somente o app seria
   recriado" não virá desta ação; alternativas seriam a análise estática do modelo
   (`compose config`, já feita em validar-lightsail) ou autorização explícita de contato com um
   daemon isolado, que não é proposta aqui.

## Arquivos modificados

`scripts/protecao/unidade_v3.py`, `tests/protecao/test_unidade_v3.py` e este relatório.
(Na missão 09C: unidade_v3.py, test_unidade_v3.py e docs/ma-unificado-09c-v3.md.)

## Riscos residuais

- `dyld-support.sb` e `mime.types` são arquivos do sistema; hashes fixos recusam a ação após
  atualização do macOS até nova revisão.
- A suíte protegida cria 2 artefatos sintéticos `ma-v3-artefato-*` por execução: 36
  diretórios em /private/tmp; nenhum removido sem autorização.
- Há 7 relatórios de crash de python/docker em ~/Library/Logs/DiagnosticReports (históricos;
  o último é o do dry-run desta missão).
- Sem homologação PostgreSQL, sem imagem operacional, sem ensaio de subida/saúde real e sem
  equivalência WhatsApp × Voice validada. Ensaios ASGI correm dentro das suítes acima
  (banco sintético).

Sem push, deploy, migração, banco, WhatsApp, MFA, containers reais ou ativação de maUnificado.
