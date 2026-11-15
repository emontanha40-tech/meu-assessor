# Entrega C.2 — autoridade simulada e journal durável

07/11/2026. **Implementado e validado somente em laboratório sintético.**
Meu Assessor permanece **NÃO APTO PARA PRODUÇÃO**.

## Arquitetura e arquivos

Foram criados seis arquivos, sem editar arquivos preexistentes:

| Arquivo | Finalidade |
| --- | --- |
| `scripts/protecao/autocorrecao_c2.py` | Contrato fechado por categoria/sessão, proposta canônica pendente, journal atômico e laboratório reversível |
| `scripts/testar-c2-isolado.py` | Roteiro fixo, validação oficial de contexto/hook e bloqueio de rede nos testes |
| `tests/protecao/test_contrato_c2.py` | Ponte para a descoberta já permitida pelo executor |
| `tests/autocorrecao_c2/test_journal.py` | 22 testes sintéticos e demonstração retida |
| `docs/guardiao-matrix-2/ETAPA-C2.md` | Protocolo, limites, aprovação pendente e recuperação |
| `docs/guardiao-matrix-2/ENTREGA-C2.md` | Este relatório consolidado |

Não foi acrescentada ação CLI. O contrato admite somente formatação do arquivo
sintético `documentacao/manual.md`, em testes, duas operações por sessão de até
120 segundos, um arquivo de até 8.192 bytes. Cada operação usa uma nova admissão
oficial do contrato C e uma raiz sintética própria; a autoridade anterior não é
reiniciada ou reutilizada. O journal mantém a cota da sessão C.2, inclusive falhas.

Digest canônico do contrato C.2:
`d69926b8ccc962cb931a118055a948c2b87e8c86cecfb3dcda2fd0324a585adc`.
A proposta de aprovação permanece pendente e não habilita escrita real.
Novas categorias, arquivos, diretórios, tipos e permissões não podem ser
introduzidos por JSON, texto da IA ou resultado de ferramentas.

O journal usa snapshots integrais, gravação completa, fsync, replace atômico,
lock cooperativo e conferência de identidade/hash. O protocolo encadeia hashes,
limita campos e estados, registra conflitos e interrupções, e recusa corrupção.
Reabertura valida o journal; recuperação despublica a visão e encerra operações
incompletas sem reaplicar correções ou apagar artefatos concorrentes.

## Validação

Contexto inicial/final pelo Guardião: raiz física obrigatória, branch
`dev/python-3.14.10`, desenvolvimento, hook íntegro, código 0.
Estado Git inicial inventariado: 22 arquivos rastreados modificados e alterações
novas preexistentes preservadas. Não houve descarte ou sobrescrita dessas alterações.

Comando utilizado, exclusivamente pelo procedimento autorizado:

```sh
/usr/bin/env -i PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=pt_BR.UTF-8 \
  PYTHONDONTWRITEBYTECODE=1 MA_AMBIENTE=testes \
  /Library/Frameworks/Python.framework/Versions/3.13/bin/python3 -B \
  scripts/ma.py --ambiente testes testes protecao
```

Última execução: **99 verificações protegidas aprovadas**, zero falhas/erros,
código **0**, 19,701 segundos na suíte (19,862 segundos no processo completo).
As pontes incluídas executaram:

- C.2: **22 aprovados**.
- C anterior: **27 aprovados**.
- C.1: **23 aprovados**.
- Lightsail sintético: **30 aprovados**.
- Aplicação isolada: **478 aprovados e 19 ignorados**.

As contagens internas não são somáveis às pontes como uma única descoberta.
Uma execução intermediária encontrou erro na expectativa do novo teste de
concorrência: a injeção atingia a verificação anterior à publicação. O teste foi
ajustado para simular a alteração após publicação e confirmar sua classificação
e reversão. As alterações seguintes foram revalidadas na execução final acima.
Não houve correção de políticas para obter aprovação.

## Demonstração preservada

Área: `/private/tmp/ma-autocorrecao-sintetica-rsctx4sr`.
Operação: `25bb153a8a57a65c96b53fa5f3910f45812028a4ffde98aff626327ecfba8f83`.

- Relatório: `relatorios/demonstracao-c2.json`.
- Journal: `journal-c2/eventos.json`.
- Diff: `revisoes/diff-25bb153a8a57a65c96b53fa5f3910f45812028a4ffde98aff626327ecfba8f83.patch`.
- Fonte fictícia preservada: `documentacao/manual.md`.

O diff possui **152 bytes**, é não vazio e mostra CRLF → LF e retirada da quebra
final excedente. Palavras e estrutura Markdown permaneceram equivalentes pela
comparação exata da transformação e dos tokens. Não houve correção semântica.

Hash antes:
`a3102c5e78fd58dc3a2d42d3dde88a6f6ffc9a4e3e1deefa20b4334513572a4b`.
Hash da cópia corrigida:
`42e1bd65dd68be0684834ecffa1b180fcd9012f241ae5cf63f644405aac69e70`.
Reversão confirmada: visão retornou à fonte fictícia inicial, sem reescrever a
fonte ou excluir arquivos. Hash da fonte conferido novamente após a execução.

Journal observado: reservada → planejada → aplicada → verificada → revertida.
Permissões confirmadas: arquivo 0600, diretório 0700.
Digest do último evento:
`1ed8fdb714d21945030ddb612f1c65f2657428daf917f3ec25acdd98e729ea73`.
As demonstrações das execuções anteriores também ficaram em suas áreas próprias;
nenhuma foi utilizada como autorização de nova operação.

## Preservação, pendências e produtividade

Hashes iniciais/finais iguais para `scripts/ma.py`, mecanismo C/C.1 completo,
`compose_lightsail.py`, política, fonte do hook, `AGENTS.md` e documento real
`ETAPA-C.md`. Diagnóstico final voltou a confirmar integridade do hook instalado.
Nenhum acesso a projetos externos, credenciais, AWS, Docker real, bancos reais,
migração, automação, commit, push ou deploy. Não houve nova execução real C.1.

Ganhos comprovados em laboratório: duas operações por sessão com cotas duráveis,
serialização sem perda de eventos e nenhuma confirmação intermediária nesta tarefa.
Não há medição de tempo economizado em desenvolvimento real. Duração dos 22 testes
C.2: 0,315 segundo na última execução; isso não é indicador de autonomia de produção.

Pendências: aprovação independente assinada, âncora contra restauração de journal
antigo, recuperação após reboot e interrupção abrupta real. Cadeia de hashes não
impede adulteração deliberada pelo mesmo usuário; flock depende de cooperação.
O laboratório não cria uma fronteira de segurança para comandos diretos ou outras
aplicações. A recuperação testada reabre a raiz sintética já admitida, sem importação
livre ou descoberta automática de diretórios persistidos.

Próxima autorização mínima: projetar e homologar um aprovador independente com
contrato, sessão, prazo, cotas e referência assinados, sem ativar escrita real ainda.
A implementação desse aprovador e um futuro piloto de escrita real exigem aprovação
específica. Não está autorizada autocorreção geral ou operação de produção.
