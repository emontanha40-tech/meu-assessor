# MA-UNIFICADO-09H — v3 e rollback v3 materializados; overrides novos; lacunas delimitadas

13/11/2026. Checkpoint curto. **GO técnico para a preparação (pacotes e overrides prontos e
conferidos). NO-GO para implantação. Nada executado em produção.** Sem acesso a containers,
daemon, banco, WhatsApp, Evolution, `.env`; sem up/restart/deploy/push/limpeza. Guardião,
Lightsail e código não alterados.

## Materialização (ações protegidas) e conferência

`ma.py --ambiente testes unidade-v3 montar` e `rollback` (código 0), artefatos novos em
`/private/tmp/ma-v3-artefato-nhix70t4` (v3) e `…-ka023r2k` (rollback v3). Cópia exata (`diff -r`
idêntico, sem links simbólicos) para destinos novos, que não existiam:

| Pacote | Destino | Arquivos | Manifesto (SHA-256) |
|---|---|---|---|
| v3 | `~/meu-assessor-implantacao/unificado-v3/` (`app/`, `MANIFESTO.json`, `ORIGEM.json`) | 177 | `f83e1a8f…a6b8` |
| rollback v3 | `~/meu-assessor-rollback/rollback-v3/` (idem) | 175 | `56ac4ca9…9c54` |

Hash de cada arquivo conferido contra `MANIFESTO.v3.json` / `MANIFESTO.rollback-v3.json`, nos
artefatos e nas cópias. `ORIGEM.json`: base `cea874f`, patches fixados, `rollback_mantem_correcao_totp`.
Correção TOTP presente nos dois (`acesso.py` `57a0c624…`; UPDATE condicional, `rowcount`,
`object_session`). `autorizacao.py`, `confirmacoes.py` e `seguranca.py` idênticos à referência
de produção. Rota unificada (`conversas.py`): presente na v3, ausente no rollback v3.
Unidades antigas intactas: v2 (174 arquivos) e legado `cea874f` (172).

## Overrides

Criados `docker-compose.unificado-v3.yml` (`dd167c8e…`) e `docker-compose.rollback-v3.yml`
(`22661949…`), só `services.app`, mesma imagem `meu-assessor-app:rollback-20261105`, `:ro`
no pacote correspondente, `./app/dados` e `./app/credenciais` como antes. **Não editei os
existentes:** `docker-compose.unificado.yml` (v2, `94dd6af1…`) e `docker-compose.rollback.yml`
(legado, `49175e65…`) e `docker-compose.yml` (`c49b9934…`) têm os mesmos hashes de antes. Motivo:
preservar o rollback legado e impedir que o procedimento antigo implante a v3 sem querer,
enquanto há lacunas abertas. Atenção: `procedimento-atualizacao-backend-unificado.md` ainda
descreve a v2 (174 arquivos, `montar-unidade-minima.py`) e precisa de revisão antes da janela.

Comparação estática repetida (mesmo método da 09G; não é dry-run): em v3, rollback v3, v2 e
legado, somente `app` difere da base; `postgres`, `redis`, `evolution`, `n8n`, `backup` e
`app_demo` idênticos; chaves de topo idênticas. Em `app` mudam `build`, `image`, `pull_policy` e
`volumes`; `environment`, `ports`, `restart` e `depends_on` iguais à base. v3 × rollback v3 diferem só
em `volumes`. Origens montadas existem e têm 177 e 175 arquivos. Nenhum serviço depende de `app`.

## Lacunas (resolvidas ou documentadas)

1. **Python 3.12: NÃO resolvida.** Não há 3.12 nem gerenciador local (só 3.13 e o 3.9 do
   sistema); instalar software não foi autorizado, e a imagem só pode ser inspecionada no daemon
   real (proibido). Evidência parcial: 163 (v3) e 161 (rollback v3) arquivos `.py` válidos na
   gramática 3.12, sem recursos exclusivos de 3.13/3.14 (heurística textual). **Não é
   execução:** compatibilidade de APIs e das dependências instaladas na imagem segue sem prova.
   Nota: o `Dockerfile` do pacote diz `python:3.14.10-slim` e o `requirements.lock` fixa versões de
   outro conjunto que as da imagem em uso; como os overrides não fazem build, o que vale são as
   dependências já instaladas na imagem `338ff90d…`, não conhecidas aqui.
2. **6 testes PostgreSQL: NÃO resolvida.** Não há PostgreSQL local. O teste só roda dentro de um
   container criado por `validar-python314.py` (`/.dockerenv` e URL fixa), isto é, no daemon
   real. Permanecem ignorados; o banco real não foi tocado.
3. Dry-run no daemon real e prova de recriação: continuam exclusivos da janela autorizada.

## Testes

Nenhum código mudou nesta missão, então a suíte protegida (133) e as suítes v3/rollback
(448/427) não foram repetidas. Verificações novas: manifestos arquivo a arquivo (artefatos e
cópias), TOTP/produção, `diff -r`, comparação estática e sintaxe 3.12.

## Decisão

GO técnico: pacotes e overrides v3/rollback v3 prontos, conferidos e isolados a `app`.
NO-GO para implantação até: (a) provar compatibilidade na imagem 3.12 com as dependências dela
(ensaio descartável autorizado ou, na janela, leitura da imagem); (b) PostgreSQL descartável
autorizado ou aceite explícito do risco; (c) revisar o procedimento v2; (d) executar o
checklist da 09G com os arquivos v3 (config-hash, dry-run `--no-deps app` mostrando só
`meu-assessor-app-1 Recreate`, `StartedAt`/`Id` dos demais antes e depois).
