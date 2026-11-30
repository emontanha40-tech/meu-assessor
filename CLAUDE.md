# Meu Assessor — instruções para o Claude

## Idioma (obrigatório)
- Use **sempre português do Brasil** em tudo: respostas, explicações, perguntas,
  descrições de tarefas e da lista de tarefas, descrições de comandos, mensagens de commit,
  comentários e docstrings no código, nomes de testes e textos para o usuário.
- Nunca troque para inglês no meio da conversa, mesmo que um erro, log ou ferramenta esteja em inglês:
  explique em português.
- Vale também depois de ler sites, sistemas ou documentos em inglês (Power BI, Azure, Outlook), em respostas
  longas e em respostas curtas a perguntas diretas: a resposta final ao usuário é **sempre** em português.
  Antes de enviar, confira se o texto está em português.
- **Durante o trabalho também:** as mensagens curtas entre um passo e outro ("estou abrindo…", "agora vou…"),
  a descrição de cada comando (campo `description` do PowerShell/Bash), os resumos de ações no navegador e os
  itens da lista de tarefas aparecem para o pastor em tempo real — **todos em português**, nunca em inglês.
- Termos técnicos sem tradução comum (webhook, commit, Docker, API) podem ficar como estão.
- Nomes de variáveis e funções seguem o padrão já usado no código (em português).

## Jeito de explicar
- O usuário não é programador: explique passo a passo, com linguagem simples e direta.
- Comandos para o usuário rodar vão em blocos separados, prontos para copiar (PowerShell no Windows).

## Dados sempre por igreja (regra do pastor, 25/10/2026)

"Por igreja" é a lógica de programação e de interface para **todos** os dados. Todo módulo novo (indicadores,
fidelidade, Escola Sabatina, visitas, estudos, metas…) deve:
- responder para **uma igreja** quando ela for citada ("… de Sertaneja") e, no distrito, mostrar **uma linha por
  igreja** além do total;
- entrar na ficha da igreja (`painel.ficha_igreja`) e numa coluna da visão do distrito (`painel.visao_distrito`);
- quando a fonte só tiver parte das igrejas, dizer de onde veio cada número e quais igrejas faltam.

## Princípios permanentes (pedido do pastor, 27/10/2026)

Leia `docs/PRINCIPIOS.md` antes de mudar comportamento. Em resumo:
- **Cérebro e corpo**: Meu Assessor é o cérebro (IA, automações, dados, WhatsApp); Pastor One é o corpo, que mostra
  tudo o que está no cérebro pela API `/api/v1` (sem segundo banco, sem segundo cérebro).
- **WhatsApp curto, detalhes no app**: até ~15 linhas; lista grande vira resumo + "📱 detalhes no app".
  Formato: blocos separados por linha em branco, um item por linha com "•", nada grudado com ";".
- **Independente do distrito**: nada preso ao distrito atual no código. Identidade em `DISTRITO_NOME`,
  `ASSOCIACAO_NOME`, `ASSOCIACAO_SIGLA`, `CIDADE`, `ESTADO`; igrejas, apelidos e dados vêm do banco. Toda regra nova
  precisa funcionar com qualquer lista de igrejas. No produto, cada pastor enxerga só o próprio distrito.
- **Aprender sempre, dentro das regras**: o que o pastor ensina fica no banco e o cérebro lê sempre; cada correção
  vira regra **e** teste; o uso real (`app/dados/uso_cerebro.jsonl`) orienta os ajustes; melhorias são sugeridas
  ("💡"), nunca aplicadas sozinhas. As regras do pastor estão acima de tudo.

<!-- regras-engenheiro-senior-v1 -->
## Regras de Engenharia Sênior (obrigatórias)

Ao iniciar, leia `docs/REGRAS_ENGENHEIRO_SENIOR.md` e `docs/REGRAS_ENGENHEIRO.md` (cópia das regras do Assessor de Programação; a fonte é o repositório `Assessor-Programacao`) além de `MAPA.md` e `STATUS_ATUAL.md`. Resumo:

- Dúvida/ideia: responda sem alterar código. Ajuste rápido: execute, valide e atualize `STATUS_ATUAL.md`. Tarefa grande: fatias pequenas, uma etapa validada por vez.
- Bug ou serviço fora do ar: leia os logs reais antes de diagnosticar ou editar.
- Faça backup antes de alterar, teste em cópia/sandbox, valide (sintaxe, build, testes) e só reinicie serviço depois de validar, com smoke test real.
- Nunca crie `.md` solto na raiz (use `docs/`). Nunca versione nem mostre segredos (`.env`, chaves, tokens, bancos).
- Ao final, audite: sintaxe, testes e ausência de segredos; responda de forma resumida.
- Ações com efeito fora do projeto (enviar ao GitHub, juntar Pull Request, reiniciar produção) pedem confirmação do pastor Eduardo.
<!-- /regras-engenheiro-senior-v1 -->
