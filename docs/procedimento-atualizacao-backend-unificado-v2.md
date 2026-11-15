# Procedimento — implantação MÍNIMA do Meu Assessor unificado (override) — PREPARADO, NÃO EXECUTADO

Revisado em 13/11/2026 (missões MA-UNIFICADO-04 e 05). Substitui a versão que publicava o branch inteiro. Nada foi executado em produção.

## O que esta implantação faz (e o que não faz)
- Troca SÓ o código montado no container `app` pela **unidade mínima**: commit `cea874f` (o que rodava quando o app subiu em 05/11)
  + `implantacao/unificado-min/unidade-minima.patch` (rota `/api/v1/assistente`, perfil somente leitura do coordenador, conversa
  por sessão, filtro de sexo corrigido — correção 2 aprovada —, testes). Montada e conferida por `scripts/montar-unidade-minima.py` em `~/meu-assessor-implantacao/unificado-min`.
- Mesma imagem de hoje (`sha256:338ff90d…`, Python 3.12): **sem build, sem trocar Python, sem migração** (banco já em `e7c2a4f9d318`).
- **Não publica** o branch `dev/python-3.14.10` (fundação de autorização, política operacional, Python 3.14 ficam para depois).
- **Não precisa** das 7 variáveis da política: a unidade não tem a política (igual à produção de hoje).
- Efeito colateral bom: o container recriado guarda as montagens do override; um reinício acidental (Mac/Docker) volta à unidade
  mínima, e não mais à pasta do branch (o risco "WhatsApp para no próximo reinício" deixa de existir).
- Correção 2 (filtro de sexo) INCLUÍDA por decisão do pastor; correção 1 (igreja com nome completo) ADIADA para a publicação do
  branch (`correcoes-opcionais.patch`, não aplicada). Ver `implantacao/unificado-min/LEIA-ME.md`.

## Critérios para GO (todos ✅ no dia)
1. `python3 scripts/montar-unidade-minima.py --conferir` → **CONFERE** (174 arquivos).
2. `docker image inspect meu-assessor-app:rollback-20261105 --format '{{.Id}}'` = `sha256:338ff90dd13ba67f47fd8a8fe686b0b01ef2b00818539215f75a88aed538b35f`
   e `shasum -a 256 -c ~/meu-assessor-rollback/imagem-338ff90d.tar.sha256` → OK (rollback recuperável).
3. Simulação sem executar: `docker compose --dry-run -f docker-compose.yml -f docker-compose.unificado.yml up -d --no-deps app`
   mostra SÓ `meu-assessor-app-1 Recreate`.
4. Cópia de segurança do banco com menos de 2 h, verificada.
5. Depois das 14h (o agendador fica fora da janela 06h30–14h; as marcas diárias já impedem repetição), horário de pouco uso, pastor presente.
6. `maUnificado` DESLIGADO (o Voice só passa a usar a rota quando o pastor ligar, depois da saúde ok).

## Implantação (na pasta do projeto)
1. Anotar a hora. `docker compose -f docker-compose.yml -f docker-compose.unificado.yml up -d --no-deps app`
   (`--no-deps` é OBRIGATÓRIO: sem ele o Compose recria o Postgres — visto na simulação.)
2. Testes de saúde (até 2 min):
   - `curl -s http://127.0.0.1:8000/health` → `"status":"ok"`
   - `curl -s -o /dev/null -w "%{http_code}\n" -X POST -H "Content-Type: application/json" -d '{"pergunta":"ajuda"}' http://127.0.0.1:8000/api/v1/assistente` → `401` (antes era 404)
   - `docker inspect meu-assessor-app-1 --format '{{.RestartCount}} {{.Image}}'` → `0 sha256:338ff90d…`
   - `docker inspect meu-assessor-app-1 --format '{{range .Mounts}}{{.Destination}}={{.Source}} {{end}}'` → `/app` vindo de `meu-assessor-implantacao/unificado-min/app`
   - `docker logs --since 3m meu-assessor-app-1 2>&1 | grep -ci "traceback\|error"` → `0`
   - no grupo: `status` → resposta normal; depois uma pergunta comum.

## Interromper e voltar se QUALQUER um acontecer
`/health` sem resposta em 60 s · `RestartCount` > 0 · erro no log · `/assistente` ≠ 401 · `status` sem resposta em 2 min ·
mensagem automática inesperada no grupo.
```
docker compose -f docker-compose.yml -f docker-compose.rollback.yml up -d --no-deps app
```
Rollback = mesma imagem (`338ff90d…`) + código congelado `cea874f` (172 arquivos conferidos, `~/meu-assessor-rollback/`), já
ensaiado (`/health` 2,4 s, 0 erro). Depois do rollback, `/assistente` volta a dar 404 (esperado). Se a imagem sumir:
`docker load -i ~/meu-assessor-rollback/imagem-338ff90d.tar` e conferir o ID. Último recurso: imagem pura (`5254fab`, sem S1–S3).

## Indisponibilidade (não garantida)
Caminho normal: parada + subida (2,4 s medidos em descartável) → segundos. Com falha: até 2 min para detectar + ~30 s de rollback
→ até ~3 min. O Evolution entrega por webhook sem reentrega configurada: mensagens que chegarem nessa janela podem se perder —
conferir o grupo depois.

## Depois do sucesso
1. Homologar a voz: `defaults write br.matrix.meuassessor.voice maUnificado -bool true` e reabrir o MatrixVoice.
2. Manter `~/meu-assessor-rollback/` e a etiqueta `rollback-20261105` até 7 dias de estabilidade comprovada; aí o pastor decide
   apagar (nada é apagado automaticamente; a pasta contém dados sensíveis da imagem antiga).
3. Publicar o branch inteiro é OUTRA implantação, com as 7 variáveis (`scripts/conferir-politica-env.py`).
