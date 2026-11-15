# Pastor One com dados reais — validação (14/11/2026)

Decisão do dono: validar o que já existe (sem mudar produção) e parar a demonstração sem apagar.

## Verificado (somente leitura)
- Backend real `meu-assessor-app-1` (compose `docker-compose.yml` + `docker-compose.unificado-v3.yml`), porta 127.0.0.1:8000,
  banco `assessor` no serviço `postgres` (`meu-assessor-postgres-1`). `/health` 200; `/app/` 200; `/api/v1/eu` sem sessão = 401.
- A interface servida em `/app/` é **idêntica** (SHA-256, arquivo por arquivo) a `Pastor-One/public/app/` — é o Pastor One
  com os dados reais, protegido por senha + código de 6 dígitos.
- Cliente `/conexao/` do Pastor One: 13/13 testes sintéticos; endpoints `/eu`, `/igrejas`, `/distrito`, `/fontes`, `/entrar`,
  `/sair` existem no v3. As telas novas (`/demo/`, `/conexao/`) ainda NÃO são servidas pelo backend (etapa própria).
- Dados fictícios: demonstração `pastorone-demo` (porta 8001, banco `pastorone_demo`), vinda da cópia antiga
  `~/Documents/meu-assessor`. Outro banco antigo, `meu-assessor-real-postgres-1` (cópia `~/Projetos/meu-assessor`), não é usado.
- Cloudflare Worker `pastor-one`: sem API ligada; nenhum túnel/rede privada ativos — iPhone ainda sem caminho até os dados reais.

## Feito
- `docker stop pastorone-demo-app_demo-1 pastorone-demo-postgres-1` (política `unless-stopped`: continuam parados após reinício
  do Docker). Volume `pastorone-demo_postgres_data` preservado. Backend real seguiu 200.
- Efeito colateral conhecido: `MatrixVoice --simulate` (testes que usam a porta 8001) fica indisponível enquanto a demo estiver parada.

## Voltar atrás
```
docker start pastorone-demo-postgres-1 pastorone-demo-app_demo-1
```

## Pendente
- Teste humano do dono em http://127.0.0.1:8000/app/ (checklist no fim da conversa de 14/11).
- Telas novas com dados reais e acesso pelo iPhone: escopo, riscos, testes e rollback para autorização específica.
