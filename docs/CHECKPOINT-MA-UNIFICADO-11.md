# CHECKPOINT — MA-UNIFICADO-11 (13/11/2026, 21:58) — correção das montagens v3

Sem segredos, credenciais ou dados pastorais. **v3 NÃO foi implantada.** A2 não foi concluída; A3 bloqueada; `maUnificado` desligado.
Guardião às 21:58: `diagnostico`, `validar`, `git verificar`, `git identidade`, `git status` = 0; branch `dev/python-3.14.10`;
HEAD `da9bc30747ed62cc83717620f72b4d4d0afc5d3c`; nada commitado (90 entradas: as 89 anteriores + `scripts/validar-montagens-v3.py`;
este checkpoint é a 91ª).

## Causa e correção
- **Causa (13/11, 21:16):** o override monta o pacote em `/app` somente leitura e depois `./app/dados` e `./app/credenciais` dentro dele. O pacote
  (só código) não tinha essas pastas, e o runc não consegue criá-las em `/app` somente leitura (`mkdirat … read-only file system`). O rollback v3 tinha a mesma falha.
- **Correção 1 — pacotes (fora do repositório):** criadas pastas VAZIAS, modo 700, em `~/meu-assessor-implantacao/unificado-v3/app/{dados,credenciais}`
  (21:55). O pacote rollback já as tinha desde 21:18 (incidente). Manifestos: v3 = 177 arquivos e rollback = 175, 0 divergentes, 0 arquivos extras
  (pastas vazias não entram no manifesto). `unidade_v3.py` e o Guardião NÃO foram alterados.
- **Correção 2 — overrides:** sintaxe longa com `bind: {create_host_path: false}` nas três montagens. Se uma origem real (`app/dados`, `app/credenciais`)
  faltar, o Compose recusa subir em vez de criar uma pasta vazia que esconderia os dados. Imagem, `build: !reset null`, `pull_policy: never` e `--no-deps` inalterados.
- **Origens:** `docker compose config` (somente leitura, filtrado) → `/app` = pacote (ro); `/app/dados` e `/app/credenciais` = pastas do projeto atual
  (`…/Documents/Meu assessor/Projetos/meu-assessor/app/…`), as mesmas vistas hoje pelo container em produção (comprovado em A2: mesma listagem e mesmo backup).
- **Procedimento:** `docs/procedimento-atualizacao-backend-unificado.md` ganhou o critério "Pontos de montagem (MA-UNIFICADO-11)" e o roteiro de conferência.

## Teste real isolado — `scripts/validar-montagens-v3.py` (aprovado, 2 execuções)
Projeto Compose descartável com nome exclusivo, pasta de projeto sintética (sem `.env`), dados/credenciais sintéticos, rede `--internal`, 0 portas, PostgreSQL
tmpfs, sem Evolution/chaves, mesma imagem `338ff90d…`; usa os arquivos REAIS dos dois overrides; derruba só o próprio projeto.

| Caso | Resultado |
|---|---|
| A — v3 SEM pontos (reproduz 13/11) | `up` falhou com `read-only file system` ✔ (erro reproduzido) |
| B — v3 corrigida | sobe; `/health` 200; `/assistente` sem credencial = **401**; `/app` ro, dados/credenciais rw; origens corretas; imagem `338ff90d…`; RestartCount 0; 0 erros no log; `touch` em `/app` falha, em dados/credenciais funciona |
| C — rollback v3 corrigido | sobe; `/health` 200; `/assistente` = **404** (esperado); mesmas verificações |
| D — origem real ausente | `up` recusado (`bind source path does not exist`); NENHUMA pasta vazia criada no host ✔ |

Produção: containers (Id, Status, StartedAt, RestartCount), redes (6) e volumes (6) idênticos antes e depois; 0 restos do teste; `/health` de produção 200.
Estado do WhatsApp preservado: instância `open`, mensagem nova gravada às 21:57:04 (após o novo QR). Comandos Docker do teste rodaram fora do `ma.py`
(como nas etapas anteriores autorizadas).

## Hashes (SHA-256, 16 primeiros)
`docker-compose.yml` c49b99348116fb1d (inalterado) · `docker-compose.unificado-v3.yml` **f59f4cd1c21e7610** (antes dd167c8e6e42d4c2) ·
`docker-compose.rollback-v3.yml` **74ad680c54f203af** (antes 22661949aab7c43b) · `scripts/validar-montagens-v3.py` 6d03cfa7a72d909b (novo) ·
procedimento **b091850712b03594** (antes 2e31d77be8065775) · `ma.py` 500112056a24c7bc, `politica.json` 771aa1c5aa9fc516, `unidade_v3.py` 9ca9b02b8f695902,
`MANIFESTO.v3.json` f83e1a8f88b35d40, `MANIFESTO.rollback-v3.json` 56ac4ca99b3a3160 (todos inalterados).

## Rollback preparado
Container atual de produção = rollback v3 (`meu-assessor-app-1`, `8cfecbea3a6b`, subiu 21:18:43). Se uma nova A2 falhar, `…-f docker-compose.rollback-v3.yml up -d --no-deps app`
agora está provado em ambiente isolado (caso C) com o mesmo pacote e as mesmas montagens.

## Riscos residuais
- Teste isolado ≠ produção: dados sintéticos, sem Evolution/WhatsApp reais, sem Voice; `/assistente` autenticado e equivalência WhatsApp×Voice NÃO validados.
- O container de produção atual foi criado ANTES da correção dos overrides: a nova A2 recria o app (esperado, `--no-deps`); o dry-run não mede indisponibilidade (~segundos; até ~3 min com falha).
- Se os pacotes forem materializados de novo (`unidade-v3 montar/rollback`), as pastas vazias precisam ser recriadas (a ferramenta não as cria; ver procedimento).
- O dry-run antigo não detectaria a falha; só o teste real a detecta. Perda de webhook do Evolution durante a troca continua possível (~3 min).
- Restauração dos backups (assessor 21:08 — vencido às 23:08; evolution 21:35) nunca testada. Nada commitado. Dependências da imagem mais antigas que o lock.
- Uma nova A2 exige: autorização específica, backup do banco < 120 min, pastor presente, linha de base repetida, e o mesmo roteiro do procedimento.

## MA-UNIFICADO-12 — preflight final A2 (22:00, somente leitura + 2 dry-runs; SEM implantação)
- Guardião 0 (`diagnostico`, `validar`, `git verificar`, `git identidade`); `unidade-v3 conferir` aprovado (177); hashes de compose/ma.py/política/`unidade_v3.py`/manifestos/procedimento = os deste checkpoint.
- Pacotes: v3 177 e rollback 175 arquivos, 0 divergentes, 0 extras; `dados` e `credenciais` presentes, vazios, modo 700, sem links, nos dois. Imagem `338ff90d…` e `.tar.sha256` OK.
- Backup `assessor-pre-v3-2026-11-13_210828.sql.gz`: 52 min às 22:00, 304.219 bytes, modo 600, hash `005daa29…`, `gzip -t` OK; **vale até 23:08** (nenhum novo criado).
- Produção: 11 containers idênticos à linha de base (Id, StartedAt, RestartCount 0), 6 redes, 6 volumes; `/health` 200; banco `e7c2a4f9d318`; Evolution `open`, webhook habilitado, `Session` 1, última mensagem 21:59:28; app atual = rollback v3 (`/assistente` 404).
- Dry-runs `--no-deps app` (v3 e rollback v3): código 0, citam SÓ `meu-assessor-app-1` (Recreate); 11 containers inalterados depois. O rollback também aparece como Recreate porque o arquivo mudou (config-hash) — esperado.
- Riscos: backup vence 23:08 (uma A2 depois disso exige novo backup); dry-run não mede indisponibilidade nem detecta o tipo de falha de 13/11 (isso só o teste isolado cobre); sem Evolution/WhatsApp reais no teste; janela sem webhook até ~3 min (mensagens podem se perder: conferir o grupo); `/assistente` autenticado e Voice não validados; restauração nunca testada; nada commitado.

## Decisão
**GO técnico para uma NOVA AVALIAÇÃO de implantação** (o erro de montagem foi eliminado e provado). **NO-GO para executar A2 sem nova autorização.** A3 segue bloqueada.
