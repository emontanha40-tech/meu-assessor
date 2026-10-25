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
