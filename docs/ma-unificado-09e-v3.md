# MA-UNIFICADO-09E — dry-run: dyld e plugin resolvidos; bloqueio específico: daemon inalcançável

13/11/2026. Checkpoint curto. **Dry-run ainda NO-GO por causa documentada. Nenhuma implantação.**

## Aplicado (somente o autorizado)

- Perfil de dry-run da v3 (`perfil_dry_run`): texto de `_perfil` + uma linha
  `(import "/System/Library/Sandbox/Profiles/dyld-support.sb")` (hash fixo, já auditado).
  `compose_lightsail.py` não foi editado (hash `ccbd4b83…`, igual ao início).
- Plugin: `Docker.app/.../cli-plugins/docker-compose`, Developer ID Docker Inc (Team
  `9BNSXJN65R`, o mesmo do docker CLI e do Docker.app), assinatura estrita válida, 30.831.952
  bytes, SHA-256 `a87b41e87ac9facb53898820ae59f916433b36fc10d41737ce6cd910e74b8d6b`
  (dono: usuário/admin, então vale o hash). O Guardião cria link sintético em
  `$DOCKER_CONFIG/cli-plugins`; nada foi lido do `~/.docker` real.
- Diagnóstico sanitizado: `assinaturas_stderr` (rótulos constantes, nunca texto).

## Evidência (dry-run real, código 2)

1. dyld vencido: sem crash novo; `docker` e `docker-compose` executaram no sandbox.
2. Plugin descoberto: dois processos `docker-compose` rodaram; sem `PLUGIN_AUSENTE`.
3. stderr: `API_DOCKER_INACESSIVEL` + `ARQUIVO_AUSENTE`. Os binários contêm "failed to connect
   to the docker API at %v…" e `*dryrun.DryRunClient`: o dry-run do Compose delega as leituras
   a um cliente de API real; o socket sintético é inexistente de propósito.
4. Negações do kernel apenas incidentais (opendirectoryd, notification_center, /etc/passwd,
   dtracehelper, `network-bind` de socket do CLI em TMPDIR); nenhuma concedida.

## Bloqueio e opções (decisão do proprietário)

Sem daemon alcançável, `compose --dry-run up --no-deps app` não produz o plano; logo não há prova
de que somente `app` seria recriado, e essa decisão depende do estado do container real
(hash de configuração), que esta ação não consulta por desenho.
A) Manter NO-GO e provar o escopo estaticamente (`compose config` + `--no-deps`): prova só o
   que seria alvo, não o que mudaria.
B) Autorizar explicitamente um daemon descartável e isolado (fora do escopo desta missão).
C) Ensaio no próprio daemon: **não proposto** (risco para o app real).

## Verificação

Suíte protegida 133 aprovados, código 0. Guardião 0 nas cinco verificações; hashes de política,
hook, manifestos e `acesso.py` (TOTP) inalterados; `conferir` v3: 177 arquivos. `testes` (448) e
`testes-rollback` (427) da 09D não foram repetidos. Arquivos alterados: `unidade_v3.py`,
`test_unidade_v3.py`. Artefatos `ma-v3-artefato-*` em /private/tmp: nenhum removido.
