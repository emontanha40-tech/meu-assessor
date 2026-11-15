# C.1 — piloto documental supervisionado

Execução autorizada em 07/11/2026, exclusivamente no Meu Assessor.
Resultado: **aprovado para este piloto**, sem ativação de autocorreção geral.
O sistema permanece **NÃO APTO PARA PRODUÇÃO**.

## Implementação e contrato

- `scripts/ma.py`: admissão C.1 com digest fixo, contexto de desenvolvimento,
  hook íntegro e gramática exata `--ambiente desenvolvimento piloto-c1`.
- `scripts/protecao/autocorrecao.py`: contrato separado, leitor somente leitura,
  cópia temporária exclusiva, transformação exata, evidências e reversão lógica.
  O código anterior do laboratório sintético foi preservado integralmente.
- `scripts/testar-c1-isolado.py`, `tests/protecao/test_contrato_c1.py` e
  `tests/autocorrecao_c1/test_contrato_c1.py`: ponte fixa e 23 casos fictícios.
- `docs/protecao-desenvolvimento.md`: documentação da admissão fechada.
- Este relatório: registro técnico da entrega; não constitui autorização futura.

Fonte única: `docs/guardiao-matrix-2/ETAPA-C.md`, máximo 8.192 bytes.
Tamanho observado: 7.454 bytes. Nenhum caminho livre é recebido pela ação.
Digest SHA-256 do contrato:
`a27f90234bce9f13bfa6e4ddb4b721a273f70663592e91235a22f0e9c7952170`.
O contrato exige somente normalização CRLF para LF e uma quebra final; compara
a transformação exata e os tokens. Não permite alterações de palavras ou Markdown.
Admissão e consumo verificam identidade do objeto, digest e contexto; a capacidade
interna expira em 120 segundos e é consumida uma vez.

## Validação anterior ao piloto

Comando executado pelo procedimento oficial, com ambiente temporário mínimo:

```sh
/usr/bin/env -i PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=pt_BR.UTF-8 \
  PYTHONDONTWRITEBYTECODE=1 MA_AMBIENTE=testes \
  /Library/Frameworks/Python.framework/Versions/3.13/bin/python3 -B \
  scripts/ma.py --ambiente testes testes protecao
```

Resultado: código 0, **98 verificações protegidas aprovadas**, 19,622 segundos.
Interpretador utilizado: **Python 3.13.17**, no caminho explícito acima.
Inclui pontes que executaram 23 casos C.1, 27 casos do laboratório anterior,
30 testes Lightsail e a regressão isolada da aplicação (478 aprovados,
19 ignorados). As contagens internas não devem ser somadas às pontes como
se fossem uma única descoberta de testes.

Os casos C.1 usam fonte fictícia, contexto simulado e hash da fixture:
admissão exata, contrato adulterado/copiado, pin independente, hook/contexto,
hash e limite incorretos, fonte/diretório symlink, hardlink, tipo de arquivo,
capacidade expirada/consumida, transformação mecânica, resultado sem alteração,
fonte concorrente, troca de inode com mesmo conteúdo, cópia/saída concorrentes,
plano/destino livre, falhas antes/durante escrita, interrupção, falha de fechamento,
piloto sintético completo, argumentos CLI e separação do contrato anterior.
Não executam o piloto sobre a fonte real. Rede bloqueada no roteiro de testes;
subprocessos reais de C.1 não são necessários. Isso não equivale a isolamento
de kernel contra código hostil executado pelo mesmo usuário.

## Execução real única

Contexto e hook revalidados pelo diagnóstico oficial: raiz física esperada,
branch `dev/python-3.14.10`, ambiente `desenvolvimento`, hook instalado e íntegro.

```sh
/usr/bin/env -i PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=pt_BR.UTF-8 \
  PYTHONDONTWRITEBYTECODE=1 MA_AMBIENTE=desenvolvimento \
  /Library/Frameworks/Python.framework/Versions/3.13/bin/python3 -B \
  scripts/ma.py --ambiente desenvolvimento piloto-c1
```

Executado uma vez, código **0**, duração observada **0,366 segundo**.
Área própria: `/private/tmp/ma-autocorrecao-c1-8ainnakv`.

- Cópia inicial: `documentacao/manual.md`.
- Resultado: `revisoes/a8fadca118fb0578390b79ff204f6e26/documentacao__manual.md`.
- Diff revisável: `diferencas.patch`.
- Evidências: `relatorio.json`; retorno sanitizado confirma fechamento dos descritores.

SHA-256 antes e depois da fonte, da cópia normalizada e da visão revertida:
`d134a7317e3fc4a5046c7ab100be93c817517c919ca3337a56c0f09ebaaedc4e`.
Identidade antes/depois idêntica (dispositivo, inode, tamanho, mtime, ctime,
permissões e número de links). O original não foi escrito.

O documento já estava normalizado: **diff vazio, zero linhas**, sem diferenças
artificiais. O comportamento de transformação efetiva foi demonstrado pelas
fixtures CRLF, não por alteração desnecessária da fonte real.
Reversão lógica confirmada: publicação desfeita, visão restaurada à cópia inicial,
sem reescrever fontes nem excluir artefatos. Os temporários ficam disponíveis
para revisão; nenhuma limpeza destrutiva foi executada.

## Preservação e limites

Hashes anteriores de política, fonte do hook, sandbox/Compose, AGENTS, Compose de
desenvolvimento e testes sintéticos anteriores permaneceram iguais. As funções
anteriores de validação de contexto, ambiente, Git, hook e admissão sintética
permaneceram idênticas; a alteração do executor acrescenta somente a rota C.1.
Alterações locais preexistentes foram preservadas, sem reversões ou sobrescrita.
Na conferência final pelo executor, permaneceram 22 arquivos rastreados modificados;
as entradas novas agrupadas passaram de 25 para 26, incluindo a nova área de testes.
Hashes da implementação testada permaneceram iguais após a execução real. O diagnóstico
final voltou a confirmar contexto e hook, com código 0. Isso não certifica o histórico
Git nem a segurança integral de todas as alterações locais anteriores.
Nenhum Docker real, AWS, banco, credencial, integração, commit, push ou deploy.

O relatório temporário não é journal transacional durável. A admissão não é uma
assinatura independente nem uma autorização irrestrita; chamadas diretas e outras
aplicações não ficam protegidas pelo executor. A capacidade de uso único não impede
outra invocação futura: essa invocação exige nova autorização. Memória de sucesso
não concede permissões. Não houve alteração de políticas permanentes ou sandbox.

Próxima evolução recomendada: propor journal durável com estados de operação e
contrato aprovado independentemente, incluindo limites persistentes de uso e
recuperação após interrupção. Essa evolução requer aprovação específica antes da
implementação. Para reduzir interrupções, medir sucesso por categoria, conflitos
detectados, reversões comprovadas e solicitações de autorização realmente evitadas.
Nesta tarefa não houve confirmação intermediária, repetição do piloto ou fallback.
