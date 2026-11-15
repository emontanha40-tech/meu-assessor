# MA-UNIFICADO-09G — prova estática de isolamento (NÃO é dry-run)

13/11/2026. Checkpoint curto. **Análise estática de arquivos: não substitui o dry-run, não prova
a recriação real e não consultou Docker, daemon, `.env`, banco, WhatsApp ou Evolution.**
Nada instalado, nada executado contra containers, sem up/restart/down, deploy ou push. Nenhum
código, Guardião, Lightsail ou política alterado; único arquivo criado: este relatório.

## Método e seus limites

Não existe ação do Guardião que renderize estas composições (`docker validar-lightsail` é fixa
nos YAML do Lightsail; ampliar o Guardião estava fora do escopo). Usei leitura estática com
PyYAML, interpretando `!reset` e `!override` e aplicando o merge do Compose somente às quatro
chaves que os overrides usam (`image`, `build`, `pull_policy`, `volumes`); a análise aborta se
surgir qualquer outra chave ou serviço. Não é o renderizador do Compose: compara o texto
**antes** da interpolação de variáveis (`${HOME}` etc.) e não vê containers em execução.

Arquivos (SHA-256): `docker-compose.yml` `c49b9934…`, `docker-compose.unificado.yml`
`94dd6af1…`, `docker-compose.rollback.yml` `49175e65…`. "Base" = `docker-compose.yml`; "v3" e
"rollback" = base + o override correspondente (os overrides atuais, ver ressalva abaixo).

## Resultado: só o serviço app muda

| Serviço | base = v3 | base = rollback | v3 = rollback |
|---|---|---|---|
| app | não | não | não |
| postgres, redis, evolution, n8n, backup, app_demo | sim | sim | sim |

Cada override define só `services.app`; chaves de topo (`name`, volumes nomeados) idênticas.
Campos de `app` que mudam (base → v3 e base → rollback): `build` (removido), `image`
(`meu-assessor-app:rollback-20261105`), `pull_policy` (`never`) e `volumes`. Não mudam:
`environment`, `ports` (`127.0.0.1:8000:8000`), `restart`, `depends_on`. v3 e rollback diferem
só no `volumes`: origem de `/app` (`~/meu-assessor-implantacao/unificado-min/app` × 
`~/meu-assessor-rollback/cea874f/app`, ambos `:ro`); `./app/dados` e `./app/credenciais` iguais.

## Dependências e escopo de `up -d --no-deps app`

`app` depende só de `postgres` (`service_healthy`). Nenhum serviço depende de `app`, e não há
`links`, `volumes_from`, `network_mode` ou `extends` apontando para ele: recriar `app` não tem
cascata por dependentes. `app` não usa volume nomeado. Com `--no-deps` o alvo é `{app}` e
`postgres` fica fora; `app_demo` (perfil `demo`) não participa e mantém a montagem original.

## Limitações (o que esta análise NÃO prova)

1. Não prova recriação real: a decisão do Compose compara a configuração com labels
   (`config-hash`) dos containers existentes, que exigem o daemon.
2. O procedimento registra que, sem `--no-deps`, `postgres` e `backup` seriam recriados porque a
   pasta do projeto mudou de lugar (caminhos relativos `./init`, `./app/dados/backups`). Isso é
   estado de containers: não é verificável aqui e justifica o `--no-deps` obrigatório.
3. **Os overrides atuais não materializam a v3.** `unificado` monta a unidade **v2** (174
   arquivos, sem a correção TOTP e sem `validacao-v3`); `rollback` monta o `cea874f` legado (172
   arquivos), que **reintroduz o consumo TOTP antigo**. Não existe diretório nem override da v3
   (177 arquivos) nem do rollback-v3 (175). Esta prova vale para o formato dos overrides, e deve
   ser repetida sobre os overrides definitivos da v3.
4. **Python:** as suítes v3/rollback (448/427 aprovados) rodaram no runtime local 3.13.17; a imagem
   de produção é Python 3.12 com suas próprias dependências. Compatibilidade na imagem não foi
   verificada. Sem homologação PostgreSQL (6 testes ignorados).

## Decisão

**GO para preparação operacional** (materializar a v3, criar overrides v3/rollback-v3, repetir
esta análise, ensaiar na janela). **NO-GO para implantação** até fechar os itens 3 e 4 e o
checklist abaixo; a prova de recriação só virá do dry-run no daemon real em janela autorizada.

## Checklist para a janela autorizada (nada disto foi executado)

Antes (sem alterar produção)
1. Guardião 0 (`diagnostico`, `validar`, `git status`); hashes da política, hook, patches e
   manifestos iguais aos deste checkpoint; correção TOTP presente (`acesso.py` `57a0c624…`).
2. Materializar a v3 em diretório novo e exclusivo e conferir contra `MANIFESTO.v3.json` (177);
   idem rollback-v3 (175). Requer autorização (o `montar` atual grava só em `/private/tmp`).
3. Criar `docker-compose.unificado-v3.yml` e `docker-compose.rollback-v3.yml` (só `services.app`) e
   repetir a comparação estática: só `app` difere. Decidir se o rollback legado (`cea874f`,
   TOTP antigo) é aceitável; recomendado o rollback-v3.
4. Resolver a lacuna Python 3.12 × 3.13 (ensaio da suíte na imagem de produção, em descartável).
5. `docker image inspect meu-assessor-app:rollback-20261105` = `sha256:338ff90d…` e
   `shasum -c imagem-338ff90d.tar.sha256` OK; cópia do banco com menos de 2 h, verificada.
6. Janela depois das 14h, pastor presente, `maUnificado` DESLIGADO, sem automação pendente.
7. Somente leitura no daemon real: `docker compose … config --hash '*'` por serviço contra o
   label `com.docker.compose.config-hash` dos containers; registrar quais divergem (esperado:
   `app`; possivelmente `postgres`/`backup` pela mudança de pasta). Registrar `StartedAt` e
   `Id` de todos os containers (linha de base).
8. `docker compose --dry-run -f docker-compose.yml -f <override-v3> up -d --no-deps app`: deve
   mostrar **somente** `meu-assessor-app-1 Recreate`. Qualquer outro serviço → abortar.

Durante e depois (conforme `procedimento-atualizacao-backend-unificado.md`)
9. Implantar com `--no-deps`; `/health` ok em 60 s; `/api/v1/assistente` = 401; `RestartCount` 0;
   montagem de `/app` vindo do diretório v3; logs sem erro; pergunta comum no grupo.
10. Prova de escopo: `StartedAt` e `Id` de postgres, redis, evolution, n8n e backup idênticos aos
    registrados no item 7. Gatilhos de rollback: `/health` mudo, `RestartCount` > 0, erro no log,
    `/assistente` ≠ 401, mensagem automática inesperada. Rollback pelo override rollback-v3 e
    nova prova de escopo igual à do item 10.
