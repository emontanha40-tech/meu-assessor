# Missão integrada D → G — entrega consolidada

07/11/2026. **Meu Assessor: NÃO APTO PARA PRODUÇÃO.**

## Situação por etapa

| Etapa | Classificação | Evidência e limite |
| --- | --- | --- |
| D | IMPLEMENTADA E TESTADA, em ambiente sintético | Ed25519, contrato canônico, cadastro público explícito de teste, consumo/revogação/cota duráveis; identidade e emissor operacionais desativados |
| E | IMPLEMENTADA E TESTADA, no escopo local autorizado | 25 testes D–G aprovados, concorrência entre processos e regressão consolidada; não equivale a homologação de kernel, energia ou produção |
| F | IMPLEMENTADA E TESTADA, em cópias sintéticas | Cinco procedimentos existentes, correção assinada, diff, testes, journal e reversão; escrita em fontes reais desativada |
| G | IMPLEMENTADA E TESTADA, com três fixtures | Cadastros/raízes/políticas, journals físicos e memória segregados; projetos reais externos não cadastrados |
| Ativação operacional D/F/G | PREPARADA, não autorizada nesta missão | Depende de emissor independente do proprietário, cadastro público protegido, âncora de estado e revisão do núcleo |

## Preservação e arquivos

Diagnóstico inicial e final pelo executor: raiz física
`/Users/Windows/Documents/Meu assessor/Projetos/meu-assessor`, branch
`dev/python-3.14.10`, desenvolvimento, hook íntegro, código 0.
Status Git inicial consultado pelo executor: 22 arquivos rastreados modificados,
mais entradas novas preexistentes. Nenhuma alteração do proprietário foi descartada.

Foram criados dez arquivos; nenhum arquivo preexistente foi editado nesta missão:

1. `scripts/protecao/autoridade_sintetica.py` — D e protocolo de consumo durável.
2. `scripts/protecao/autocorrecao_assinada.py` — integração F com C/C.2/D.
3. `scripts/protecao/projetos_sinteticos.py` — cadastro G fechado e segregação.
4. `scripts/protecao/inteligencia/missao.py` — planejamento consultivo, sem I/O.
5. `scripts/testar-matrix-dg.py` — roteiro fixo com contexto/hook e rede bloqueada.
6. `tests/protecao/test_matrix_dg.py` — ponte para a suíte oficial existente.
7. `tests/matrix_dg/test_autoridade.py` — testes adversariais e demonstração.
8. `docs/guardiao-matrix-2/ARQUITETURA-DG.md` — desenho, protocolo e limites.
9. `docs/guardiao-matrix-2/PROPOSTA-SELETOR-TESTES-DG.patch` — proposta NÃO aplicada.
10. `docs/guardiao-matrix-2/ENTREGA-DG.md` — este relatório.

Hashes iniciais/finais iguais para executor, mecanismos C/C.1 e C.2, sandbox
Compose, política, fonte do hook, AGENTS e documento real ETAPA-C.md.
O hook instalado foi conferido pelo diagnóstico oficial. Não foram alterados
Git, configuração de desenvolvimento, demais projetos ou dependências.
Ed25519 usa `cryptography 50.0.2`, já presente no interpretador Python 3.13.17.

## Testes atuais

Comando efetivamente executado na raiz, pelo mecanismo permitido:

```sh
/usr/bin/env -i PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=pt_BR.UTF-8 \
  PYTHONDONTWRITEBYTECODE=1 MA_AMBIENTE=testes \
  /Library/Frameworks/Python.framework/Versions/3.13/bin/python3 -B \
  scripts/ma.py --ambiente testes testes protecao
```

Última execução: **100 verificações protegidas aprovadas**, zero falhas/erros,
código **0**, 20,843 segundos (21,027 segundos no processo completo).
Pontes internas também aprovadas:

| Conjunto | Aprovados | Ignorados |
| --- | ---: | ---: |
| D–G | 25 | 0 |
| C | 27 | 0 |
| C.1 | 23 | 0 |
| C.2 | 22 | 0 |
| Lightsail sintético | 30 | 0 |
| Aplicação isolada | 478 | 19 |

As contagens internas não devem ser somadas às pontes como uma descoberta única.
São resultados desta missão, não reaproveitamento dos números históricos.
Houve uma execução consolidada inicial e outra após mudanças concretas no ledger,
segregação e testes. Não houve falha de teste ou retry de recusa real do Guardião.

Cobertura D–G: assinatura válida/inválida, adulteração de contrato, chave desconhecida,
expiração/revogação, projeto/ambiente/sessão/referência divergentes, operação proibida
mesmo assinada, prompt/JSON não autorizadores, cotas e ID de reprodução, finalização
fora de ordem ou cruzada, concorrência entre quatro processos, escrita parcial,
recuperação, corrupção/remoção/rollback observado do journal, links e caminhos externos,
journals e memória separados, troca de raiz/repositório, cinco procedimentos de
correção, alteração concorrente preservada, regressão anterior e orquestração sem retry.

Os testes por categoria incluem normalização, formatação, diagnóstico fictício,
relatório próprio e artefato fictício. O emissor Ed25519 foi um processo local
descartável de testes, sem persistência da chave privada e sem identidade real.

## Demonstração assinada

Contrato verificado:
`51e1e79d18b40c8b35e381b4cafb5a4b4552afb0663ae8510e1482a5d20cefcf`.
Operação:
`b3c6100df821bf015a01143ca1041ec41b7e96e3d54af6300b5a2233113eca4c`.

Artefatos retidos, todos sintéticos:

- Cópia/relatório: `/private/tmp/ma-autocorrecao-sintetica-uo_w69ig/relatorios/entrega-dg.json`.
- Diff: `/private/tmp/ma-autocorrecao-sintetica-uo_w69ig/revisoes/demonstracao-assinada.patch`.
- Trilha C.2: `/private/tmp/ma-autocorrecao-sintetica-uo_w69ig/journal-c2/eventos.json`.
- Consumo e resultado assinados por vínculo de contrato:
  `/private/tmp/ma-autocorrecao-sintetica-54m0gw6_/journal-c2/eventos.json`.

O último item é um ledger com hashes encadeados e vínculo ao contrato assinado;
**os eventos do journal não possuem assinatura criptográfica própria**.

Resultado: problema mecânico conhecido identificado, risco baixo sintético,
contrato/assinatura/escopo conferidos, reserva consumida antes da correção, diff
não vazio de **152 bytes**, equivalência exata/tokens, fonte intacta e reversão lógica.
O diff normaliza CRLF para LF e remove somente a quebra final excedente.

Hash da fonte antes/depois da operação e da visão revertida:
`a3102c5e78fd58dc3a2d42d3dde88a6f6ffc9a4e3e1deefa20b4334513572a4b`.
Hash da cópia corrigida:
`42e1bd65dd68be0684834ecffa1b180fcd9012f241ae5cf63f644405aac69e70`.
Trilha da cópia: reservada → planejada → aplicada → verificada → revertida.
Ledger de autoridade: consumida → revertida; cota não devolvida.
Permissão do ledger observada: 0600; diretório do backend: 0700.
Digest final do ledger:
`04d8d8848e781cd23409e95739d3c97fe6b541c7096cf99bde07abac9684ea0c`.

## Isolamento e ajustes preventivos

Quatro processos disputaram uma autorização de uso único: exatamente um consumo
aprovado. Os demais foram recusados por contenção ou cota, sem retry.
Autorizações de A foram recusadas em B/C. Três journals foram criados em raízes
distintas e receberam somente eventos de seu projeto. Memória não atravessou
cadastros. Foram testados nomes semelhantes, links cruzados e troca de identidade.
As fixtures `.git` são estruturas fictícias, não repositórios Git inicializados;
nenhum comando Git direto foi usado para criá-las.

A revisão preventiva corrigiu, antes da entrega final:

- Finalização de duas utilizações fora de ordem, vinculando resultado à reserva exata.
- Possibilidade de reciclar identificador de operação já finalizada.
- Tratamento de journal removido como estado vazio: agora a ausência bloqueia.
- Regressão de estado já observado pela instância: agora é conflito.
- Registro incorreto de metadados para categorias não documentais: estas usam
  seu escopo no ledger de autoridade e relatório próprio, sem alterar o schema C.2.

Nenhuma dessas correções modificou decisões do núcleo, hooks, sandbox ou permissões.

## Pendências, bloqueios e próxima autorização

Desativados: identidade do proprietário, cadastro público operacional, emissão ou
importação de autorizações reais, revogação operacional, autocorreção geral,
escrita em fontes reais e cadastro dos outros projetos reais.

Ainda não comprovados: corte de energia, reboot, armazenamento operacional,
isolamento de kernel, resistência a processos hostis e detecção de snapshot antigo
restaurado antes de uma nova instância. Cadeia de hashes e flock não substituem
âncora independente, assinatura dos eventos ou isolamento do sistema operacional.
O relógio e o emissor/cadastro sintéticos não são autoridades operacionais confiáveis.

O E05 real do Compose permanece pendente. Não houve execução Docker/Compose,
AWS, migração, banco real, credencial, WhatsApp, Evolution, n8n, commit, push ou deploy.

O seletor de testes atual só permite a suíte protegida consolidada; não foi criada
rota alternativa. O patch anexo propõe um seletor fechado para testes D–G, mas NÃO
foi aplicado porque altera o núcleo. Sua aprovação é opcional para reduzir o custo
das próximas iterações. A integração operacional com assinatura no executor também
permanece dependência futura, não foi aplicada por um caminho paralelo.

Próxima ação mínima: aprovar o desenho do emissor independente do proprietário,
cadastro público protegido e âncora durável, ainda sem escrita real; depois revisar
uma integração exata no executor. Ativação dos outros projetos exige autorização
individual futura. Não há medição de ganho de produtividade real nesta simulação.
Foram evitados pedidos intermediários, reinstalações e repetição do Compose bloqueado;
isso não comprova autonomia de produção ou segurança integral.
