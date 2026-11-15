# MA-UNIFICADO-10 / A1 — preflight operacional somente leitura

13/11/2026 (21:05). Checkpoint curto, sem segredos. **Preflight A1: APROVADO em tudo, exceto um critério:
o backup tem mais de 2 h. GO operacional CONDICIONADO a um backup novo e verificado; NO-GO para implantar
agora.** Nada de `up` real, `down`, restart, deploy, migração ou escrita; `maUnificado` desligado; A2/A3 não executados.
Operações Docker feitas direto (ambiente mínimo, `DOCKER_CONFIG` isolado só com o plugin verificado por hash), não pelo `ma.py`.

## Resultados

| Verificação | Resultado |
|---|---|
| Guardião | `diagnostico`, `validar`, `git status`, `git verificar` = 0; `unidade-v3 conferir` = 177 |
| Pacotes | v3 = 177 e rollback v3 = 175 arquivos, hash a hash iguais aos manifestos; sem links |
| Overrides / base | `unificado-v3` `dd167c8e…`, `rollback-v3` `22661949…`, base `c49b9934…` (inalterados) |
| Imagem | `meu-assessor-app:rollback-20261105` = `sha256:338ff90d…b35f`, igual à do `app-1`; tar de rollback `shasum -c` OK |
| Banco | `app` usa `postgres:5432/assessor` (`meu-assessor-postgres-1`, healthy); `alembic_version` = `e7c2a4f9d318` (1 linha, sessão read-only); `pg_isready` OK; migrações da v3 idênticas às atuais, logo `upgrade head` = no-op |
| Backend | `/health` 200 `status ok`; `POST /api/v1/assistente` sem credencial = 404 (linha de base; deve virar 401) |
| Evolution | `GET /` 200, versão 2.3.7 |
| Montagem resolvida | v3/rollback v3 em `/app` `ro`; `./app/dados` e `./app/credenciais` = este repositório (`rw`); porta `127.0.0.1:8000`; imagem fixa, `pull_policy never`, sem build |
| Config-hash | redis e evolution = rótulo do container; `postgres` e `backup` **diferem mesmo com a base sozinha** (pasta do projeto mudou); só `app` difere entre base e v3 |
| Dry-run v3 | código 0; cita só `meu-assessor-app-1` (Recreate/Starting/Started); 0 linhas de rede, volume, pull ou build |
| Dry-run rollback v3 | idem |
| Efeito real dos dry-runs | os 11 containers com Id, estado, `StartedAt` e `RestartCount` idênticos antes e depois de cada um; 6 redes e 6 volumes inalterados |

## Achados para a janela

1. **Backup (critério não atendido).** O mais novo é o manual `assessor-antes-unificado-…_174236` (17:42, 3 h 23 min; `gzip -t` OK),
   depois o diário de 00:00 (21 h; `gzip -t` OK). Nenhum tem menos de 2 h, e um backup antigo não vale para a implantação.
   É preciso criar um novo na janela (escrita em produção: exige autorização). Gate: `gzip -t` OK e idade < 2 h na hora do `up`.
2. **Pasta movida.** O `app`/`backup` em produção montam `/Users/Windows/Projetos/meu-assessor` (caminho antigo, hoje inexistente;
   `working_dir` dos rótulos). Os backups diários e os arquivos de `app/dados` de hoje (17:42) aparecem neste repositório, o que indica
   que é a mesma pasta, movida. É inferência por metadados (não comparei inode do mount ativo). O `up` passará a usar o caminho
   novo, que é o que o reinício acidental já exigiria; conferir `app/dados` após a subida.
3. **Rollback real.** `postgres` e `backup` divergem do rótulo: sem `--no-deps` o Compose recriaria o Postgres. Obrigatório.
4. O `/health` mostra `ia: true`: a IA paga já está ligada hoje; a v3 não muda isso, e `maUnificado` segue desligado.

## Decisão

GO operacional **condicionado** a: (a) backup novo, íntegro e < 2 h; (b) linha de base repetida na hora do `up` (Id e `StartedAt` dos 11);
(c) autorização A2. Critérios de rollback e prova de escopo pós-implantação: `procedimento-atualizacao-backend-unificado.md`.

## Riscos residuais

Rollback v3 nunca recriado de verdade; dry-run simula (não prova o tempo de indisponibilidade); janela de perda de webhook do
Evolution de até ~3 min; dependências antigas da imagem; Voice e WhatsApp reais não testados; o container em execução monta a árvore
`app/` editável (código lido no início, em 05/11); comandos Docker fora do `ma.py`; temporário `/private/tmp/ma-a1-cfg-sth1gj`
(só um link para o plugin) e logs/artefatos em `/private/tmp` não removidos.
