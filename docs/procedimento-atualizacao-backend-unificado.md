# Procedimento — implantação da unidade v3 do Meu Assessor unificado (override) — PREPARADO, NÃO EXECUTADO

Revisado em 13/11/2026 (MA-UNIFICADO-09I). Substitui a versão da unidade v2, preservada em
`procedimento-atualizacao-backend-unificado-v2.md` (não usar: 174 arquivos, sem a correção TOTP).
**Nada foi executado em produção.** Usar exclusivamente `docker-compose.unificado-v3.yml` e
`docker-compose.rollback-v3.yml`. Os arquivos `docker-compose.unificado.yml` (v2) e
`docker-compose.rollback.yml` (legado `cea874f`) permanecem no repositório só como histórico.

## Estado verificado (evidências em `docs/ma-unificado-09h-v3.md` e `09i`)
- Pacotes: v3 = 177 arquivos em `~/meu-assessor-implantacao/unificado-v3/`; rollback v3 = 175 arquivos em
  `~/meu-assessor-rollback/rollback-v3/`; conferidos arquivo a arquivo contra `MANIFESTO.v3.json` e `MANIFESTO.rollback-v3.json`.
- Validação na MESMA imagem de produção (`meu-assessor-app:rollback-20261105`, `sha256:338ff90d…`, Python 3.12.16, arm64) com
  PostgreSQL sintético em rede `--internal`: `pip check` sem conflitos; v3 = 454 aprovados; rollback v3 = 433 aprovados;
  0 falhas, 0 ignorados; os 6 testes PostgreSQL aprovados. Os containers existentes não mudaram (Id, `StartedAt`).
- Migrações da v3 e do rollback v3 = as do código atual (23 arquivos idênticos; cabeça `e7c2a4f9d318`). `alembic upgrade head`,
  executado pelo `CMD` da imagem ao recriar, deve ser um no-op **se o banco real já estiver na cabeça** (conferir na janela).
- NÃO verificado: dry-run no daemon real (recriação só de `app`), comportamento com o banco e o WhatsApp reais, equivalência
  WhatsApp × Voice. `maUnificado` permanece DESLIGADO.

## O que esta implantação faz (e o que não faz)
- Troca SÓ o código montado no container `app`: base `cea874f` + patches fixados (rota `/api/v1/assistente`, perfil somente
  leitura do coordenador, conversa por sessão, consumo atômico de TOTP da MATRIX-GUARD-05, testes). `app/dados` e
  `app/credenciais` continuam montados como antes.
- Mesma imagem de hoje: **sem build, sem baixar nada, sem trocar o Python, sem migração**. As dependências são as já instaladas
  na imagem (instaladas sem lock: FastAPI 0.115.6, SQLAlchemy 2.0.36, psycopg 3.2.3…), não as do `requirements.lock` do pacote;
  o `Dockerfile` do pacote (3.14.10) não é usado.
- **Não publica** o branch `dev/python-3.14.10`. Não exige as 7 variáveis da política.
- Efeito: o container recriado guarda as montagens do override; reinício acidental volta à v3, não à pasta do branch.

## Critérios para GO (todos ✅ no dia)
1. Guardião 0 (`diagnostico`, `validar`) e `ma.py --ambiente testes unidade-v3 conferir` → aprovado, 177 arquivos.
2. Pacotes intactos: conferir o hash de cada arquivo das duas pastas contra `MANIFESTO.v3.json` (177) e
   `MANIFESTO.rollback-v3.json` (175). O roteiro `scripts/validar-imagem-producao.py` já faz essa conferência (e aborta em qualquer
   divergência) antes de qualquer ensaio; ele só precisa ser reexecutado se os pacotes ou a imagem mudarem.
   **Pontos de montagem (MA-UNIFICADO-11, obrigatório):** `~/meu-assessor-implantacao/unificado-v3/app/{dados,credenciais}` e
   `~/meu-assessor-rollback/rollback-v3/app/{dados,credenciais}` devem existir como pastas VAZIAS (não links; modo 700). `/app` é montado só
   leitura e o runc não cria pontos de montagem nele (foi a causa da falha de 13/11/2026: `mkdirat … read-only file system`). Se o pacote for
   materializado de novo, recriar as duas pastas (`mkdir -m 700`) antes de qualquer `up`. Os overrides usam `create_host_path: false`: se uma
   origem real faltar, o Compose recusa subir em vez de criar uma pasta vazia que esconderia os dados. Conferir com
   `python3 -B scripts/validar-montagens-v3.py` (projeto Compose isolado, sem produção; reproduz a falha e prova a correção; deve terminar `aprovado: true`).
3. `docker image inspect meu-assessor-app:rollback-20261105 --format '{{.Id}}'` = `sha256:338ff90dd13ba67f47fd8a8fe686b0b01ef2b00818539215f75a88aed538b35f`
   e `shasum -a 256 -c ~/meu-assessor-rollback/imagem-338ff90d.tar.sha256` → OK.
4. `echo $HOME` correto no terminal usado (os overrides usam `${HOME}`) e a origem montada confere (sem imprimir segredos):
   `docker compose -f docker-compose.yml -f docker-compose.unificado-v3.yml config --format json | python3 -c "import sys,json;print(json.load(sys.stdin)['services']['app']['volumes'])"`
   → `/app` vindo de `…/meu-assessor-implantacao/unificado-v3/app` (somente leitura).
5. Linha de base (guardar a saída): `for c in $(docker ps -a -q --no-trunc); do docker inspect --format '{{.Id}} {{.Name}} {{.State.StartedAt}} {{.RestartCount}}' $c; done`
6. Simulação no daemon real: `docker compose --dry-run -f docker-compose.yml -f docker-compose.unificado-v3.yml up -d --no-deps app`
   deve mostrar SOMENTE `meu-assessor-app-1 Recreate`. Qualquer outro serviço → abortar.
7. Cópia de segurança do banco com menos de 2 h, verificada. `alembic current` do banco real = `e7c2a4f9d318`.
8. Depois das 14h (agendador fora da janela 06h30–14h), pouco uso, pastor presente. `maUnificado` DESLIGADO.

## Implantação (na pasta do projeto)
1. Anotar a hora. `docker compose -f docker-compose.yml -f docker-compose.unificado-v3.yml up -d --no-deps app`
   (`--no-deps` é OBRIGATÓRIO: sem ele o Compose recria `postgres` e `backup`, pois a pasta do projeto mudou de lugar).
2. Saúde (até 2 min):
   - `curl -s http://127.0.0.1:8000/health` → `"status":"ok"`
   - `curl -s -o /dev/null -w "%{http_code}\n" -X POST -H "Content-Type: application/json" -d '{"pergunta":"ajuda"}' http://127.0.0.1:8000/api/v1/assistente` → `401`
   - `docker inspect meu-assessor-app-1 --format '{{.RestartCount}} {{.Image}}'` → `0 sha256:338ff90d…`
   - `docker inspect meu-assessor-app-1 --format '{{range .Mounts}}{{.Destination}}={{.Source}} {{end}}'` → `/app` de `meu-assessor-implantacao/unificado-v3/app`
   - `docker logs --since 3m meu-assessor-app-1 2>&1 | grep -ci "traceback\|error"` → `0`
   - no grupo: `status` → resposta normal; depois uma pergunta comum.
3. Prova de escopo: repetir a linha de base (item 5): `Id` e `StartedAt` de `postgres`, `redis`, `evolution`, `n8n`/outros e
   `backup` IDÊNTICOS aos de antes; só `meu-assessor-app-1` muda.

## Interromper e voltar se QUALQUER um acontecer
`/health` sem resposta em 60 s · `RestartCount` > 0 · erro no log · `/assistente` ≠ 401 · `status` sem resposta em 2 min ·
mensagem automática inesperada no grupo · qualquer outro container com `StartedAt` alterado.
```
docker compose -f docker-compose.yml -f docker-compose.rollback-v3.yml up -d --no-deps app
```
Rollback v3 = mesma imagem + código `cea874f` com a correção TOTP, SEM a rota (175 arquivos). Depois dele `/assistente` volta
a dar 404 (esperado). Repetir a prova de escopo. **Atenção:** o rollback v3 foi validado na imagem com testes, mas ainda não foi
ensaiado como recriação real; o tempo de ~2,4 s medido antes se refere ao rollback legado.
O rollback legado (`docker-compose.rollback.yml`, `~/meu-assessor-rollback/cea874f`, 172 arquivos) **reintroduz o consumo
TOTP antigo**: só por decisão consciente do pastor. Se a imagem sumir: `docker load -i ~/meu-assessor-rollback/imagem-338ff90d.tar`
e conferir o ID. Último recurso: imagem pura (`5254fab`, sem S1–S3).

## Indisponibilidade (não garantida)
Caminho normal: parada + subida (segundos). Com falha: até 2 min para detectar + ~30 s de rollback → até ~3 min. O Evolution
entrega por webhook sem reentrega configurada: mensagens dessa janela podem se perder — conferir o grupo depois.

## Depois do sucesso
1. Homologar a voz: `defaults write br.matrix.meuassessor.voice maUnificado -bool true` e reabrir o MatrixVoice.
2. Manter `~/meu-assessor-rollback/` e a etiqueta `rollback-20261105` até 7 dias de estabilidade; nada é apagado automaticamente
   (a pasta contém dados sensíveis da imagem antiga). Idem as pastas v2, v3 e rollback v3.
3. Publicar o branch inteiro é OUTRA implantação, com as 7 variáveis (`scripts/conferir-politica-env.py`).
