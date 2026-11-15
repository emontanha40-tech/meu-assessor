# MATRIX-ENV-03 — validação da inicialização

Data: 13/11/2026. Nenhuma implantação realizada.

## Mecanismo executado

O executor continua herdando variáveis incompatíveis. A correção aplicada foi uma
fronteira explícita de inicialização por processo, sem mudar o ambiente do daemon,
configurações globais ou o Guardião. Não é correção persistente do Codex.

Prefixo utilizado, a partir da raiz física do repositório:

```sh
/usr/bin/env -i PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=pt_BR.UTF-8 \
  PYTHONDONTWRITEBYTECODE=1 MA_AMBIENTE=desenvolvimento \
  /bin/zsh -f -c '<verificação de presença e comandos protegidos>'
```

Dentro de cada processo foram verificadas as presenças de GIT_PAGER e SSH_AUTH_SOCK
sem publicar valores. Ambas ausentes. Em seguida, com o Python absoluto
`/Library/Frameworks/Python.framework/Versions/3.13/bin/python3 -B`, foram executados:

```sh
scripts/ma.py --ambiente desenvolvimento diagnostico
scripts/ma.py --ambiente desenvolvimento validar
scripts/ma.py --ambiente desenvolvimento git status
```

| Execução independente | diagnostico | validar | git status |
|---|---|---|---|
| 1 | 0 | 0 | 0 |
| 2 | 0 | 0 | 0 |

Contexto aprovado: raiz física esperada, branch dev/python-3.14.10,
ambiente desenvolvimento e hook instalado. Nenhum endpoint foi consultado.
Há numerosas alterações anteriores e arquivos não rastreados; foram preservados.

## Limites e pendências

GIT_PAGER tem forte indício de injeção pelo daemon Codex; a origem exata de
SSH_AUTH_SOCK não foi comprovada. A inicialização mínima evita herança de ambas
nos processos protegidos, sem permitir suas entradas no Guardião.

A unidade v3 não foi montada. O montador existente aplica somente o patch da rota;
o patch base-producao.patch existe e ainda precisa ser integrado antes dele.
O ma.py não admite montagem da unidade ou dry-run Compose desta missão.
O montador chama Git diretamente; executá-lo assim contrariaria as regras locais.
É necessário revisar uma admissão fechada dessas operações antes de executá-las,
sem ampliar para comandos arbitrários. Nenhuma recusa foi contornada.

Sem novos testes da aplicação, manifesto v3, ensaio de rollback ou dry-run.
Decisão: ambiente mínimo aprovado nos comandos exercitados; NO-GO para a unidade v3.
