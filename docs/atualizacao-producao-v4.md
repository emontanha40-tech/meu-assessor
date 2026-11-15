# Atualização de produção — unidade v4 (Pastor One integrado) · 15/11/2026

**Estado: PREPARADA E ENSAIADA. NÃO EXECUTADA.** Precisa da autorização final do pastor, em janela marcada.
Nada foi mudado na produção: ela continua na unidade v3 (`docker-compose.unificado-v3.yml`, contêiner iniciado em 15/11 03:38).

## 1. O que está em produção hoje (verificado só lendo, sem segredos)
| Item | Hoje (v3) | Depois (v4) |
|---|---|---|
| Imagem | `meu-assessor-app:rollback-20261105` (Python 3.12) | **a mesma** (sem build, sem download) |
| Código | `~/meu-assessor-implantacao/unificado-v3/app` (só leitura) | `~/meu-assessor-implantacao/unificado-v4/app` (188 arquivos, `MANIFESTO.v4.sha256`) |
| Migrações de banco | 23 | **as mesmas 23** (arquivo por arquivo idênticas): o banco não muda |
| Rotas `/api/v1` | 47 | 53 |
| Cérebro (IA) | Claude, teto `TETO_IA_USD_MES` | **igual** (padrão "claude"); ChatGPT só depois do orçamento aprovado |

## 2. O que a v4 traz
- Rota da **Comissão Intencional** para o app (no WhatsApp ela já existe) e PDF da pauta.
- Cérebro com **motores** (ChatGPT, IA local, Claude) — **desligado** até o pastor definir o teto do ChatGPT.
- **Áudio no app** (`/transcrever`, Whisper do próprio Meu Assessor; o áudio não é guardado).
- **Comandos pelo app em dois passos** (`/comando` → `/comando/confirmar`), com auditoria e sem envio de WhatsApp.
- **Orçamento da IA** (`/ia/orcamento`): motores, tetos e gasto do mês, sem chaves.
- **Política operacional** (vinda das alterações de 05–13/11): cada efeito externo (WhatsApp, IA, agenda, integrações) só roda
  se estiver ligado na configuração.

## 3. ⚠️ Risco encontrado e já tratado
A política operacional faz o código nascer **desligado** quando faltam as variáveis dela. Ensaio com a v4 **sem** as variáveis:
`/webhook/evolution` → **503** e "agendador desabilitado pela política operacional" (o WhatsApp pararia em silêncio).
**Tratado** em `docker-compose.unificado-v4.yml`: `MODO_OPERACIONAL=producao` + as 6 chaves `…_HABILITADO=true`.
Ensaio **com** as variáveis: webhook → 401 (ligado e protegido), "agendador iniciado: resumo e aniversários a partir das 06:30",
0 erros.

## 4. Testes (todos com dados fictícios, sem rede)
| Onde | Resultado |
|---|---|
| Suíte isolada do repositório (Python 3.14.10 + PostgreSQL) | 561 aprovados, 19 pulados + 19 de PostgreSQL aprovados |
| **Dentro da imagem de produção** (Python 3.12.16), código v4 só leitura | **561 aprovados**, 19 pulados |
| Subida como a produção (PostgreSQL descartável, rede interna, apagado no fim) | 23 migrações ok em banco vazio · `/health` 200 · rotas novas → 401 sem login · 0 erros |
| `docker compose … up --dry-run --no-deps app` | só `meu-assessor-app-1` é recriado (Postgres, Redis, Evolution e backup intocados) |
| Pastor One (app) | unitários 70/70 · visuais 56/56 · ensaio AWS 10/10 (iPhone e Mac) |

## 5. Impacto no dia
- Só o contêiner **app** reinicia: cerca de 10 a 20 segundos fora do ar. **Evolution (WhatsApp) não reinicia** e não pede QR.
- Durante esses segundos, uma mensagem que chegar ao grupo pode não ser processada (o Evolution tenta entregar ao app e ele
  ainda está subindo). **Fazer em horário calmo** (ex.: à noite) e, se algo for enviado nesse intervalo, repetir.
- O cérebro, os tetos e o comportamento do WhatsApp **não mudam**.

## 6. Backup
- Automático diário em `app/dados/backups/assessor-AAAA-MM-DD.sql.gz` (conferido: 10/11 a 15/11, a de hoje íntegra).
- No dia, antes de tudo, uma cópia manual com nome próprio (não é apagada pela rotina):
```
docker exec meu-assessor-postgres-1 pg_dump -U assessor -d assessor --no-owner | gzip > app/dados/backups/assessor-pre-v4-$(date +%Y-%m-%d_%H%M%S).sql.gz
```
Como as migrações são as mesmas, o banco **não muda** na atualização; a cópia é só por precaução.

## 7. Passo a passo (somente com autorização final)
Na pasta `meu-assessor`:
```
# 1) conferir que a unidade v4 está íntegra (nenhum arquivo mudou desde o ensaio)
cd ~/meu-assessor-implantacao/unificado-v4/app && shasum -a 256 -c ../MANIFESTO.v4.sha256 --quiet && cd -
# 2) cópia manual do banco (seção 6)
# 3) atualizar SÓ o app
docker compose -f docker-compose.yml -f docker-compose.unificado-v4.yml up -d --no-deps app
# 4) conferir
curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:8000/health            # 200
curl -s -o /dev/null -w "%{http_code}\n" -X POST http://127.0.0.1:8000/webhook/evolution   # 401 (WhatsApp ligado)
docker logs --since 2m meu-assessor-app-1 2>&1 | grep -E "agendador|Traceback"   # "agendador iniciado", sem Traceback
```
5) Mandar "status" no grupo do WhatsApp e ver a resposta. 6) Abrir o Pastor One e a Comissão Intencional de uma igreja.

## 8. Volta (rollback) — 1 comando, volta exatamente para hoje
```
docker compose -f docker-compose.yml -f docker-compose.unificado-v3.yml up -d --no-deps app
```
O banco não precisa voltar (nada mudou nele). Se algum dia precisar: restaurar a cópia `assessor-pre-v4-…` (procedimento em
`docs/procedimento-atualizacao-backend-unificado.md`).

## 9. Depois da v4 (decisões separadas do pastor)
- **ChatGPT como cérebro principal**: aprovar o orçamento (estimativa em `docs/ia-motores-e-custos.md`) e então
  `CEREBRO_MOTORES=openai,local,claude` + `TETO_OPENAI_USD_MES=<valor>` (mudança de configuração, também com autorização).
- **AWS** (Fase 2/3): continua dependendo de firewall, credenciais de escrita, cliente Google e DNS.
