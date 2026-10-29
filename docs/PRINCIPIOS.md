# Princípios permanentes — Meu Assessor (cérebro) + Pastor One (corpo)

Registrado a pedido do pastor em 27/10/2026. Vale para os **dois projetos**, para todo código novo e para qualquer
IA ou pessoa que trabalhe neles. Quando uma regra daqui conflitar com outra coisa, **vale a regra do pastor**.

---

## 1. A visão: cérebro e corpo

- **Meu Assessor é o cérebro.** IA, automações, cruzamento de dados, memória e WhatsApp. Tudo o que o sistema
  sabe e aprende mora aqui (banco, regras, ferramentas da IA, o que o pastor ensinou).
- **Pastor One é o corpo e a vida do cérebro.** O aplicativo que **mostra tudo o que está no cérebro**: painéis,
  listas completas, gráficos, relatórios, e depois a conversa com a IA. Ele não tem um segundo cérebro nem um banco
  paralelo: usa a API do Meu Assessor (`/api/v1`) sobre as mesmas funções `dados_*`.
- **Um robô de alta performance que fica mais forte com o tempo** (seção 6), sempre dentro das regras do pastor
  (seção 2).

## 2. Regras do pastor (não mudam sem ele pedir)

**Jeito de falar**
- Tudo em português do Brasil, simples, passo a passo (o pastor não é programador).
- Trata-se o pastor por "pastor" (ou pelo nome configurado em `PASTOR_NOME`).

**Dados**
- **Por igreja**: todo dado responde para uma igreja quando ela é citada e, no distrito, uma linha por igreja
  além do total; quando a fonte só tem parte das igrejas, diz quais faltam.
- **Nunca inventar**: número, nome, data e telefone vêm do banco. Sem o dado, diz que não tem e de onde viria.
  Vazio aparece como "Sem dados", nunca como zero.
- **Fonte e data** junto de todo número (ex.: "Power BI set/2026", "ACMS de 24/10").
- O que se repete em boletins diferentes vale o **mais atualizado** (indicadores unificados).
- **Liderança** (o dado mais usado): sempre **por departamento do ACMS**, com o cargo certo em cada um, nomes em
  português e um jeito só de escrever cada cargo; quem é de outra igreja aparece com a igreja dela. No fim, o que
  parece errado ou faltando no ACMS, para o pastor pedir a correção ao secretário.
- **Igreja organizada x grupo** (regra do pastor, 28/10/2026): o tipo vem do ACMS ("Tipo de Igreja": Church/Group).
  Igreja organizada é dirigida por **anciãos**; **grupo é dirigido por um diretor**, então "Diretor(a)" no
  Ancionato/Diretoria do grupo é o cargo certo e aparece como "Diretoria do grupo".

**WhatsApp curto, detalhes no app**
- **Formato de toda resposta no WhatsApp** (regra do pastor, 28/10/2026): curta, **com espaço e organizada** —
  blocos separados por linha em branco, um item por linha com "•", título em *negrito*; nada de lista longa
  grudada com ";" nem linha comprida. Em dúvida, menos: o detalhe vai para o app.
- O WhatsApp é para agenda, rotina, coisas rápidas e o que o pastor definir. Até ~15 linhas por resposta; lista
  grande vira resumo + "📱 detalhes no app Pastor One". Sem textos grudados, sem "@", sem repetir o lugar.
- Itinerário: só o período pedido, numerado por semana ("1ª semana · 01/11 a 07/11") e por dia.

**Segurança e privacidade**
- Logins em ACMS, Power BI, 7Mount, Minha ES, Outlook e afins: **sempre o pastor**. Nunca criar robô que entre
  com a senha dele; nunca digitar nem ver senhas ou chaves (ele mesmo as coloca no `.env`).
- Dado 🔒 (fidelidade de uma pessoa, Escola Sabatina de uma pessoa, detalhe de visita, finanças pessoais): vai
  **direto ao pastor**, auditado, fora do histórico da IA.
- **Valores de dízimo e oferta** (decisão do pastor, 28/10/2026): quando ele pede **uma pessoa**, vê **mês a mês com o
  valor** (sem média), dízimo e oferta, com a categoria. Travas: valor **cifrado** no banco; só na resposta
  individual (WhatsApp 🔒 e app com código de 6 dígitos); **nunca** em listas, rankings, relatórios, PDFs, alertas,
  quadro de nomeações, logs, Git ou para a IA externa; cada consulta auditada. O relatório mensal vem do ACMS
  exportado pelo pastor (`python -m assessor.mordomia.contribuicoes <arquivo> --tipo=dizimo|oferta`).
- Nada de nomes reais de membros nem valores em dinheiro no Git; `app/dados/` (importações, cópias, anotações de
  uso) fica fora do Git; portas só em 127.0.0.1.
- **Nenhum envio a terceiros sem o comando do pastor** (felicitações, mensagens). Agir (marcar, registrar)
  pede confirmação.
- **Nenhuma automação nova sem aprovação.**
- Não trocar a `N8N_ENCRYPTION_KEY`.

**Forma de trabalhar**
- Plano curto → aprovação do pastor → código com testes → teste no grupo pelo pastor → commit e GitHub só com o OK
  dele.
- Toda reclamação do pastor vira regra **e** teste (ex.: contato da Keila, "anciãos da central", itinerário).

**Custo da IA**
- Teto mensal (`TETO_IA_USD_MES`, hoje US$ 25) com aviso a 80%; acima dele, o cérebro novo pausa e o caminho
  simples assume. O pastor nunca fica sem resposta.
- Camadas: comandos sem IA (grátis) → IA. O modo adaptativo (grátis/leve/médio/forte) entra depois de 3 semanas
  de uso real (~17/11/2026), com base nos dados medidos.

## 3. Independente do distrito (mudou de distrito, tudo continua)

O pastor pode mudar de distrito, e os dados do ACMS, Power BI, 7Mount e Minha ES mudam junto. Por isso:

- **A identidade do distrito vem da configuração**, não do código: `DISTRITO_NOME`, `ASSOCIACAO_NOME`,
  `ASSOCIACAO_SIGLA`, `CIDADE`, `ESTADO`, `PASTOR_NOME` (no `.env`).
- **Igrejas, membros, liderança, indicadores e apelidos vêm do banco** (importações e o que o pastor ensina).
  Nenhuma regra pode depender do nome de uma igreja específica; nomes de igreja nos prompts são só exemplos.
- Toda regra nova deve funcionar com **qualquer** lista de igrejas e com fontes parciais (igreja fora do boletim,
  sem Minha ES etc.).

**Roteiro para mudar de distrito**
1. Cópia de segurança do banco atual (fica guardada; os dados do distrito antigo não se misturam com o novo).
2. Atualizar o `.env` com a identidade nova e reiniciar.
3. Importar o ACMS do distrito novo (membros, liderança, fidelidade), ler o tipo de cada igreja (organizada ou
   grupo: `python -m assessor.pastoral.igrejas <relatório de oficiais .xlsx>`), a Minha ES e fazer a leitura do
   Power BI junto com o pastor.
4. Mandar o itinerário novo em PDF; ensinar os apelidos das igrejas ("a central é …").
5. Conferir no grupo: "visão geral do distrito", "alertas", "meu itinerário".

**Ainda preso à Associação atual (a generalizar antes de outros pastores usarem)**
- `indicadores/lembrete.py`: dias em que cada boletim costuma sair e o assunto dos e-mails (calendário da ANP).
- Nomes dos calendários do Google e as palavras das categorias (`agenda/servico.py`, `agenda/rotina_padrao.py`:
  "Calendário ANP - Secretaria", "anp", "secretaria").
- Pasta e nomes `anp/` (agenda oficial em PDF): o código é genérico, o nome não.
- Exemplos com nomes de igrejas atuais nos prompts antigos (`coordenador.py`, `membros.py`, `comandos.py`).

## 4. Vários pastores (Pastor One como produto)

Quando outros pastores usarem, **cada um enxerga só o próprio distrito**:
- Um "inquilino" por distrito (ou por pastor): todo dado ligado a ele, separado no banco; nenhuma consulta
  atravessa distritos. Login do app e grupo de WhatsApp por pastor.
- As ferramentas da IA recebem só os dados do inquilino; custo da IA e teto por pastor.
- Mensalidade com franquia de IA (comandos ilimitados); preço calculado a partir do uso real medido agora.
- Antes do primeiro cliente: LGPD, contrato, autorização institucional e auditoria de segurança externa
  (etapa K do `docs/plano-pastor-one.md`).

## 5. Onde as regras moram no código

| Regra | Onde |
|---|---|
| Identidade do distrito, teto, modelo da IA | `app/assessor/config.py` + `.env` |
| Cérebro novo (Claude) e suas instruções | `app/assessor/ia/cerebro.py` |
| Ferramentas da IA (consultas e 🔒 direto ao pastor) | `app/assessor/ia/ferramentas.py` |
| Comandos sem IA (atalhos, itinerário, alertas, liderança, PDF) | `agentes/coordenador.py`, `agentes/itinerario.py`, `alertas.py`, `pastoral/liderancas.py`, `relatorios/` |
| O que o pastor ensina (instruções, apelidos) | tabela `preferencia` (`agentes/comandos.py`) |
| Formatos curtos do WhatsApp | arquivos `*_whatsapp.py` |
| **Comissão de nomeações** (quadro, vagos, acúmulos, Manual, PDF da Relação) | `app/assessor/pastoral/nomeacoes.py`; aba 🗳️ no app; "nomeações de Sertaneja" no WhatsApp |
| **Meu Secretário** (especialista no Manual, WhatsApp e aba do app) | `app/assessor/conhecimento/secretario.py`; rota `POST /api/v1/secretario`; aba 📘 no app |
| **Planejamento pastoral** (28/10/2026): itens próprios no menu, só consulta — 🗓️ Meu itinerário (com atendimento por igreja), 📆 Agenda da ANP por ano, 🧭 Departamentais | `app/assessor/planejamento/consulta.py`; rota `GET /api/v1/planejamento/{tipo}`; ferramenta da IA "planejamento". Vários PDFs juntos: em cada dia vale o mais novo que cobre aquele dia (`anp/sincronizacao.eventos_vigentes`) |
| **Assessor de Planejamento** (IA; 28/10/2026): plano de evangelismo, itinerário de atendimento e visitas, sempre como proposta | papel "planejamento" do mesmo cérebro (`ia/cerebro.py`, `PAPEIS`); rota `POST /api/v1/planejador` (sem ações: nada é marcado pelo app); aba 🗺️ no app |
| **Gasto por comprovante** (29/10/2026): foto de cupom, nota, recibo ou comprovante (Pix, cartão) no grupo, ou PDF respondido como "comprovante" → a IA (gpt-4o) lê valor, lugar, data e categoria → só no "sim" vira gasto; mesmo comprovante não vira dois gastos; CPF, cartão e nomes não são lidos; a imagem fica só no PC (`app/dados/comprovantes`) | `app/assessor/agentes/comprovante.py` |
| **Menu do app em grupos** (28/10/2026): Dia a dia · Planejamento · Assessores · Indicadores e sistema · Restritos 🔒 | `app/assessor/web/index.html` |
| Manual da Igreja (base de consulta, especialista) | `app/assessor/conhecimento/manual.py`; PDF e índice em `app/dados/conhecimento/` (fora do Git) |
| Tipo da igreja (organizada/grupo), essenciais, lista oficial de departamentos | `app/assessor/pastoral/igrejas.py`, `pastoral/liderancas.py` |
| Corpo (Pastor One) | `app/assessor/web/` + `app/assessor/api/` |

## 6. Aprender sempre e ficar mais forte — dentro das regras

O sistema deve ficar **mais inteligente que as regras escritas** e buscar melhorias além dos comandos recebidos,
**sem nunca passar por cima das regras do pastor**. Como isso acontece:

1. **O que o pastor ensina fica para sempre.** Instruções ("aprenda: …"), apelidos de igreja e preferências ficam
   no banco e o cérebro as lê em toda pergunta. Elas não se perdem ao mudar de modelo de IA.
2. **Cada correção vira regra e teste.** Uma reclamação do pastor nunca é corrigida só "naquela vez": vira regra no
   código e um teste automático, para o erro não voltar.
3. **O uso real ensina o ajuste.** Cada resposta da IA anota (só números) quais consultas usou e quanto custou
   (`app/dados/uso_cerebro.jsonl`). A cada ciclo: perguntas repetidas viram comandos grátis, o nível de IA é afinado,
   faltas viram ferramentas novas.
4. **O cérebro sugere melhorias.** Quando nota algo útil (dado que falta, pergunta que se repete, erro nos dados),
   sugere em uma linha com "💡". **Sugere, não executa.**
5. **Revisões periódicas com o pastor.** Proposta → aprovação → teste → commit. Nenhuma mudança de comportamento,
   automação nova ou envio a terceiros acontece sozinha.
6. **Meu Secretário — o Manual sem erro** (pedido do pastor, 28/10/2026). Especialista sênior no Manual, no WhatsApp
   ("Meu secretário, …" ou qualquer pergunta com "manual") e numa aba própria do Pastor One. Travas: usa a melhor
   IA disponível (Claude com esforço alto, que pode buscar de novo; sem a chave, o gpt-4o); antes de buscar, a IA
   reescreve a pergunta no vocabulário do Manual ("comissão da igreja" = Comissão Diretiva…); a IA lê a página
   inteira de cada trecho; responde só com o Manual, citando a página; não mistura órgãos (Comissão Diretiva,
   comissão de nomeações, Reunião Administrativa); toda página citada é conferida contra os trechos lidos (se não
   bater, sai aviso); no app, cada resposta mostra o trecho original para conferir.
7. **Conhecimento institucional cruzado com os dados.** O assessor é **especialista sênior no Manual da Igreja**
   (pedido do pastor, 28/10/2026): consulta o Manual (edição 2025), cita capítulo e página, separa norma de
   recomendação e cruza com o distrito. As regras do código seguem o Manual (ex.: grupo não elege diáconos nem
   diaconisas — cap. 5, p. 42). A cada edição nova: reindexar (`python -m assessor.conhecimento.manual <pdf>`).
   A estrutura de departamentos e cargos vem da "Relação de Oficiais Padrão" (em branco). Documentos com nomes
   ou comentários sobre pessoas (ex.: nomeações preenchidas) ficam só no PC: deles se usa só
   a estrutura, nunca nomes nem comentários (nem no código, nem no Git, nem na IA).
8. **Trocar de IA não apaga o que foi aprendido.** O conhecimento está no banco, nas regras e nos testes; o modelo
   de IA é uma peça trocável (`CLAUDE_MODELO`).
