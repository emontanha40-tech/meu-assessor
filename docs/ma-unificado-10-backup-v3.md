# MA-UNIFICADO-10 / BACKUP FINAL — backup novo, íntegro e dentro da janela

13/11/2026 (21:08). Checkpoint curto, sem conteúdo do dump, credenciais ou dados pastorais.
**Backup aprovado. GO operacional para decisão A2.** Parado antes do `up` real: sem implantação,
sem `up`/`down`/restart, sem migração, restauração ou remoção de arquivos; `maUnificado` desligado.

## O que foi feito

`pg_dump -U assessor -d assessor --no-owner | gzip` (o mesmo comando validado do container `backup`), via `docker exec` no
`meu-assessor-postgres-1`, com sessão forçada a somente leitura (`default_transaction_read_only=on`). `pg_dump` já usa um
único snapshot, portanto o dump é consistente. Status de cada etapa do `pipe` conferido: `pg_dump=0`, `gzip=0`, stderr vazio.
Gravado como temporário (`umask 077`, `noclobber`) e renomeado só após a verificação.

Arquivo: `app/dados/backups/assessor-pre-v3-2026-11-13_210828.sql.gz` — 304.219 bytes, modo `600`, dono do usuário.
O nome não casa com `assessor-20*.sql.gz`, padrão que a limpeza automática do container `backup` apaga com mais de 30 dias.
A pasta está fora do Git (ignorada). Espaço: 24 GiB livres.

## Verificação (sem exibir conteúdo)

| Item | Resultado |
|---|---|
| Integridade | `gzip -t` OK |
| Legibilidade | descompressão completa: 7.762 linhas, 978.839 bytes |
| Formato | cabeçalho e rodapé `PostgreSQL database dump` / `dump complete` presentes |
| Consistência com o banco | 34 tabelas em `public` = 34 `CREATE TABLE` = 34 blocos `COPY`, todos fechados |
| Revisão Alembic | `e7c2a4f9d318` presente no dump e no banco |
| Tamanho | coerente com os anteriores (304.286 do manual das 17:42; 298.679 do diário) |
| Idade | 0 min na verificação; **dentro dos 120 min**. Gate repetido na hora do `up` |

## Revalidação operacional

Os 11 containers com Id, estado, `StartedAt` e `RestartCount` idênticos à linha de base A1; 6 redes e 6 volumes; imagem do `app-1`
`338ff90d…`. `/health` 200 (`status ok`), `/assistente` sem credencial = 404 (baseline), Evolution 200. Guardião 0; hashes de
`ma.py`, `compose_lightsail.py`, `docker-compose.yml` e dos dois overrides inalterados; pacotes v3 (177) e rollback v3 (175)
conferem. Backups anteriores intactos (13 → 14), nenhum `.tmp` restante.

## Decisão

**GO para a decisão A2.** Condição de execução: o backup deve ter menos de 120 min na hora do `up`; se passar disso, gerar outro
pelo mesmo procedimento. Demais gates (linha de base de Id/`StartedAt` repetida, após as 14h, pastor presente, `maUnificado`
desligado) e os critérios de rollback estão em `procedimento-atualizacao-backend-unificado.md`.

## Riscos residuais

Restauração **não testada** (o backup é íntegro e consistente, mas ninguém o restaurou); backup não guarda `app/credenciais` nem
`app/dados` além do banco; rollback v3 nunca recriado de verdade; perda de webhook do Evolution de até ~3 min na troca;
Voice e WhatsApp reais não testados; comandos Docker fora do `ma.py`. Os arquivos de backup contêm dados pastorais: manter
`600` e não copiar para fora do host sem decisão.
