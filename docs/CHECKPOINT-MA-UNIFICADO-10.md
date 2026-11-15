# CHECKPOINT — MA-UNIFICADO-10 (13/11/2026, 21:10)

Sem segredos, credenciais ou dados pastorais. **Nada foi implantado.** A unidade v3 está validada e o preflight A1 aprovado;
falta a decisão e a autorização A2 (`up` real). `maUnificado` está DESLIGADO.

## COMO RETOMAR (instrução mínima para a próxima sessão)

1. Leia SOMENTE este arquivo. Fale em português. Não repita testes nem auditorias aprovadas.
2. Preflight pelo Guardião, prefixo mínimo (raiz física `/Users/Windows/Documents/Meu assessor/Projetos/meu-assessor`):
   `/usr/bin/env -i PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=pt_BR.UTF-8 PYTHONDONTWRITEBYTECODE=1 MA_AMBIENTE=desenvolvimento /Library/Frameworks/Python.framework/Versions/3.13/bin/python3 -B scripts/ma.py --ambiente desenvolvimento diagnostico|validar|git identidade|git status`
   (esperado: 0, branch `dev/python-3.14.10`, HEAD `da9bc30747ed62cc83717620f72b4d4d0afc5d3c`).
3. O próximo passo é **aguardar a autorização A2** do proprietário. Sem ela, não executar `up`, `down`, `restart`, deploy, push, commit.
4. Se A2 for dada: seguir "Roteiro da janela" abaixo e `docs/procedimento-atualizacao-backend-unificado.md`. O backup **expira às 23:08**.

## Estado exato do projeto

- Diretório/Git: raiz acima; branch `dev/python-3.14.10`; HEAD `da9bc30747ed62cc83717620f72b4d4d0afc5d3c`; **88 entradas** no `git status`,
  nada commitado por mim (as alterações do proprietário foram preservadas). Guardião: `diagnostico`, `validar`, `git identidade`,
  `git status`, `git verificar` = 0 às 21:09.
- **Correção da premissa:** o pedido de checkpoint dizia que o backup novo ainda precisava ser criado. Ele **já foi criado e validado**
  (ver "Backup"). Continua pendente apenas a revalidação na hora do `up` (limite de 120 min).

## O que foi comprovado (resultados reais)

| Item | Resultado | Relatório |
|---|---|---|
| MATRIX-GUARD-05 | TOTP: UPDATE condicional atômico; H/I estável | `matrix-guard-05.md` |
| Montagem da v3 | 177 arquivos (rollback v3: 175), hashes fixados | `ma-unificado-08-v3.md`, `09h` |
| Sandbox do Python (dyld) | `dyld-support.sb` auditado; sonda e controles negativos aprovados | `09c`, `09d` |
| Suíte protegida | **144** aprovados (inclui 11 do roteiro de imagem) | `09i` |
| Suítes v3/rollback no sandbox | 448 / 427 aprovados (6 PostgreSQL ignorados) | `09d` |
| **Na imagem de produção** (Python 3.12.16, arm64, `338ff90d…`) | `pip check` OK; **v3 454**, **rollback v3 433**, 0 falhas, 0 ignorados; **6 testes PostgreSQL aprovados** (rede `--internal`, banco sintético) | `09i` |
| Escopo estático | só o serviço `app` difere da base nos overrides v3 | `09g`, `09h` |
| Preflight A1 (leitura) | banco na revisão `e7c2a4f9d318`; `/health` 200; Evolution 200; `/assistente` sem credencial = 404 (baseline) | `10-a1-v3.md` |
| Config-hash | redis e evolution = container; `postgres` e `backup` DIFEREM mesmo com a base (pasta do projeto movida) → `--no-deps` obrigatório | `10-a1-v3.md` |
| Dry-run v3 e rollback v3 (daemon real) | código 0; citam só `meu-assessor-app-1`; 0 rede/volume/pull/build; 11 containers inalterados depois | `10-a1-v3.md` |
| Backup novo | íntegro, consistente com o banco, 0 min de idade na criação | `10-backup-v3.md` |

## Caminhos

- Pacote v3 (177): `~/meu-assessor-implantacao/unificado-v3/` (`app/`, `MANIFESTO.json`, `ORIGEM.json`); referência `implantacao/unificado-min/MANIFESTO.v3.json`.
- Pacote rollback v3 (175): `~/meu-assessor-rollback/rollback-v3/`; referência `…/MANIFESTO.rollback-v3.json`.
- Overrides (raiz do repositório): `docker-compose.unificado-v3.yml`, `docker-compose.rollback-v3.yml`. Base: `docker-compose.yml`.
  Históricos NÃO usar: `docker-compose.unificado.yml` (v2), `docker-compose.rollback.yml` (legado `cea874f`, reintroduz TOTP antigo).
- Procedimento: `docs/procedimento-atualizacao-backend-unificado.md` (v3); anterior preservado em `…-v2.md`.
- Imagem: `meu-assessor-app:rollback-20261105` = `sha256:338ff90dd13ba67f47fd8a8fe686b0b01ef2b00818539215f75a88aed538b35f`; tar em
  `~/meu-assessor-rollback/imagem-338ff90d.tar` (+ `.sha256`, verificado OK).
- Código novo desta frente: `scripts/protecao/unidade_v3.py`, `tests/protecao/test_unidade_v3.py`, `scripts/validar-imagem-producao.py`,
  `tests/protecao/test_validar_imagem_producao.py`, `implantacao/unificado-min/` (patches, manifestos, `testes-v3/`).
- Relatórios: `docs/ma-unificado-08…10-*.md`, `docs/matrix-guard-04/05.md`, `docs/matrix-env-03-validacao.md`.

## Backup (criado e validado; precisa ser revalidado na janela)

- Arquivo: `app/dados/backups/assessor-pre-v3-2026-11-13_210828.sql.gz`; 304.219 bytes; modo `600`;
  SHA-256 `005daa29b86d99e8c7a0f6a4319ee9ebf3fea93cdedda7227cef8e345c6f4be3`; criado 21:08:29; `gzip -t` OK.
- Conteúdo verificado sem exibi-lo: cabeçalho e rodapé do `pg_dump`; 34 `CREATE TABLE` = 34 `COPY` = 34 tabelas no banco; revisão `e7c2a4f9d318`.
- **Expira às 23:08 de 13/11/2026** (limite de 120 min). Se o `up` ocorrer depois, gerar outro: `pg_dump -U assessor -d assessor --no-owner | gzip`
  via `docker exec meu-assessor-postgres-1`, sessão `default_transaction_read_only=on`, `umask 077`, nome `assessor-pre-v3-<data>_<hora>.sql.gz`
  (fora do padrão `assessor-20*` que a limpeza apaga), conferir `pipestatus`, `gzip -t` e rodapé. **Restauração nunca testada.** Exige autorização.

### Revalidação 21:12 (retomada MA-UNIFICADO-10) — sem novo `pg_dump`

- Guardião 0 (`diagnostico`, `validar`, `git identidade`, `git status`); HEAD `da9bc307…`; branch `dev/python-3.14.10`.
- Mesmo arquivo `assessor-pre-v3-2026-11-13_210828.sql.gz`: 304.219 bytes, modo `600`, SHA-256 `005daa29…` igual, `gzip -t` OK,
  rodapé "database dump complete", 34 `CREATE TABLE` = 34 `COPY`. Idade 3 min (<120). Expira às 23:08.
- Destino `app/dados/backups` (modo 755): 24 GiB livres no volume (88% usado), backup ≈ 0,3 MB.
- Decidido não gerar um segundo dump: o existente já cumpre o critério. Nada apagado, nenhuma escrita no banco.
- **Decisão A2: GO condicionado** — só com autorização A2 do proprietário, antes das 23:08, após as 14h (ok), pastor presente,
  linha de base dos containers repetida igual e `/health` 200. Após 23:08: NO-GO até novo backup. A2 continua NÃO concedida.

## INCIDENTE A2 (13/11/2026, 21:16–21:19) — v3 NÃO implantada; rollback v3 aplicado

- 21:16:14 `up` v3 (`--no-deps app`) FALHOU: o `/app` do pacote é montado só leitura e o pacote não tinha as pastas-ponto de montagem
  `dados` e `credenciais` (erro runc `mkdirat … read-only file system`). O app antigo (`95a07ad98ab6`) já tinha sido removido; app fora do ar ~2,5 min.
- O rollback v3 tinha a MESMA falha. Com autorização do proprietário foram criados 2 diretórios VAZIOS (modo 700) em
  `~/meu-assessor-rollback/rollback-v3/app/{dados,credenciais}` (175 arquivos do manifesto intactos). **O pacote v3
  (`~/meu-assessor-implantacao/unificado-v3/app`) NÃO recebeu esses diretórios: precisa deles antes de qualquer nova tentativa.**
- 21:18:43 rollback v3 (`--no-deps app`, 1 tentativa): `/health` 200 em 6 s; `/assistente` 404 (esperado no rollback); `RestartCount` 0;
  imagem `338ff90d…`; `/app` de `rollback-v3/app`; dados/credenciais do projeto montados e idênticos; 0 erros no log; banco `e7c2a4f9d318`.
- Novo app: `8cfecbea3a6b`. Os outros 10 containers: Id e StartedAt iguais à linha de base. Redes 6, volumes 6. Backup 21:08 preservado.
- WhatsApp (21:19–21:21): o proprietário enviou `status` no grupo e NÃO houve resposta. O app não registrou nenhum `POST /webhook/evolution`
  (nem recusado). Evolution alcança `http://app:8000/health` (200) e está na mesma rede. Último log do Evolution: 20:33:39, ou seja, ANTES da troca
  (Evolution parado de registrar há ~1h47; causa não confirmada, sem ler `.env`/chave). Hipótese: sessão/instância do WhatsApp inativa ou webhook
  desativado, fora do app. Próximo passo seguro: conferir a conexão da instância no Evolution (leitura) com autorização para usar a chave.
- **MA-RECUPERACAO-01 (21:23, só leitura, sem chave/.env; SELECT somente leitura no banco `evolution` e logs):** instância `meu-assessor` = `open`;
  webhook = `http://app:8000/webhook/evolution`, habilitado, evento `MESSAGES_UPSERT` (igual ao endpoint real; Evolution alcança o app). Última mensagem
  gravada no Evolution: 11:47 (grupo 11:41); ontem havia tráfego contínuo 12h–22h, hoje 0 desde 11:47 (inclui o `status` das 21:19). Último envio de webhook:
  20:33:38 (reconexão em 20:33:09, antes da troca). Causa provável: sessão Baileys marcada `open` mas sem receber eventos do WhatsApp (travada desde ~11:47),
  fora do app e anterior ao deploy. Correção mínima (NÃO executada): reiniciar a conexão da instância (ou o Evolution) e/ou conferir no celular "Aparelhos
  conectados"; pode exigir novo QR e não recupera mensagens do intervalo.
- **MA-RECUPERACAO-02 (21:30) — NENHUMA operação executada (parada deliberada):** o Evolution já se reconecta sozinho a cada ~50 min
  (20:33:07 e 21:23:08, mesmo caminho `createClient` com a sessão guardada) e a cada reconexão reenvia ao app as MESMAS 5 mensagens antigas
  (11:43–11:46) via `POST /webhook/evolution` (app responde 200, sem resposta enviada; 0 mensagens novas gravadas desde 11:48). Ou seja, webhook e app
  funcionam; o WhatsApp não entrega mensagens novas ao aparelho vinculado (inclusive o `status` das 21:19, que nem veio no replay). Uma reconexão
  manual repetiria o que já acontece. `PUT /instance/restart/meu-assessor` (v2.3.7, fonte lida) fecha o socket e chama `connectToWhatsapp` além do
  handler automático (dois `createClient`) e, se o servidor responder `loggedOut` (401), o evento `logout.instance` executa `cleaningUp`: apaga a
  linha `Session` (credenciais) e a pasta da instância → NÃO comprovadamente não destrutiva. Também não há mecanismo do Guardião para usar a chave.
  Próximo passo (exige decisão do proprietário): conferir no celular "Aparelhos conectados"; se o aparelho sumiu/está inativo, o caminho é novo pareamento (QR).
- **MA-RECUPERACAO-03/04 (21:34–21:36):** ambiente READY para novo pareamento (Evolution 2.3.7; rotas `DELETE /instance/logout` e `GET /instance/connect`
  presentes; painel `http://127.0.0.1:8080/manager/` 200; webhook e cadastro preservados pelo logout, que só remove `Session` e a pasta da instância).
  **Backup do banco `evolution`:** `app/dados/backups/evolution-pre-pareamento-2026-11-13_213531.sql.gz`, criado 21:35:33, 10.780.916 bytes, modo `600`,
  SHA-256 `49c25ecd71c5c51d4f026bdfbba5634b98128a9a095bbd3cb67c386d676ecb9a`, `gzip -t` OK, rodapé do `pg_dump` presente, 37 `CREATE TABLE` = 37 `COPY` = 37 tabelas.
  Contém a sessão atual (`Session`) e mensagens: dado sensível, não copiar. Fora do padrão `assessor-20??-…` da limpeza; ignorado pelo Git. Restauração não testada.
  Próximo: logout → connect → QR SOMENTE com nova autorização do proprietário, com o celular na mão. Nada de logout/connect foi executado.
- **MA-RECUPERACAO-05 (21:37–21:42):** verificações prévias OK (backup evolution íntegro, instância/webhook intactos, painel 200). Proprietário escolheu fazer
  logout/connect NO PAINEL (eu não executei logout nem connect). Às 21:42 o proprietário informou "conectou e enviei o status", MAS o Evolution NÃO mostra
  nenhum efeito: instância ainda `open` com `updatedAt` 21:23:10, `Session` ainda com 1 linha, 0 mensagens novas (última 11:48:09, total 33.703),
  0 webhooks novos ao app, 0 linhas novas de log. Logout não aparenta ter ocorrido nesta instância. Nenhuma ação repetida; aguardando o que o painel mostrou.
- A2 NÃO concluída; A3 NO-GO. `maUnificado` desligado.
- Lição: o dry-run não detecta ponto de montagem ausente em `/app` somente leitura.

## Linha de base dos containers (comparar antes e depois do `up`; Id12 / nome / StartedAt)

`09e497e5dcc0 matrix-restore-principal 2026-11-11T08:12:32Z` · `5711dbf36e48 matrix-restore-v2-principal 2026-11-11T08:21:36Z` ·
`22b165a75434 matrix-restore-v2-real 2026-11-11T08:21:41Z` · `95a07ad98ab6 meu-assessor-app-1 2026-11-05T16:56:34.223975625Z` (**único que deve mudar**) ·
`aa8d4b3fb72f meu-assessor-backup-1 2026-11-05T16:56:34.219713Z` · `0cf2fef40ea4 meu-assessor-evolution-1 2026-11-05T16:56:34.175510875Z` ·
`fef08fb02de4 meu-assessor-postgres-1 2026-11-05T16:56:34.174577250Z` · `19ce6d392e51 meu-assessor-real-postgres-1 2026-11-05T16:56:34.173547833Z` ·
`f0398531858e meu-assessor-redis-1 2026-11-05T16:56:34.172593625Z` · `6dc5cc554a95 pastorone-demo-app_demo-1 2026-11-05T16:56:34.220863167Z` ·
`36fa8603171d pastorone-demo-postgres-1 2026-11-05T16:56:34.220014584Z`. Todos `running`, `RestartCount=0`. Redes 6, volumes 6.

## Hashes de referência (SHA-256, 16 primeiros)

`docker-compose.yml` c49b99348116fb1d · `…unificado-v3.yml` dd167c8e6e42d4c2 · `…rollback-v3.yml` 22661949aab7c43b ·
`unificado.yml` 94dd6af1c3f6c7c9 · `rollback.yml` 49175e65ad77172c · `scripts/ma.py` 500112056a24c7bc · `politica.json` 771aa1c5aa9fc516 ·
`pre-push` cf76297663b88754 · `compose_lightsail.py` ccbd4b83cac2df92 · `unidade_v3.py` 9ca9b02b8f695902 · `validar-imagem-producao.py` 622a1a835fb76827 ·
`acesso.py` (TOTP) 57a0c62423b7e124 · `MANIFESTO.v3.json` f83e1a8f88b35d40 · `MANIFESTO.rollback-v3.json` 56ac4ca99b3a3160 · procedimento 2e31d77be8065775.

## Roteiro da janela (somente com A2)

Gates: depois das 14h, pastor presente, `maUnificado` desligado, backup < 120 min (`gzip -t`), Guardião 0, linha de base repetida igual à acima,
banco ainda em `e7c2a4f9d318`, `/health` 200. Execução: `docker compose -f docker-compose.yml -f docker-compose.unificado-v3.yml up -d --no-deps app`
(com `DOCKER_HOST` do cadastro e, para o Compose, `DOCKER_CONFIG` temporário só com o link do plugin verificado por hash; o `up` corre na pasta do projeto).
Saúde: `/health` 200 em 60 s, `/assistente` sem credencial = 401, `RestartCount` 0, `/app` montado de `…/unificado-v3/app`, logs sem erro.
**Rollback (qualquer gatilho):** `…-f docker-compose.rollback-v3.yml up -d --no-deps app`. Gatilhos: `/health` fora >60 s; `RestartCount`>0 em 15 min;
`/assistente` ≠401; origem de `/app` ou imagem errada; erro novo nos logs; `status` sem resposta em 2 min; mensagem automática inesperada;
**qualquer outro container com `Id` ou `StartedAt` diferente da linha de base → parar sem novo compose e investigar.**

## Autorizações

Concedidas e já usadas: sonda/controles do sandbox; ampliar sandbox só com `dyld-support.sb` e leitura do literal `mime.types`; containers descartáveis
(S2–S4) no daemon real; A1 (leitura: `ps`/`inspect`, `image inspect`, `compose config` filtrado, dois dry-runs `--no-deps app`, `SELECT version_num`,
`curl` local, `gzip -t`); `pg_dump` somente leitura gravando o backup novo.
**NÃO concedidas:** A2 (`up` real e rollback), A3 (ligar `maUnificado`/teste humano), commit, push, deploy, mudanças no Guardião.

## Operações ainda proibidas (sem nova autorização específica)

`up`/`down`/`restart`/`stop`/`rm` de containers existentes; `compose up` sem `--no-deps`; migração, restauração ou escrita no banco real; alterar WhatsApp,
Evolution, MFA, Lightsail ou o Guardião; publicar o branch; push/deploy/commit automático; apagar arquivos, backups, artefatos ou imagens;
`docker prune`; ligar `maUnificado`; ler `.env` ou expor dados pastorais.

## Riscos residuais

Restauração do backup nunca testada (e ele cobre só o banco, não `app/credenciais` nem `app/dados`); rollback v3 nunca recriado de verdade;
o dry-run simula e não mede indisponibilidade; perda de webhook do Evolution de até ~3 min; Voice e WhatsApp reais não testados, equivalência não validada;
dependências da imagem mais antigas que o lock (a suíte passou nelas); a pasta do projeto mudou de lugar (o `up` usa o caminho novo, indício por metadados de que
é a mesma pasta; conferir `app/dados` após a subida); `/health` mostra `ia: true` (IA paga já ativa hoje); comandos Docker foram executados fora do `ma.py`
(incorporar ao Guardião exige autorização); nada commitado (88 entradas).

## Temporários em /private/tmp (nada removido)

46 `ma-v3-artefato-*` (a suíte protegida cria 2 por execução), 1 `ma-v3-val-*` (logs sintéticos do ensaio na imagem), 1 `ma-a1-cfg-*` (link do plugin).
