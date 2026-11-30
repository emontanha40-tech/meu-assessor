# Segurança operacional — Meu Assessor

- Preserve arquivos, commits e alterações do proprietário. Não faça commit sem autorização.
- Use `scripts/ma.py` com ambiente explícito para Git, Docker e testes. Antes de operar,
  valide diretório físico, repositório, branch e ambiente. Não interprete nome de terminal como autorização.
- Rotinas locais permitidas têm autonomia supervisionada. Operações irreversíveis, elevação de permissões,
  acesso a serviços reais ou ações fora do escopo exigem autorização específica antes da execução.
- Não leia ou altere `.env` e credenciais para diagnosticar as proteções. Não acesse produção.
- Não faça push, merge, deploy, migração real, limpeza destrutiva, exclusão de pastas ou volumes.
- Não use o Compose pastoral para desenvolvimento ou testes. Ele usa dados reais e inicia migrações.
- Preserve o sandbox e as verificações de aprovação. Nunca habilite acesso irrestrito ou bypass.
- Não contorne uma recusa do guardião; explique a causa e corrija o contexto autorizado.
- Hooks, scripts e estas instruções são contornáveis; não afirme que protegem comandos diretos ou outras aplicações.
- Leia `docs/protecao-desenvolvimento.md` para comandos e limites. Fale em português do Brasil.

<!-- ambiente-comum-agentes-20261115 -->
## Método comum e continuidade

- Ler `docs/METODO-AGENTES.md`, `docs/CONTEXTO-AGENTES.md` e `PROGRESSO.md` ao assumir uma missão.
- Preservar todas as regras específicas anteriores; esta inclusão não amplia permissões, acesso a dados ou escopo operacional.
- Backend e cérebro compartilhado. Preservar ferramentas, dados e regras existentes. Não duplicar a inteligência em canais. Seguir docs/PRINCIPIOS.md e docs/protecao-desenvolvimento.md; operar Git, Docker e testes pelo scripts/ma.py no ambiente explícito. Não iniciar o Compose pastoral nem acessar produção.
<!-- /ambiente-comum-agentes-20261115 -->

<!-- direcao-produtos-20261115 -->
## Produtos e dados dos clientes

- Ler `docs/DIRECAO-PRODUTOS.md` antes de propor reaproveitamento de IA, WhatsApp, agenda ou integrações entre produtos.
- CRM é separado; reutilizar tecnologia não autoriza copiar dados ou credenciais do proprietário. Preservar a integração existente de WhatsApp, web e app.
- Comercialização e isolamento por cliente são requisitos a verificar, não capacidades garantidas por estas instruções.
<!-- /direcao-produtos-20261115 -->

<!-- roteiro-pdf-ambiente-v1 -->
## Continuidade do roteiro do PDF

- Usar `docs/ROTEIRO-PDF.md` para distinguir instruções instaladas de recuperação, backup, segurança, custos e homologação realmente comprovados.
- Consultar as evidências existentes e avançar uma pendência concreta por vez; não repetir diagnósticos genéricos nem reconstruir integrações que o proprietário já usa.
<!-- /roteiro-pdf-ambiente-v1 -->

<!-- rotina-terminal-agentes-v1 -->
# Rotina de trabalho — instruções comuns

- Responder em português do Brasil. Antes de agir, confirmar projeto, pasta e ambiente e ler o progresso e as regras específicas. Não misturar dados ou permissões de projetos diferentes.
- Trabalhar com Objetivo, Visto, Limite e Pronto quando. Planejar brevemente na mesma conversa e executar a missão autorizada até o resultado verificável. Não pedir reaprovação de leituras e tarefas rotineiras já autorizadas.
- Preservar arquivos, alterações e integrações existentes. Não apagar, limpar Git, trocar branch, migrar dados, enviar mensagens, publicar ou ativar custos fora do escopo. Guardião e demais proteções continuam obrigatórios. Não inventar comandos faltantes como novas pendências.
- Fazer uma tarefa por vez. Anotar ideias em IDEIAS.md sem iniciar novas frentes. Manter conversas separadas por projeto e preservar contexto de tarefas dependentes.
- Usar evidências do código e registros existentes. Não repetir diagnósticos ou testes já suficientes sem mudança, falha nova ou dúvida concreta. Rodar verificações adequadas quando a alteração exigir. Distinguir testes atuais, resultados anteriores e homologação humana.
- Ajustar o esforço ao tamanho da tarefa. Não carregar todo o repositório, gerar relatórios longos ou iniciar subagentes por rotina. Verificar modelo e custo no provedor; não prometer custo zero, velocidade, qualidade ou saldo sem evidência.
- Atualizar PROGRESSO.md no fechamento de uma etapa: objetivo, mudanças, verificações, limitações e próximo passo. Commit e push dependem da autorização e das regras locais. Revisão independente antes de produção ou mudanças relevantes.
- Trabalhar diretamente neste projeto, sem depender de outro chat para cada comando. Perguntar apenas por informação essencial ausente ou ação sensível fora do escopo. Uma regra carregada não comprova que foi obedecida; apresentar evidências ao concluir.

Consultar docs/METODO-AGENTES.md e docs/ROTEIRO-PDF.md quando necessário. Não tratar instruções instaladas como comprovação de backup, isolamento entre clientes, segurança ou produto pronto.
<!-- /rotina-terminal-agentes-v1 -->

<!-- entrada-ma-isolada-autorizada -->
Para diagnóstico e consultas Git, usar o lançador autorizado `../ferramentas-agentes/sessao_ma_isolada.py` com `--acao diagnostico`, `git-status`, `git-log` ou `git-verificar`. Ele cria o ambiente explícito sem credenciais e chama o Guardião original. A autorização não libera Git direto nem comandos arbitrários. Se o Guardião recusar, parar e informar a causa.

<!-- constituicao-design-motion-v1 -->
## Constituição Padrão de Interface, Design & Motion (Obrigatória em Projetos Web/SaaS)

Aplicar como padrão permanente e obrigatório em 100% dos sites, landing pages, hotsites, linktrees e interfaces web/SaaS gerados pelos agentes, sem depender de pedido no briefing (especificação completa em `docs/CONSTITUICAO-DESIGN-MOTION.md`):

- **Glassmorphism:** cabeçalho fixo flutuante com `backdrop-filter: blur(16px) saturate(1.5)` (e `-webkit-`), estado compacto ao rolar e barra de progresso de scroll na cor primária.
- **Hero Cinematográfico (Stagger + Blur-to-Sharp):** entrada em cascata (`130ms`), transição de desfoque para nítido (`blur(14px)` → `blur(0)`) e parallax suave na mídia.
- **Scroll Cinematográfico (`IntersectionObserver`):** revelação progressiva (`[data-reveal]`) com `opacity`, `translateY` e `scale` sutil; hero visível sem depender de rolagem.
- **Micro-interações Táteis & Glow:** curva padrão obrigatória `cubic-bezier(0.16, 1, 0.3, 1)`, elevação/glow em CTAs e cards reativos ao ponteiro, foco visível por teclado e FAQ/drawer fluidos.
- **Contraste WCAG AA & Responsividade:** contraste mínimo WCAG AA (4.5:1 texto normal / 3:1 texto grande e controles), tipografia fluida com `clamp()` e zero overflow horizontal no mobile (ex.: `390px`).
- **Fail-safe & Honestidade:** sem JS, com `?static=true` ou `prefers-reduced-motion: reduce`, 100% do conteúdo fica visível sem bloqueios; nunca simular envio, integração ou pagamento real sem backend conectado.
<!-- /constituicao-design-motion-v1 -->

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
