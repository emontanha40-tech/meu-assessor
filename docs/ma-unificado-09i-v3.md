# MA-UNIFICADO-09I — v3 e rollback v3 validados na imagem de produção, com PostgreSQL sintético

13/11/2026. Checkpoint curto. **GO técnico para a janela de implantação (sujeito ao checklist do procedimento).
NO-GO para implantar agora.** Nada implantado; `maUnificado` desligado; Guardião, MFA, Lightsail e produção
não alterados.

## Execução (uma vez, 24 s, código 0, identidade `ma-v3-val-02438e93a4`)

Roteiro novo `scripts/validar-imagem-producao.py` (sem argumentos; guarda que recusa tudo fora da lista: sem
`--privileged`, portas, socket, `-v`, `prune`, `compose`, `pull`, build, parada ou `rm` sem identidade confirmada). Rodado
diretamente com ambiente mínimo e o socket do cadastro, no mesmo padrão do `testes python314`, e **não** pelo `ma.py`: criar uma
suíte nomeada nele seria ampliar o Guardião, que ficou fora do escopo. Pacotes conferidos por hash antes e depois (montados `:ro`).

| Item | Resultado |
|---|---|
| Imagem | `meu-assessor-app:rollback-20261105` = `sha256:338ff90d…b35f` (confere), linux/arm64 |
| Python | `Python 3.12.16` (esperado) |
| `pip check` | `No broken requirements found.` |
| v3 (177 arquivos) | 454 aprovados, 0 falhas, 0 erros, 0 ignorados |
| rollback v3 (175 arquivos) | 433 aprovados, 0 falhas, 0 erros, 0 ignorados |
| PostgreSQL sintético | 6 aprovados, 0 ignorados (`test_confirmacao_json_e_fuso`, `test_contribuicao_ficticia_cifrada`, `test_ferramenta_restrita_e_auditoria`, `test_login_e_expiracao`, `test_modelos_e_restricao_unica`, `test_resposta_restrita_fora_do_historico`, todos `_no_postgres`) |

Os 6 testes antes ignorados agora rodam: 448 → 454 e 427 → 433.

## Isolamento (comprovado)

Rede `--internal` exclusiva, PostgreSQL `postgres:16-alpine` em tmpfs com usuário sintético e `trust`, sem portas, sem socket,
sem volume (só o pacote `:ro`), `--cap-drop ALL`, `--read-only`, `--user 65534`, `--pull never`, nunca o `CMD` da imagem
(sem `alembic`). Conferência independente depois do ensaio, contra a linha de base anterior ao script: os **11 containers
existentes com os mesmos Id, estado, `StartedAt` e `RestartCount`**; redes e 6 volumes inalterados; zero containers ou redes com o
rótulo do ensaio; imagem de produção e `postgres:16-alpine` preservadas (o roteiro não remove imagens). Limpeza: só o
PostgreSQL e a rede do ensaio, após confirmar o rótulo; os containers de teste são `--rm`. Logs sintéticos preservados em
`/private/tmp/ma-v3-val-02438e93a4-*`.

## Documentação operacional

`procedimento-atualizacao-backend-unificado.md` reescrito para a v3 (overrides `unificado-v3`/`rollback-v3`, GO, prova de escopo
com Id e `StartedAt`, rollback v3, legado como exceção). A versão anterior ficou em
`procedimento-atualizacao-backend-unificado-v2.md` (mesmo hash). Migrações da v3 e do rollback v3 = as do código atual
(23 arquivos idênticos; cabeça `e7c2a4f9d318`).

## Testes e integridade

Suíte protegida: 144 aprovados (133 + 11 do roteiro, com Docker simulado). Guardião 0; hashes de `ma.py`,
`compose_lightsail.py`, política, hook e `acesso.py` inalterados.

## Riscos residuais (não fechados)

- Dry-run no daemon real e prova de recriação só de `app`: pendentes, exclusivos da janela.
- Banco real na cabeça `e7c2a4f9d318` e `alembic upgrade head` como no-op: a conferir na janela; comportamento com WhatsApp,
  Evolution e MFA reais não testado; equivalência WhatsApp × Voice não validada.
- Dependências da imagem são mais antigas que o lock; a suíte passou nelas, mas cobre o código, não a carga real.
- O rollback v3 ainda não foi ensaiado como recriação real (só como suíte na imagem).
- Roteiro rodado fora do `ma.py`; incorporá-lo ao Guardião exige autorização específica.
- Artefatos `ma-v3-artefato-*` e logs em `/private/tmp`: nada removido.
