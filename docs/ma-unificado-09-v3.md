# MA-UNIFICADO-09 — retomada da unidade v3: sinal -6 diagnosticado, ainda bloqueado

13/11/2026. **Continua NO-GO para preparação da implantação. Nenhuma implantação executada.**
Retomada pelo checkpoint de `ma-unificado-08-v3.md` (não existe checkpoint com o nome 09).

## Fase 0 — validações do Guardião

Inicialização mínima da MATRIX-ENV-03 (`env -i`, `MA_AMBIENTE` explícito), um processo por comando:

| Comando | Código |
|---|---|
| diagnostico | 0 |
| validar | 0 |
| git identidade | 0 |
| git status | 0 |

Raiz física/Git `/Users/Windows/Documents/Meu assessor/Projetos/meu-assessor`, branch
`dev/python-3.14.10`, HEAD `da9bc30747ed62cc83717620f72b4d4d0afc5d3c`, hook instalado.

## Integridade preservada

Hashes conferidos e idênticos ao checkpoint: politica.json, pre-push, base-producao.patch,
PRODUCAO-4-ARQUIVOS.sha256, seguranca-totp-v3.patch, validacao-v3.patch e os dois manifestos.
`app/assessor/api/acesso.py` mantém a correção TOTP da MATRIX-GUARD-05
(`57a0c62423b7e12468e4bbc9ec7279df9878e70f6774d16d5fafac03a039330b`).
Suíte protegida: 116 aprovados, código 0. `unidade-v3 conferir`: código 0, 177 arquivos,
manifesto `f83e1a8f…a6b8`. Produção não foi tocada; maUnificado não foi ativado.

## Diagnóstico do sinal -6 (causa parcial comprovada)

`unidade-v3 testes` repetiu `V3_ISOLADO`, filho -6, `E06_INDETERMINADO`.
Os relatórios de crash do macOS (cinco, incluindo o `docker` do dry-run) têm a mesma assinatura:
`EXC_CRASH / SIGABRT` em `dyld4::CacheFinder` → `ProcessConfig::DyldCache`, antes de qualquer
código Python. O processo cai logo após o `Sandbox apply`, **sem negação registrada no log do kernel**.

O shared cache do dyld fica em `/System/Cryptexes/OS/System/Library/dyld` (e no espelho
`/System/Volumes/Preboot/...`), fora das listas de leitura dos perfis da v3 e do Compose.

Com autorização específica, esses dois caminhos foram acrescentados **somente leitura** ao
perfil da v3 e o teste foi repetido: o filho continuou em -6, no mesmo ponto do dyld.
A leitura isolada não basta; não se sabe se é necessária. A mudança e seu teste foram
**revertidos**; o perfil está idêntico ao do checkpoint (suíte de volta a 116 aprovados).

## Pendências e decisão

Próximos candidatos, todos fora do que foi autorizado e que exigem nova decisão:
`file-map-executable` sobre o runtime/cache, `mach-lookup` de serviços mínimos de
inicialização do dyld, ou comparação com um perfil mínimo conhecido para Python. Não ampliar
por tentativa e erro. O perfil do Compose (`dry-run`, Etapa A) não foi alterado.

Continuam pendentes: `testes`, `testes-rollback`, ensaios ASGI, plano de recriação do app.
Não declarar equivalência WhatsApp × Voice. Não houve push, deploy, migração, acesso ao daemon
nem a serviços reais.

Efeito colateral: uma execução desnecessária de `unidade-v3 rollback` criou um diretório
novo `ma-v3-artefato-*` em /private/tmp, só de revisão e já conferido; não foi removido.
